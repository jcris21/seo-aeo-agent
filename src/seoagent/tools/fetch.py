"""Fetch a competitor page and extract its outline. SSRF-safe: http(s) only, public IPs only, size-capped."""
from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse

import requests

MAX_BYTES = 1_500_000


def _assert_public(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"blocked url: {url}")
    for info in socket.getaddrinfo(parsed.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"blocked non-public address for {parsed.hostname}")


class _Outline(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title, self.headings, self.words, self._tag, self._skip = "", [], 0, "", 0

    def handle_starttag(self, tag, attrs):
        self._tag = tag
        if tag in ("script", "style", "noscript"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
        self._tag = ""

    def handle_data(self, data):
        if self._skip:
            return
        text = data.strip()
        if not text:
            return
        if self._tag == "title":
            self.title += text
        elif self._tag in ("h1", "h2", "h3"):
            self.headings.append((self._tag, text))
        self.words += len(re.findall(r"\w+", text))


def fetch_page(ctx, *, url: str) -> dict:
    if ctx.mock:
        return {"url": url, "title": "mock", "headings": [("h2", "Mock heading A"), ("h2", "Mock heading B")], "word_count": 350}
    _assert_public(url)
    resp = requests.get(url, timeout=12, headers={"User-Agent": "seo-agent/0.1"}, stream=True)
    body = resp.raw.read(MAX_BYTES, decode_content=True).decode("utf-8", errors="ignore")
    parser = _Outline()
    parser.feed(body)
    return {"url": url, "title": parser.title, "headings": parser.headings[:40], "word_count": parser.words}
