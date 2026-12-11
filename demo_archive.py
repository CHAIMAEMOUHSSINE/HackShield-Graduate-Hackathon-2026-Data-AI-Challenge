"""Local, read-only demo runs and their explicitly selected attachments."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent / ".demo-local"
JOB_ID = re.compile(r"demo-[0-9]{2}")
MIME = {".jpg": "image/jpeg", ".pdf": "application/pdf", ".wav": "audio/wav"}


def load_job(key):
    if not JOB_ID.fullmatch(key):
        return None
    try:
        path = (ROOT / key / "job.json").resolve()
        if path.parent != ROOT.resolve() / key or path.stat().st_size > 2 * 1024 * 1024:
            return None
        with path.open(encoding="utf-8") as file:
            job = json.load(file)
        return job if (job["id"] == key and job["archived"] is True
                       and isinstance(job.get("media"), list) and isinstance(job.get("result"), dict)) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def jobs():
    for path in sorted(ROOT.glob("demo-??")):
        if row := load_job(path.name):
            yield row


def media(key, index):
    job = load_job(key)
    if job is None or not index.isascii() or not index.isdecimal() or len(index) > 2:
        return None
    files = job["media"]
    if int(index) >= len(files):
        return None
    row = files[int(index)]
    name = row.get("name") if isinstance(row, dict) else None
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+\.(jpg|pdf|wav)", name):
        return None
    directory = (ROOT / key / "media").resolve()
    path = (directory / name).resolve()
    try:
        if path.parent != directory or directory != ROOT.resolve() / key / "media":
            return None
        if not 0 < path.stat().st_size <= 8 * 1024 * 1024:
            return None
        return path.read_bytes(), MIME[path.suffix]
    except OSError:
        return None
