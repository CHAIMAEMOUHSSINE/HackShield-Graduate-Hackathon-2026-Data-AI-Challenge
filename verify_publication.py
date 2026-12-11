"""Check a Git snapshot for common private artifacts and accidental credential patterns."""
import argparse
import re
import subprocess
from pathlib import Path, PurePosixPath

SECRET = re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|"
                    rb"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{28,}|AKIA[A-Z0-9]{16}|"
                    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")
LOCAL_DIRS = {".venv", ".demo-local", "models-local", "__pycache__", "node_modules"}
RAW_SUFFIXES = {".zip", ".pt", ".pth", ".wav", ".mp3", ".ogg", ".m4a", ".jpg", ".jpeg", ".png", ".bin", ".pyc", ".log"}
PUBLIC_DEMO_PATH = "docs/DEMO_VERICLAIM.mp4"


def check_path(name):
    leaf = PurePosixPath(name)
    if (set(leaf.parts) & LOCAL_DIRS or leaf.suffix.lower() in RAW_SUFFIXES
            or name == "results/reviews.jsonl" or (name.startswith("data/vehide/") and name != "data/vehide/README.md")
            or name.startswith("data/raw/") or (leaf.name.startswith(".env") and leaf.name != ".env.example")):
        return "private or raw artifact"
    return None


def verify(root):
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode("utf-8").split("\0")
    findings = []
    files = [name for name in tracked if name]
    for name in files:
        if problem := check_path(name):
            findings.append(f"{name}: {problem}")
            continue
        path = root / name
        if not path.is_file():
            findings.append(f"{name}: file missing")
        elif path.stat().st_size > file_size_limit(name):
            findings.append(f"{name}: tracked file exceeds {file_size_limit(name) // (1024 * 1024)} MiB")
        elif SECRET.search(path.read_bytes()):
            findings.append(f"{name}: credential-like pattern, review required")
    return len(files), findings


def file_size_limit(name):
    # This one browser-ready, reviewed export is not the original screen recording.
    return (8 if name == PUBLIC_DEMO_PATH else 2) * 1024 * 1024


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = p.parse_args()
    count, findings = verify(args.root)
    print(f"{count} tracked files checked. {len(findings)} flag(s); no credential value is printed.")
    for finding in findings:
        print(finding)
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
