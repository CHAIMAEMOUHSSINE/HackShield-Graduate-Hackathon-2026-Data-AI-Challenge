"""Loopback-only investigation workspace. No hosted services or network inference."""
import argparse
import base64
import binascii
import json
import re
import secrets
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Lock
from urllib.parse import urlsplit

import demo_archive
from run import scenarios
from vericlaim import intake
from vericlaim.pipeline import ASSETS, STAGES, letter, run

ROOT = Path(__file__).resolve().parent
CASES = {name: claim for _, name, claim, _ in scenarios()}
PAGES = {"/": ("ui_page.html", "text/html"), "/app.js": ("ui_app.js", "text/javascript"),
         "/app.css": ("ui_app.css", "text/css"), "/jury": ("jury.html", "text/html"),
         "/jury.css": ("jury.css", "text/css"), "/demo": ("demo.html", "text/html")}
DEMO_VIDEO = ROOT / "docs" / "DEMO_VERICLAIM.mp4"
SVG = {"/fixtures/" + p.name: p for p in ASSETS if p.suffix == ".svg"}
MAX_REQUEST = 14 * 1024 * 1024
MAX_UPLOAD = 10 * 1024 * 1024
MAX_HISTORY = 24
JOBS = {}
LOCK = Lock()
SLOTS = BoundedSemaphore(3)
WORKERS = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analysis")
TOKEN = secrets.token_urlsafe(32)
REVIEW_ACTIONS = {"accept_recommendation", "request_evidence", "override_covered", "override_not_covered"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def own_uploads(body):
    case = body.get("case")
    if case is not None:
        if not isinstance(case, str) or case not in CASES:
            raise ValueError("Cas de démonstration inconnu.")
        return CASES[case], None
    if not isinstance(body.get("claim"), dict):
        raise ValueError("Formulaire requis.")
    files = body.get("files", [])
    if not isinstance(files, list) or len(files) > intake.MAX_ATTACHMENTS:
        raise ValueError("Maximum 12 pièces.")
    clean = {}
    names = set()
    total = 0
    for f in files:
        if not isinstance(f, dict) or not isinstance(f.get("name"), str) or not isinstance(f.get("data"), str):
            raise ValueError("Pièce invalide.")
        name = f["name"]
        intake.identifier(name)
        if name.casefold() in names or Path(name).stem.split(".")[0].upper() in {
                "CON", "PRN", "AUX", "NUL", *[f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)]}:
            raise ValueError("Nom de pièce réservé ou en double.")
        names.add(name.casefold())
        suf = Path(name).suffix.lower()
        if suf not in intake.SUPPORTED - {".svg"}:
            raise ValueError("Type de pièce non autorisé.")
        try:
            data = base64.b64decode(f["data"], validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Encodage de pièce invalide.") from exc
        total += len(data)
        if not 0 < len(data) <= intake.MAX_FILE or total > MAX_UPLOAD:
            raise ValueError("Maximum 8 Mio par pièce et 10 Mio au total.")
        purpose = f.get("type")
        if purpose not in (None, "document"):
            raise ValueError("Rôle de pièce inconnu.")
        clean[name] = data, purpose
    return {**body["claim"], "attachments": [{"path": name, "type": purpose} for name, (_, purpose) in clean.items()]}, clean


def process(job_id, claim, files):
    t0 = time.perf_counter()

    def progress(stage, details):
        with LOCK:
            JOBS[job_id]["stages"][stage] = details

    try:
        with LOCK:
            JOBS[job_id]["state"] = "running"
        if files is None:
            store, d = run(claim, progress=progress)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name, (data, _) in files.items():
                    path = root / name
                    path.write_bytes(data)
                store, d = run(claim, root, progress=progress)
        with LOCK:
            hashes = {e["attributes"].get("content_hash"): e["evidence_id"] for e in store["evidences"]
                      if e["source_type"] in {"image", "pdf"} and e["attributes"].get("content_hash")}
            matches = []
            for old_id, old in JOBS.items():
                if old_id == job_id or not old.get("result") or old["result"]["d"]["claim_id"] == d["claim_id"]:
                    continue
                for e in old["result"]["evidences"]:
                    digest = e["attributes"].get("content_hash")
                    if e["source_type"] in {"image", "pdf"} and digest in hashes:
                        matches.append({"kind": "sha256_exact", "scope": "session_cross_claim",
                                        "evidence_ids": [hashes[digest]], "other_claim": old["result"]["d"]["claim_id"],
                                        "other_evidence_id": e["evidence_id"], "affects_fraud_score": False})
            store.setdefault("integrity", {"matches": []})["matches"].extend(matches)
            JOBS[job_id].update(state="completed", result={"d": d, "store": store, "evidences": store["evidences"],
                                                            "letter": letter(d), "ms": round((time.perf_counter()-t0)*1000, 1)})
    except Exception:
        with LOCK:
            JOBS[job_id].update(state="failed", error="Analyse interrompue. Aucun résultat automatique publié.")
    finally:
        SLOTS.release()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *_):
        pass  # No paths, identifiers or evidence in access logs.

    def reply(self, body, code=200, kind="application/json", extra_headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        encoding = "; charset=utf-8" if kind.startswith("text/") or kind == "application/json" else ""
        self.send_header("Content-Type", kind + encoding)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' blob:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def host_ok(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def serve_demo_video(self):
        try:
            data = DEMO_VIDEO.read_bytes()
        except OSError:
            return self.reply({"error": "Vidéo de démonstration indisponible."}, 404)
        headers = {"Accept-Ranges": "bytes"}
        request = self.headers.get("Range")
        if not request:
            return self.reply(data, kind="video/mp4", extra_headers=headers)
        match = re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})", request)
        if match and (match[1] or match[2]):
            size = len(data)
            start = int(match[1]) if match[1] else max(0, size - int(match[2]))
            end = min(size - 1, int(match[2])) if match[1] and match[2] else size - 1
            if start <= end:
                headers["Content-Range"] = f"bytes {start}-{end}/{size}"
                return self.reply(data[start:end + 1], 206, "video/mp4", headers)
        headers["Content-Range"] = f"bytes */{len(data)}"
        return self.reply(b"", 416, "video/mp4", headers)

    def do_GET(self):
        if not self.host_ok():
            return self.reply({"error": "Hôte non autorisé."}, 403)
        path = urlsplit(self.path).path
        if path == "/demo.mp4":
            return self.serve_demo_video()
        if path in PAGES:
            name, kind = PAGES[path]
            return self.reply((ROOT / name).read_bytes(), kind=kind)
        if path in SVG:
            return self.reply(SVG[path].read_bytes(), kind="image/svg+xml")
        if path.startswith("/demo-media/"):
            parts = path.split("/")
            asset = demo_archive.media(*parts[2:]) if len(parts) == 4 else None
            if asset:
                data, kind = asset
                return self.reply(data, kind=kind)
            return self.reply({"error": "Pièce de démonstration indisponible."}, 404)
        if path == "/cases":
            return self.reply(list(CASES))
        if path == "/session":
            return self.reply({"token": TOKEN})
        if path == "/metrics":
            latest = ROOT / "results" / "verified" / "metrics.json"
            return self.reply(latest.read_bytes()) if latest.is_file() else self.reply({"unavailable": True})
        if path == "/jobs":
            with LOCK:
                active = list(reversed(JOBS.values()))
            saved = list(demo_archive.jobs())
            rows = []
            for v in saved + active:
                d = v.get("result", {}).get("d")
                rows.append({**{k: v[k] for k in ("id", "state", "at", "label")},
                             "archived": v.get("archived", False),
                             "d": ({k: d[k] for k in ("claim_id", "route", "decision", "fraud_risk", "fraud_score",
                                                     "fraud_assessment", "completeness", "eligible_amount_eur")} if d else None),
                             "alerts": len(d["errors"]) if d else None,
                             "ms": v.get("result", {}).get("ms")})
            return self.reply(rows)
        if path.startswith("/jobs/"):
            with LOCK:
                job = JOBS.get(path.removeprefix("/jobs/"))
                if job is not None:
                    output = {**job, "stages": dict(job["stages"]), "reviews": list(job["reviews"])}
                else:
                    output = None
            if output is None:
                output = demo_archive.load_job(path.removeprefix("/jobs/"))
            if output is not None:
                return self.reply(output)
        return self.reply({"error": "Ressource indisponible."}, 404)

    def do_POST(self):
        if (not self.host_ok() or self.headers.get("Origin", f"http://{self.headers.get('Host')}") !=
                f"http://127.0.0.1:{self.server.server_port}" or
                not secrets.compare_digest(self.headers.get("X-VeriClaim-Session", "").encode(), TOKEN.encode())):
            return self.reply({"error": "Session locale non autorisée."}, 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= MAX_REQUEST:
                return self.reply({"error": "Requête JSON trop volumineuse ou invalide."}, 413)
            body = intake.parse_json(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("Objet JSON requis.")
            if self.path == "/review":
                return self.review(body)
            if self.path != "/analyse":
                return self.reply({"error": "Ressource indisponible."}, 404)
            claim, files = own_uploads(body)
        except (ValueError, UnicodeError, OSError, RecursionError):
            return self.reply({"error": "Requête refusée. Vérifiez les types, noms et tailles des pièces."}, 400)
        if not SLOTS.acquire(blocking=False):
            return self.reply({"error": "File locale occupée. Réessayez après une analyse."}, 429)
        job_id = secrets.token_hex(12)
        with LOCK:
            if len(JOBS) >= MAX_HISTORY:
                evict = next((key for key, job in JOBS.items() if job["state"] in {"completed", "failed"}), None)
                if evict:
                    JOBS.pop(evict)
            JOBS[job_id] = {"id": job_id, "at": now(), "state": "pending", "label": body.get("case") or "Dépôt local",
                            "stages": {stage: {"status": "pending", "ms": None} for stage in STAGES}, "reviews": []}
        WORKERS.submit(process, job_id, claim, files)
        return self.reply({"id": job_id}, 202)

    def review(self, body):
        key, note, action = (body.get(k) for k in ("id", "note", "action"))
        if (not isinstance(key, str) or not isinstance(note, str) or not 8 <= len(note.strip()) <= 1500
                or not isinstance(action, str) or action not in REVIEW_ACTIONS):
            return self.reply({"error": "Action valide et justification de 8 à 1500 caractères requises."}, 400)
        with LOCK:
            job = JOBS.get(key)
            if not job or "result" not in job:
                return self.reply({"error": "Aucune recommandation initiale disponible."}, 404)
            if len(job["reviews"]) >= 20:
                return self.reply({"error": "Limite locale d’événements atteinte."}, 409)
            d = job["result"]["d"]
            previous = job["reviews"][-1]["action"] if job["reviews"] else "machine_recommendation"
            event = {"action": action, "previous": previous, "note": note.strip(), "at": now(),
                     "machine": {k: d[k] for k in ("decision", "route", "eligible_amount_eur")},
                     "reviewer": "local_operator_unverified"}
            job["reviews"].append(event)
        return self.reply(event, 201)


class Server(ThreadingHTTPServer):
    # Limit simultaneously open requests (including slow uploads) on the local prototype.
    limit = BoundedSemaphore(10)

    def process_request(self, request, client_address):
        if not self.limit.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.limit.release()
            raise

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.limit.release()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args()
    with Server(("127.0.0.1", args.port), Handler) as server:
        print(f"VeriClaim · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
