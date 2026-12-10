"""Download immutable public model revisions, verifying each file before replacing it."""

import argparse
import hashlib
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


def download(item):
    dest = ROOT / "models" / item["path"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        with dest.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]:
                print(f"Ready: {item['path']}", flush=True)
                return
    part = None
    try:
        with requests.get(item["url"], stream=True, timeout=(20, 120)) as response:
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
                part = Path(f.name)
                digest = hashlib.sha256()
                for block in response.iter_content(1024 * 1024):
                    digest.update(block)
                    f.write(block)
        if digest.hexdigest() != item["sha256"]:
            raise ValueError(f"Checksum mismatch: {item['path']}")
        os.replace(part, dest)
        print(f"Downloaded: {item['path']}", flush=True)
    finally:
        if part:
            part.unlink(missing_ok=True)


def ensure_models(with_writer=False):
    files = json.loads((ROOT / "data/models.json").read_text())
    with ThreadPoolExecutor(max_workers=3) as workers:
        list(
            workers.map(
                download,
                [s for s in files if with_writer or s["path"].startswith("encoder/")],
            )
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--with-writer",
        action="store_true",
        help="Also fetch Qwen and its evidence verifier",
    )
    args = cli.parse_args()
    ensure_models(args.with_writer)
