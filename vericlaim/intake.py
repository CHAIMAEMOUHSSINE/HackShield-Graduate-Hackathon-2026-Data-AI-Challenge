"""Narrow input and file boundaries for the local synthetic prototype."""
import hashlib
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path, PureWindowsPath

MAX_FILE = 8 * 1024 * 1024
MAX_ATTACHMENTS = 12
IMAGE = {".png", ".jpg", ".jpeg"}
AUDIO = {".wav", ".mp3", ".m4a", ".ogg"}
DOCUMENT = {".txt", ".pdf", ".csv", ".json"}
SUPPORTED = IMAGE | AUDIO | DOCUMENT | {".svg"}


def parse_json(raw):
    def pairs(entries):
        mapping = {}
        for key, value in entries:
            if key in mapping:
                raise ValueError("duplicate JSON field")
            mapping[key] = value
        return mapping

    def reject(_):
        raise ValueError("non-finite JSON value")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", value):
        raise ValueError("invalid identifier")
    return value


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid date")
    return date.fromisoformat(value).isoformat()


def money(value, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("invalid EUR amount")
    if len(str(value)) > 32:
        raise ValueError("invalid EUR amount")
    try:
        parsed = Decimal(str(value))
        if not parsed.is_finite() or parsed < 0 or (not parsed and not allow_zero) or parsed > 1_000_000_000:
            raise ValueError("invalid EUR amount")
        cents = parsed.quantize(Decimal(".01"))
        if cents != parsed:
            raise ValueError("fractional cent")
    except InvalidOperation as e:
        raise ValueError("invalid EUR amount") from e
    return format(cents, "f")


def attachment(path, base, fixtures=()):
    if not isinstance(path, str) or len(path) > 240 or not path or any(c in path for c in ":\x00"):
        raise ValueError("invalid relative path")
    if Path(path).is_absolute() or PureWindowsPath(path).anchor:
        raise ValueError("invalid relative path")
    resolved = (base / path).resolve()
    if resolved not in fixtures and not resolved.is_relative_to(base.resolve()):
        raise ValueError("attachment outside intake directory")
    if not resolved.is_file() or resolved.stat().st_size not in range(1, MAX_FILE + 1):
        raise ValueError("missing or oversized attachment")
    if resolved.suffix.lower() not in SUPPORTED:
        raise ValueError("unsupported attachment")
    return resolved


def content(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    if not data or len(data) > MAX_FILE:
        raise ValueError("empty or oversized attachment")
    suffix = path.suffix.lower()
    signatures = {
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": data.startswith(b"\xff\xd8\xff"),
        ".jpeg": data.startswith(b"\xff\xd8\xff"),
        ".pdf": data.startswith(b"%PDF-"),
        ".wav": data.startswith(b"RIFF") and data[8:12] == b"WAVE",
        ".ogg": data.startswith(b"OggS"),
        ".m4a": data[4:8] == b"ftyp",
        ".mp3": data.startswith(b"ID3") or (len(data) >= 2 and data[0] == 255 and data[1] & 0xe0 == 0xe0),
    }
    if suffix in signatures and not signatures[suffix]:
        raise ValueError("attachment signature mismatch")
    if suffix in {".svg", ".json", ".csv", ".txt"}:
        text = data.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("invalid text attachment")
        if suffix == ".svg" and (len(data) > 128_000 or "<!" in text):
            raise ValueError("unsupported XML declaration")
    return data, hashlib.sha256(data).hexdigest()
