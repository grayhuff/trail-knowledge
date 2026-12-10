"""Park-scoped hybrid retrieval and cited answers."""

from __future__ import annotations

import csv
import json
import math
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastembed import TextEmbedding
from llama_index.core.schema import TextNode
from qdrant_client import QdrantClient, models

ROOT = Path(__file__).resolve().parent
PARKS = json.loads((ROOT / "data/parks.json").read_text())
MODEL = "BAAI/bge-small-en-v1.5"
STOP = set(
    "i my me you your our we a an this that there the is are was be been do does did need want can could should would may must have has for in at with as from on of by or how which what where who when and to it take tell about any get some go visit park national state please allowed required".split()
)
LIVE = re.compile(
    r"\b(today|tonight|tomorrow|yesterday|forecast|currently|now|latest|live|this (?:morning|week(?:end)?)|next weekend|in stock|availability|available|reopened|reopen|closures?|closed|open|flowing|running dry|still dry|flood(?:ed|ing)?|fire bans?|burn bans?|snow depth|spots? left|full right|safe to cross|passable|washed out|icy|ice on|bear sightings?)\b",
    re.IGNORECASE,
)
CONDITIONS = re.compile(
    r"\b(?:trail|road|stream|water|crossing|bridge|parking|campsite|weather|snow|river) conditions?\b",
    re.IGNORECASE,
)
MEDICAL = re.compile(
    r"\b(?:snakebite|snake bite|injur(?:y|ed)|chest pain|bleeding|hypothermia|broken (?:leg|arm)|lost (?:now|in)|need (?:a )?rescue)\b",
    re.IGNORECASE,
)
NONLOCAL = re.compile(
    r"\b(?:yosemite|yellowstone|zion|acadia|grand canyon|denali|glacier national|rocky mountain national|mount rainier|great sand dunes)\b",
    re.IGNORECASE,
)


def read_table(name):
    with (ROOT / "data" / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def tokens(text):
    terms = re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())
    return [
        t.removesuffix("s") if len(t) > 3 and not t.endswith("ss") else t
        for t in terms
        if t not in STOP
    ]


def area_mentions(text):
    return [
        park
        for park, data in PARKS.items()
        if any(
            re.search(r"\b" + re.escape(alias) + r"\b", text, re.IGNORECASE)
            for alias in data["aliases"]
        )
    ]


def subject(question, park):
    clean = question.lower()
    for name in sorted(PARKS[park]["aliases"], key=len, reverse=True):
        if name not in {
            "old rag",
            "skyline drive",
            "profile trail",
            "nuwati",
            "massie gap",
        }:
            clean = re.sub(r"\b" + re.escape(name) + r"\b", " ", clean)
    return clean.strip(" ?,.") or question


# Unrecognized words keep specific hikes, permits and other fees in search.
FEE_WORDS = frozenset(
    "admission entrance entry enter cost costs fee fees charge charges price prices pay free much".split()
)
LOT_WORDS = {"parking", "lot", "lots", "trailhead", "trailheads"}
HIKE_WORDS = {"hikes", "hiking", "hike", "trail", "trails", "route", "routes"}
POPULAR_WORDS = frozenset(
    "popular frequently commonly busiest recommended recommend featured favorite top best famous most".split()
)
VISIT_WORDS = (
    STOP
    | FEE_WORDS
    | LOT_WORDS
    | HIKE_WORDS
    | POPULAR_WORDS
    | frozenset(
        "money paid getting into driving car vehicle per person day use leave find place places "
        "options popularity hiked visited people like here near first time visitor information "
        "info main also plus standard typical usually look know s".split()
    )
)


def visit_sections(query, park):
    words = set(re.findall(r"[a-z0-9]+", query.lower()))
    if words - VISIT_WORDS:
        return []
    labels = []
    if words & FEE_WORDS:
        labels.append("Entrance fees")
    park_verb = "park" in words and (
        "where" in words or "to park" in query or bool(words & {"car", "vehicle"})
    )
    if park_verb or words & LOT_WORDS:
        labels.append("Parking")
    if words & POPULAR_WORDS and words & HIKE_WORDS:
        labels.extend(
            label for label in PARKS[park]["visit"] if label.endswith("hikes")
        )
    return labels


@dataclass
class Answer:
    status: str
    park: str
    message: str = ""
    citations: list[dict] = field(default_factory=list)
    mode: str = "Evidence excerpts"

    def json(self):
        return asdict(self)


