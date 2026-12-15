"""Find each cited excerpt on the publisher's page. Report drift for human review."""

import argparse
import csv
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
import requests
from lxml import html

ROOT = Path(__file__).resolve().parents[1]


def normalized(value):
    value = unicodedata.normalize("NFKC", value).casefold().replace("’", "'")
    return " ".join(re.findall(r"[\w]+", value))


def contents(blob):
    if blob.startswith(b"%PDF"):
        with pymupdf.open(stream=blob, filetype="pdf") as pdf:
            return "\n".join(p.get_text() for p in pdf)
    root = html.fromstring(blob)
    for el in root.xpath("//script|//style|//nav"):
        el.drop_tree()
    return " ".join(root.itertext())


def rows(name):
    with (ROOT / "data" / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def audit(source, passages, cache):
    file = cache / (source["id"] + ".raw") if cache else None
    try:
        if file and file.exists():
            blob = file.read_bytes()
        else:
            res = requests.get(source["url"], timeout=35)
            res.raise_for_status()
            blob = res.content
        page = normalized(contents(blob))
    except (requests.RequestException, ValueError, RuntimeError) as error:
        return [f"{source['id']}: manual check required ({error})"]
    return [
        f"{p['id']}: excerpt missing or changed"
        for p in passages
        if p["source"] == source["id"] and normalized(p["excerpt"]) not in page
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Directory of downloaded <source-id>.raw files"
    )
    parser.add_argument(
        "--allow-manual",
        action="store_true",
        help="Report manual-check fetch errors without failing unless an excerpt drifts",
    )
    args = parser.parse_args()
    sources, passages = rows("sources.tsv"), rows("passages.tsv")
    with ThreadPoolExecutor(max_workers=5) as pool:
        failures = [
            f
            for group in pool.map(lambda s: audit(s, passages, args.cache), sources)
            for f in group
        ]
    print(f"Checked {len(passages)} citation excerpts from {len(sources)} sources.")
    if failures:
        print("\n".join(failures))
    blocking = [
        f
        for f in failures
        if not (args.allow_manual and ": manual check required (" in f)
    ]
    sys.exit(bool(blocking))
