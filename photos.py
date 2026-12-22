"""Fetch exact product photos from public audio storefront catalogs."""

import json
import re
import unicodedata
from collections import OrderedDict, deque
from hashlib import sha256
from urllib.parse import urlencode, urlsplit

from PyQt6.QtCore import QBuffer, QIODevice, QObject, QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QImageReader
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

STORES = (
    "www.headphonezone.in",
    "headphones.com",
    "hifigo.com",
    "shenzhenaudio.com",
    "www.linsoul.com",
)
EXCLUDE = re.compile(
    r"\b(?:replacement|covers?|adapters?|ear\s*pads?|pads?|ear\s*tips?|cases?|stands?|skins?|bundles?|accessories|headbands?|cushions?|refurbished|open box|cables?|upgrade|protectors?)\b",
    re.IGNORECASE,
)
CONDITION = re.compile(
    r"\s*\((?:anc\b|analog\b|wired\b|wireless\b|bluetooth\b|stock\b|passive\b|active\b|sample\b|[lr]\b|eq\b|default\b|.*?\b(?:tips?|pads?|insertion|mode|ohm)\b)[^()]*\)",
    re.IGNORECASE,
)
DESCRIPTORS = re.compile(
    r"^(?:in\s*ear|over\s*ear|on\s*ear|iem|iems|earphones?|headphones?|earbuds?|earpiece|hifi|hi\s*fi|hybrid|wired|wireless|bluetooth|dynamic|planar|closed|open|noise|driver|[0-9]+\s*(?:dd|ba|mm|driver)|tws|true|balanced|audiophile|professional|active|dual|studio|reference|high|full)\b",
    re.IGNORECASE,
)
VERSIONS = re.compile(
    r"\b(?:pro|plus|ultra|lite|max|mini|edition|limited|se|mk\s*\d+|v\s*\d+|ii|iii|iv|gen\s*\d+)\b",
    re.IGNORECASE,
)


def model(name):
    # Keep the device identity, dropping only measurement conditions.
    name = CONDITION.sub("", name.split("  ·  ", 1)[0])
    return " ".join(name.split())[:140]


def words(s):
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", s.replace("+", " plus ")))


def key(s):
    return words(model(s)).replace(" ", "")


def score(query, title):
    """Only accept a complete model, followed at most by a product description."""
    candidate = words(title)
    want = key(query)
    if len(want) < 4 or EXCLUDE.search(candidate):
        return 0
    parts = candidate.split()
    prefix = ""
    for i, word in enumerate(parts):
        prefix += word
        if prefix == want:
            suffix = " ".join(parts[i + 1 :])
            if not suffix:
                return 3
            if DESCRIPTORS.match(suffix) and not VERSIONS.search(suffix):
                return 2
            break
        if not want.startswith(prefix):
            break
    return 0


def products(payload, query):
    products = json.loads(payload)["resources"]["results"]["products"]
    choices = []
    for p in products:
        title = p.get("title", "")
        rank = score(query, title)
        url = p.get("image") or (p.get("featured_image") or {}).get("url")
        if not rank or not isinstance(url, str):
            continue
        if url.startswith("//"):
            url = "https:" + url
        if not re.fullmatch(r"https://cdn\.shopify\.com/s/files/[^\s]+", url):
            continue
        url += ("&" if "?" in url else "?") + "width=700"
        choices.append((rank, title, url, p.get("handle", "")))
    return sorted(choices, key=lambda x: -x[0])[:2]


def matches(payload, query):
    return [entry[:3] for entry in products(payload, query)]


def decode_image(payload):
    buf = QBuffer()
    buf.setData(payload)
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf)
    if bytes(reader.format()) not in (b"jpeg", b"png", b"webp", b"avif"):
        return None
    size = reader.size()
    if (
        min(size.width(), size.height()) < 100
        or size.width() * size.height() > 20000000
    ):
        return None
    reader.setAutoTransform(True)
    if max(size.width(), size.height()) > 700:
        reader.setScaledSize(
            size.scaled(QSize(700, 700), Qt.AspectRatioMode.KeepAspectRatio)
        )
    img = reader.read()
    if img.isNull():
        return None
    return img


def save_image(payload, path):
    img = decode_image(payload)
    if img is None:
        return False
    tmp = path.with_suffix(".part")
    if not img.save(str(tmp), "PNG"):
        return False
    tmp.replace(path)
    return True


class Photos(QObject):
    def __init__(self, parent, data):
        super().__init__(parent)
        self.folder = data / "pictures"
        self.net = QNetworkAccessManager(self)
        self.net.setTransferTimeout(6000)
        self.pending = {}

    def lookup(self, name, callback):
        query = model(name)
        cache_key = key(query)
        if len(cache_key) < 4:
            callback(None)
            return
        if cache_key in self.pending:
            self.pending[cache_key].append(callback)
            return
        path = self.folder / (sha256(cache_key.encode()).hexdigest() + ".png")
        if path.is_file() and QImageReader(str(path)).canRead():
            callback({"photo": str(path), "photo_source": "Cached product photo"})
            return
        self.pending[cache_key] = [callback]
        stores = iter(
            ("sonyworld.ae", *STORES)
            if query.casefold().startswith("sony ")
            else STORES
        )

        def finish(result):
            for notify in self.pending.pop(cache_key):
                notify(result)

        def search():
            store = next(stores, None)
            if not store:
                finish(None)
                return
            params = urlencode(
                {"q": query, "resources[type]": "product", "resources[limit]": 8}
            )

            def found(data):
                try:
                    options = matches(data, query) if data else []
                except (ValueError, KeyError, TypeError, AttributeError):
                    options = []

                def download():
                    if not options:
                        search()
                        return
                    _, title, url = options.pop(0)

                    def received(raw):
                        try:
                            if raw:
                                path.parent.mkdir(parents=True, exist_ok=True)
                                if save_image(raw, path):
                                    finish(
                                        {
                                            "photo": str(path),
                                            "photo_source": f"{title} • {store}",
                                        }
                                    )
                                    return
                        except OSError:
                            finish(None)
                            return
                        download()

                    self.request(url, 5000000, received)

                download()

            self.request(
                f"https://{store}/search/suggest.json?{params}", 1000000, found
            )

        search()

    def request(self, url, limit, callback):
        req = QNetworkRequest(QUrl(url))
        req.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        reply = self.net.get(req)

        def check():
            if reply.bytesAvailable() > limit:
                reply.abort()

        def done():
            ok = (
                reply.error() == QNetworkReply.NetworkError.NoError
                and reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                == 200
                and reply.bytesAvailable() <= limit
            )
            reply.deleteLater()
            callback(bytes(reply.readAll()) if ok else None)

        reply.readyRead.connect(check)
        reply.finished.connect(done)