class TrailIndex:
    def __init__(self, model_dir=None, *, sources=None, passages=None):
        ort.disable_telemetry_events()
        if sources is None:
            sources = read_table("sources.tsv")
        if passages is None:
            passages = read_table("passages.tsv")
        sources_by_id = {s["id"]: s for s in sources}
        self.rows = []
        self.nodes = []
        for p in passages:
            s = sources_by_id[p["source"]]
            item = {**p, **{k: v for k, v in s.items() if k != "id"}}
            self.rows.append(item)
            self.nodes.append(
                TextNode(
                    id_=p["id"],
                    text=f"{p['heading']}. {p['passage']}",
                    metadata={"park": s["park"], "source": p["source"]},
                )
            )
        self.by_id = {row["id"]: row for row in self.rows}
        path = model_dir or os.getenv("TRAIL_ENCODER_DIR")
        if not path and (ROOT / "models/encoder").is_dir():
            path = str(ROOT / "models/encoder")
        self.encoder = TextEmbedding(
            model_name=MODEL,
            threads=2,
            cuda=False,
            **({"specific_model_path": str(path)} if path else {}),
        )
        corpus = [n.text for n in self.nodes]
        vectors = list(self.encoder.passage_embed(corpus))
        self.db = QdrantClient(":memory:")
        self.db.create_collection(
            "passages",
            vectors_config=models.VectorParams(
                size=len(vectors[0]), distance=models.Distance.COSINE
            ),
        )
        self.db.upsert(
            "passages",
            [
                models.PointStruct(
                    id=i, vector=v.tolist(), payload={"park": self.rows[i]["park"]}
                )
                for i, v in enumerate(vectors)
            ],
        )
        self.bags = [Counter(tokens(text)) for text in corpus]
        self.mean_length = np.mean([bag.total() for bag in self.bags])
        frequency = Counter(term for bag in self.bags for term in bag)
        self.idf = {
            term: math.log1p((len(corpus) - count + 0.5) / (count + 0.5))
            for term, count in frequency.items()
        }

    def search(self, query, park, mode="hybrid"):
        terms = set(tokens(subject(query, park)))
        vec = next(self.encoder.query_embed(subject(query, park))).tolist()
        scope = models.Filter(
            must=[
                models.FieldCondition(key="park", match=models.MatchValue(value=park))
            ]
        )
        points = self.db.query_points(
            "passages", query=vec, query_filter=scope, limit=12
        ).points
        dense = {p.id: p.score for p in points}
        if mode == "vector":
            return [(i, dense[i]) for i in dense]

        sparse = {}
        for i, bag in enumerate(self.bags):
            if self.rows[i]["park"] != park:
                continue
            normalizer = 1.2 * (0.25 + 0.75 * bag.total() / self.mean_length)
            score = sum(
                self.idf[t] * bag[t] * 2.2 / (bag[t] + normalizer)
                for t in terms
                if t in bag
            )
            if score > 0:
                sparse[i] = score
        fused = Counter()
        for ranking in (list(dense), sorted(sparse, key=sparse.get, reverse=True)):
            for rank, i in enumerate(ranking[:12], 1):
                fused[i] += 1 / (60 + rank)
        return [
            (i, dense.get(i, 0)) for i in sorted(fused, key=fused.get, reverse=True)
        ]

    def answer(self, question, selected_park, mode="hybrid", writer=None):
        question = question.strip()
        named = area_mentions(question)
        park = named[0] if len(named) == 1 else selected_park
        if not question or len(question) > 600 or len(named) > 1:
            return Answer(
                "clarify",
                park,
                "Ask one question about one park, in 600 characters or fewer.",
            )
        if MEDICAL.search(question):
            return Answer(
                "emergency",
                park,
                "If someone is hurt, lost or in immediate danger, call 911 and give your location. This guide cannot dispatch help.",
            )
        if NONLOCAL.search(question) or any(
            not area_mentions(m.group())
            for m in re.finditer(
                r"\b(?:[A-Z][a-z]+ ){1,4}(?:National|State) Park\b", question
            )
        ):
            return Answer(
                "unsupported",
                park,
                "That location is outside the areas covered by this guide.",
            )
        if (
            LIVE.search(question)
            or CONDITIONS.search(question)
            or re.search(
                r"^(?:is|are)\b.*\b(?:lots?|parking|spaces?)\b.*\bfull\b",
                question,
                re.I,
            )
        ):
            return Answer(
                "conditions",
                park,
                "I can’t verify that from the saved sources. Check the park’s current notices before making plans.",
            )
        query = subject(question, park)
        sections = visit_sections(query, park)
        if sections:
            ids = dict.fromkeys(
                i for label in sections for i in PARKS[park]["visit"][label]
            )
            notes = [self.by_id[i] for i in ids if i in self.by_id]
            if notes:
                label = (
                    "Featured hikes (trail-use rankings unavailable)"
                    if "Featured hikes" in sections
                    else "Visitor guide"
                )
                return Answer("answered", park, citations=notes, mode=label)
        terms = set(tokens(query))
        if not terms:
            return Answer(
                "clarify", park, "What would you like to know about this area?"
            )
        ranked = self.search(question, park, mode)
        if not ranked:
            return Answer(
                "unsupported",
                park,
                "I couldn’t find a source that answers that question.",
            )
        price = re.search(
            r"\b(?:how much (?:does|is|money|will|would)|what (?:is the price|does it cost)|cost of|exact (?:fee|price))\b",
            query,
        )
        refund = re.search(r"\b(?:refund\w*|reimburse\w*|money back)\b", query)
        candidates = []
        for idx, similarity in ranked[:3]:
            note = self.rows[idx]
            if similarity < 0.62 or (
                similarity < 0.72 and terms.isdisjoint(self.bags[idx])
            ):
                continue
            if price and not re.search(
                r"\$\d|\d+ dollars", note["passage"], re.IGNORECASE
            ):
                continue
            if refund and not re.search(
                r"refund|reimburs|money back", note["passage"], re.IGNORECASE
            ):
                continue
            candidates.append(note)
        if not candidates:
            return Answer(
                "unsupported",
                park,
                "I don’t have enough reliable information in this collection to answer that.",
            )
        if writer:
            return writer.compose(question, park, candidates)
        return Answer("answered", park, citations=[candidates[0]])
