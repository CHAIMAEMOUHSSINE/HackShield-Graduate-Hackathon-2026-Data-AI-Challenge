"""Local inference workers. Failures are observable and timed out processes are killed."""
import json
import os
import subprocess
import sys
from pathlib import Path


def _worker(task, data):
    env = dict(os.environ, PYTHONUTF8="1", HF_HUB_OFFLINE="1", YOLO_AUTOINSTALL="false",
               OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    if task in {"audio", "ocr"} and not env.get({"audio": "VC_WHISPER_PATH", "ocr": "VC_OCR_HOME"}[task]):
        raise RuntimeError("local model not configured")
    timeout = max(2, min(300, int(env.get("VC_MODEL_TIMEOUT_SECONDS", "90"))))
    try:
        proc = subprocess.run([sys.executable, "-m", "vericlaim.model_worker", task], input=data,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              cwd=Path(__file__).resolve().parent.parent, env=env, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise TimeoutError("model processing deadline") from e
    if proc.returncode:
        raise RuntimeError("local model or decoder unavailable")
    return json.loads(proc.stdout, parse_constant=lambda _: None)


def ocr_lines(data):
    return _worker("ocr", data)


def pdf_lines(data):
    return _worker("pdf", data)


def image_observations(data):
    return _worker("image", data)


def transcribe(data):
    return _worker("audio", data)
