"""Read only TOPPING's public DX5 II release links. No device data is sent."""

import re
from html.parser import HTMLParser

import requests

INDEX = "https://www.toppingaudio.com/downloads"
SITE = "https://www.toppingaudio.com"
LINK = re.compile(r"/download/dx5-ii-version-v(\d{1,3})-(\d{2})-firmware-update/?")


class Releases(HTMLParser):
    def __init__(self):
        super().__init__()
        self.versions = {}

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = (dict(attrs).get("href") or "").removeprefix(SITE)
            match = LINK.fullmatch(href)
            if match:
                self.versions[tuple(map(int, match.groups()))] = SITE + href


def latest(html):
    page = Releases()
    page.feed(html)
    if page.versions:
        version = max(page.versions)
        return version, page.versions[version]


def newer(installed, release):
    match = re.fullmatch(r"[vV]?(\d{1,3})\.(\d{2})", str(installed).strip())
    return bool(match and release and tuple(map(int, match.groups())) < release[0])


def fetch(results):
    try:
        with requests.get(INDEX, timeout=(4, 8)) as response:
            response.raise_for_status()
            release = latest(response.text)
    except (requests.RequestException, ValueError):
        release = None
    results.put(release)
