"""Prepare candidate chunks for a source in the manifest. Output TSV for review."""

import argparse
import csv
import re
import sys

import pymupdf
import requests
from audit_sources import rows
from llama_index.core.node_parser import SentenceSplitter
from lxml import html


def blocks(content):
    if content.startswith(b"%PDF"):
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            for i, page in enumerate(pdf, 1):
                yield f"Page {i}", page.get_text()
        return
    tree = html.fromstring(content)
    regions = tree.xpath('//main|//*[@role="main"]|//article')
    root = regions[0] if regions else tree
    for el in root.xpath(".//nav|.//footer|.//script|.//style"):
        el.drop_tree()
    heading, lines = "Overview", []
    for el in root.xpath(
        ".//h1|.//h2|.//h3|.//p[not(.//p)]|.//li[not(.//li or .//p)]|.//tr"
    ):
        value = " ".join(" ".join(el.itertext()).split())
        if not value:
            continue
        if el.tag in ("h1", "h2", "h3"):
            if lines:
                yield heading, "\n".join(lines)
                lines = []
            heading = value
        else:
            lines.append(value)
    if lines:
        yield heading, "\n".join(lines)


if __name__ == "__main__":
    manifest = {s["id"]: s for s in rows("sources.tsv")}
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", choices=manifest)
    args = cli.parse_args()
    entry = manifest[args.source]
    response = requests.get(entry["url"], timeout=35)
    response.raise_for_status()
    splitter = SentenceSplitter(
        chunk_size=384,
        chunk_overlap=48,
        tokenizer=str.split,
        chunking_tokenizer_fn=lambda text: re.split(r"(?<=[.!?])\s+", text),
    )
    output = csv.DictWriter(
        sys.stdout,
        fieldnames=["id", "source", "heading", "passage", "excerpt"],
        delimiter="\t",
        lineterminator="\n",
    )
    output.writeheader()
    count = 0
    for heading, section in blocks(response.content):
        for chunk in splitter.split_text(section):
            count += 1
            text = " ".join(chunk.split())
            output.writerow(
                {
                    "id": f"{args.source}-{count:03}",
                    "source": args.source,
                    "heading": heading,
                    "passage": text,
                    "excerpt": " ".join(text.split()[:18]),
                }
            )