# Bound repeat downloads while browsing. Forget previews at application exit.
_PREVIEWS = OrderedDict()


class GallerySearch(Photos):
    """A single cancellable search. Only the chosen image is saved to disk."""

    def __init__(self, parent, data, on_image, on_status):
        super().__init__(parent, data)
        self.image = on_image
        self.status = on_status
        self.urls = set()
        self.pages = set()
        self.fingerprints = set()
        self.queue = deque()
        self.active = 0
        self.catalogs = 0
        self.limit = 16
        self.stopped = False
        self.failed = False

    def request(self, url, limit, callback):
        def ready(data):
            if self.stopped:
                return
            if not data:
                self.failed = True
            else:
                _PREVIEWS[url] = data
                _PREVIEWS.move_to_end(url)
                while sum(map(len, _PREVIEWS.values())) > 24000000:
                    _PREVIEWS.popitem(last=False)
            callback(data)

        if url in _PREVIEWS:
            data = _PREVIEWS[url]
            QTimer.singleShot(0, lambda: ready(data))
        else:
            super().request(url, limit, ready)

    def stop(self):
        self.stopped = True
        self.deleteLater()

    def start(self, query):
        stores = (
            ("sonyworld.ae", *STORES)
            if query.casefold().startswith("sony ")
            else STORES
        )
        params = urlencode(
            {"q": query, "resources[type]": "product", "resources[limit]": 8}
        )
        self.catalogs = len(stores)
        for host in stores:
            self.request(
                f"https://{host}/search/suggest.json?{params}",
                1000000,
                lambda raw, h=host: self.found(raw, h, query),
            )
        self.pump()

    def found(self, raw, host, query):
        if self.stopped:
            return
        self.catalogs -= 1
        try:
            entries = products(raw, query) if raw else []
        except (ValueError, KeyError, TypeError, AttributeError):
            entries = []
        for _, title, url, handle in entries:
            self.enqueue(url, title, host, True)
            if isinstance(handle, str) and re.fullmatch(r"[a-zA-Z0-9_-]+", handle):
                self.gallery(f"https://{host}/products/{handle}", title)
        self.pump()

    def gallery(self, url, title):
        if url in self.pages:
            return
        self.pages.add(url)
        self.catalogs += 1

        def got(raw):
            if self.stopped:
                return
            self.catalogs -= 1
            try:
                product = json.loads(raw) if raw else {}
                images = product.get("images", [])
                if isinstance(images, list):
                    for src in images[:60]:
                        self.enqueue(
                            src, product.get("title") or title, urlsplit(url).hostname
                        )
            except (ValueError, TypeError, AttributeError):
                pass
            self.pump()

        self.request(url + ".js", 2000000, got)

    def enqueue(self, url, title, host, front=False):
        if not isinstance(url, str) or not isinstance(title, str):
            return
        if url.startswith("//"):
            url = "https:" + url
        if not re.fullmatch(r"https://cdn\.shopify\.com/s/files/[^\s]+", url):
            return
        base = url.partition("?")[0]
        if base in self.urls:
            return
        self.urls.add(base)
        version = re.search(r"[?&]v=(\d+)", url)
        params = f"?v={version[1]}&" if version else "?"
        entry = (base + params + "width=700", title, host)
        if front:
            self.queue.appendleft(entry)
        else:
            self.queue.append(entry)

    def more(self):
        self.limit += 16
        self.pump()

    def pump(self):
        if self.stopped:
            return
        while (
            self.queue
            and self.active < 2
            and len(self.fingerprints) + self.active < self.limit
        ):
            url, title, host = self.queue.popleft()
            self.active += 1
            self.request(
                url, 5000000, lambda raw, t=title, h=host: self.received(raw, t, h)
            )
        self.status(
            bool(self.active or self.catalogs),
            bool(self.queue and len(self.fingerprints) >= self.limit),
        )

    def received(self, raw, title, host):
        if self.stopped:
            return
        self.active -= 1
        img = decode_image(raw) if raw else None
        if img is None:
            self.failed = True
        if img is not None:
            thumb = img.scaled(
                48,
                48,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ).convertToFormat(img.Format.Format_RGB32)
            fingerprint = sha256(
                thumb.constBits().asstring(thumb.sizeInBytes())
            ).digest()
            if fingerprint not in self.fingerprints:
                self.fingerprints.add(fingerprint)
                self.image(img, title, host)
        self.pump()
