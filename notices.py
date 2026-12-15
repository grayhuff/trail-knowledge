"""Fetch and parse live official park notices for non-NPS land managers."""

from __future__ import annotations

from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import urlparse

import requests

MAX_NOTICES = 5


def _clean(parts):
    return " ".join(" ".join(parts).split())


class _NCParksParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self._box_depth = 0
        self._in_title = False
        self._in_body = False
        self._title = []
        self._body = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = attr.get("class", "").split()
        if self._box_depth:
            self._box_depth += 1
            if tag == "strong" and "alert-type" in classes:
                self._in_title = True
            elif tag == "p":
                self._in_body = True
        elif tag == "div" and attr.get("role") == "alert" and "message" in classes:
            self._box_depth = 1
            self._title = []
            self._body = []

    def handle_endtag(self, tag):
        if not self._box_depth:
            return
        if tag == "strong" and self._in_title:
            self._in_title = False
        elif tag == "p" and self._in_body:
            self._in_body = False
        self._box_depth -= 1
        if self._box_depth == 0:
            title = _clean(self._title)
            body = _clean(self._body)
            if title or body:
                self.items.append({"title": title, "description": body})

    def handle_data(self, data):
        if self._in_title:
            self._title.append(data)
        elif self._in_body:
            self._body.append(data)


class _VirginiaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self._box_depth = 0
        self._in_p = False
        self._buf = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if self._box_depth:
            self._box_depth += 1
            if tag == "p":
                self._in_p = True
                self._buf = []
        elif tag == "div" and attr.get("id") == "know_before_you_go":
            self._box_depth = 1

    def handle_endtag(self, tag):
        if not self._box_depth:
            return
        if tag == "p" and self._in_p:
            self._in_p = False
            text = _clean(self._buf)
            lower = text.lower()
            if (
                text
                and "this content takes priority" not in lower
                and "be sure to plan in advance" not in lower
            ):
                self.items.append({"title": "", "description": text})
        self._box_depth -= 1

    def handle_data(self, data):
        if self._in_p:
            self._buf.append(data)


class _USFSParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self._card_depth = 0
        self._body_depth = 0
        self._in_title = False
        self._title = []
        self._body = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = attr.get("class", "").split()
        if self._card_depth:
            self._card_depth += 1
            if self._body_depth:
                self._body_depth += 1
            elif tag == "h3":
                self._in_title = True
            elif tag == "div" and "usa-card__body" in classes:
                self._body_depth = 1
        elif tag == "li" and "wfs-alert-flag" in classes:
            self._card_depth = 1
            self._body_depth = 0
            self._in_title = False
            self._title = []
            self._body = []

    def handle_endtag(self, tag):
        if not self._card_depth:
            return
        if tag == "h3" and self._in_title:
            self._in_title = False
        if self._body_depth:
            self._body_depth -= 1
        self._card_depth -= 1
        if self._card_depth == 0:
            title = _clean(self._title)
            body = _clean(self._body)
            if title or body:
                self.items.append({"title": title, "description": body})

    def handle_data(self, data):
        if self._in_title:
            self._title.append(data)
        elif self._body_depth:
            self._body.append(data)


def parse_notices(url, markup, keywords=()):
    host = (urlparse(url).hostname or "").lower()
    if host.endswith("ncparks.gov"):
        parser = _NCParksParser()
        parser.feed(markup)
        return parser.items[:MAX_NOTICES]
    if host.endswith("dcr.virginia.gov"):
        parser = _VirginiaParser()
        parser.feed(markup)
        return parser.items[:MAX_NOTICES]
    if host.endswith("fs.usda.gov"):
        parser = _USFSParser()
        parser.feed(markup)
        terms = [k.lower() for k in keywords if len(k) > 3]
        if terms:
            matched = [
                item
                for item in parser.items
                if any(
                    term in f"{item['title']} {item['description']}".lower()
                    for term in terms
                )
            ]
            if matched:
                return matched[:MAX_NOTICES]
        return parser.items[:MAX_NOTICES]
    return []


def supports_live_notices(area):
    host = (urlparse(area["conditions"]).hostname or "").lower()
    return host.endswith(("ncparks.gov", "dcr.virginia.gov", "fs.usda.gov"))


def fetch_park_notices(area, timeout=12):
    response = requests.get(area["conditions"], timeout=timeout)
    response.raise_for_status()
    keywords = [area["name"], *area.get("aliases", [])]
    alerts = parse_notices(area["conditions"], response.text, keywords=keywords)
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), alerts
