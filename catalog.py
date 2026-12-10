"""Read the park catalog and reviewed sources from the current deployment."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_parks():
    return json.loads((ROOT / "data/parks.json").read_text(encoding="utf8"))


def read_table(name):
    with (ROOT / "data" / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))
