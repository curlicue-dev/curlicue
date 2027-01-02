"""Maps for Chat: where places are, and the pieces of the map. Used only when a map is shown, and then it goes online.

The window never asks the internet itself: every piece comes through here, from the few addresses below and nowhere else.
What was seen once stays on this computer for a while, so that a map also opens without a connection.
Map: OpenFreeMap, with data of OpenStreetMap. Satellite: Sentinel-2 cloudless by EOX. Places: Photon, then Nominatim. All are free and need no account.
"""
import gzip
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, quote_plus, urlsplit

import config
from harness import trust
from harness.files import CommandError

SOURCES = ("https://tiles.openfreemap.org/", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/")
STYLE = "https://tiles.openfreemap.org/styles/dark"
KEPT_MB, KEPT_DAYS, MOST = 300, 60, 25                           # places on one map
_turn, _seen = threading.Lock(), {}


def _folder():
    return config.DATA_DIR / "maps"


def _get(address, seconds=20):
    try:
        with urllib.request.urlopen(urllib.request.Request(quote(address, safe="%/:=&?~#+!$,;'@()*[]{}"), headers={"User-Agent": "curlicue", "Accept-Encoding": "gzip", "Accept-Language": "en"}), timeout=seconds) as answer:
            data = answer.read(12_000_000)
            if "html" in answer.headers.get("Content-Type", ""):      # no piece of a map is a web page, and it would be kept for weeks
                raise trust.Garbled(trust.WALL)
            return (gzip.decompress(data) if answer.headers.get("Content-Encoding") == "gzip" else data), answer.headers.get("Content-Type", "application/octet-stream")
    except urllib.error.HTTPError as error:
        raise CommandError(f"The map service answered with error {error.code}.") from None
    except (OSError, EOFError) as error:
        raise CommandError(f"The map service cannot be reached. {trust.plain(error)}") from None


def piece(address):
    """A piece of a map: (bytes, kind). From this computer if it was seen before."""
    parts = urlsplit(str(address))
    if not str(address).startswith(SOURCES) or ".." in parts.path or len(str(address)) > 400:
        raise CommandError("That is not a piece of the map.")
    file = _folder() / hashlib.sha256(address.encode()).hexdigest()[:32]
    # the list of tiles changes every week, everything else only with its address
    fresh = file.exists() and time.time() - file.stat().st_mtime < (86400 if parts.path.count("/") <= 2 else KEPT_DAYS * 86400)
    if not fresh:
        try:
            data, kind = _get(address)
            file.parent.mkdir(parents=True, exist_ok=True)
            half = file.with_suffix(f".{threading.get_ident()}")
            half.write_bytes(kind.encode() + b"\n" + data)
            half.replace(file)
            return data, kind
        except (CommandError, OSError):
            if not file.exists():
                raise
    kind, _, data = file.read_bytes().partition(b"\n")
    return data, kind.decode()


def tidy():
    """Throws away the oldest pieces when they take too much room."""
    try:
        files = sorted(((f.stat().st_mtime, f.stat().st_size, f) for f in _folder().iterdir()), reverse=True)
    except OSError:
        return
    total = 0
    for _, size, file in files:
        total += size
        if total > KEPT_MB * 2**20:
            file.unlink(missing_ok=True)


POINT = re.compile(r"\s*(-?\d{1,2}(?:\.\d+)?)\s*[,; ]\s*(-?\d{1,3}(?:\.\d+)?)\s*\Z")


def _photon(words, near):
    about = f"&lat={near[0]:.2f}&lon={near[1]:.2f}" if near else ""
    rows = json.loads(_get(f"https://photon.komoot.io/api/?limit=1&lang=en&q={quote_plus(words)}{about}", 12)[0])["features"]
    if not rows:
        return None
    p, (lon, lat) = rows[0]["properties"], rows[0]["geometry"]["coordinates"]
    street = " ".join(filter(None, (p.get("housenumber"), p.get("street"))))
    told = [x for x in dict.fromkeys((street, p.get("district"), p.get("city"), p.get("state"), p.get("country"))) if x and x != p.get("name")]
    box = p.get("extent")
    return {"lat": lat, "lon": lon, "found": p.get("name") or street or words, "address": ", ".join(told), "box": [box[0], box[3], box[2], box[1]] if box else None}


def _nominatim(words, _near):
    with _turn:                                                  # their rule: one question a second
        time.sleep(1.1)
        rows = json.loads(_get(f"https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&q={quote_plus(words)}", 12)[0])
    if not rows:
        return None
    south, north, west, east = map(float, rows[0]["boundingbox"])
    return {"lat": float(rows[0]["lat"]), "lon": float(rows[0]["lon"]), "found": rows[0].get("name") or words, "address": rows[0]["display_name"][:200], "box": [west, south, east, north]}


def _place(words, near):
    point = POINT.match(words)
    if point:
        lat, lon = float(point[1]), float(point[2])
        return {"lat": lat, "lon": lon, "found": "", "address": "", "box": None} if abs(lat) <= 90 and abs(lon) <= 180 else None
    if words.lower() in _seen:
        return _seen[words.lower()]
    problem = None
    for service in (_photon, _nominatim):
        try:
            found = service(words, near)
        except (CommandError, ValueError, LookupError, TypeError) as error:
            problem = error
            continue
        if found:
            _seen[words.lower()] = found
            return found
    if isinstance(problem, CommandError):
        raise problem
    return None


def find(places):
    """places: names such as "Merewether Baths, Newcastle, Australia", or "-32.95, 151.75". One answer for each, None if nobody knows it."""
    if not isinstance(places, list) or not 0 < len(places) <= MOST:
        raise CommandError(f"A map can show 1 to {MOST} places.")
    problems = []

    def one(words, near=None):
        words = " ".join(str(words).split())[:160]
        try:
            return _place(words, near) if words else None
        except CommandError as error:
            problems.append(error)

    first = one(places[0])                                       # the others are probably near it
    with ThreadPoolExecutor(3) as pool:
        answers = [first, *pool.map(lambda p: one(p, first and (first["lat"], first["lon"])), places[1:])]
    if problems and not any(answers):
        raise problems[0]
    return answers
