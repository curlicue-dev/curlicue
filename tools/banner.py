"""Draws the pictures of the GitHub page from the app's own squirrel: docs/art/banner-dark.gif and -light.gif (the tail draws itself, the nut is
tossed) social.png, the picture
that a link to the project shows, avatar.png, the picture of the account,
and the animation of the installer in ui/setup. Usage: python tools/banner.py"""
import struct
import sys
import tempfile
import zlib
from collections import Counter
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
from harness.pages import PageResult, _Browser, _Tab        # noqa: E402

WIDE, HIGH, SCALE, STEPS = 880, 260, 2, 60                  # dots, twice as fine for sharp screens, and how many pictures in a round
LOOKS = {"dark": ("#262522", "#d9c7a3", "#fffdf8", "#f3efe6", "#aaa498"), "light": ("#f6f3ec", "#765e30", "#3a2f1a", "#2b2822", "#6d675b")}
APP = ("#1f1e1c", "#d9c7a3", "#fffaf0", "#f0eee9", "#b8b4ac")      # the app itself in dark, for the installer
ROUND = 4000                                                # milliseconds


def read_png(data):
    """(width, rows of RGB bytes) of a picture that Edge made."""
    at, packed = 8, b""
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        if kind == b"IHDR":
            wide, high, depth, colour = struct.unpack(">IIBB", data[at + 8:at + 18])
        if kind == b"IDAT":
            packed += data[at + 8:at + 8 + size]
        at += 12 + size
    assert depth == 8 and colour in (2, 6)
    raw, each = zlib.decompress(packed), 3 if colour == 2 else 4
    line, rows, before = wide * each, [], bytearray(wide * each)
    for y in range(high):
        how, now = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        if how == 2:
            now = bytearray((a + b) & 255 for a, b in zip(now, before))
        elif how:
            for i in range(line):
                left, up, corner = now[i - each] if i >= each else 0, before[i], before[i - each] if i >= each else 0
                if how == 1:
                    guess = left
                elif how == 3:
                    guess = (left + up) // 2
                else:
                    p = left + up - corner
                    guess = min((left, up, corner), key=lambda v: abs(p - v))
                now[i] = (now[i] + guess) & 255
        rows.append(bytes(now) if each == 3 else bytes(v for i, v in enumerate(now) if i % 4 != 3))
        before = now
    return wide, rows


def squeeze(pixels, bits):
    """The LZW of GIF."""
    clear, end = 1 << bits, (1 << bits) + 1
    out, hold, held, size, known, following = bytearray(), 0, 0, bits + 1, {}, end + 1

    def put(code):
        nonlocal hold, held
        hold |= code << held
        held += size
        while held >= 8:
            out.append(hold & 255)
            hold >>= 8
            held -= 8
    put(clear)
    word = pixels[0]
    for p in pixels[1:]:
        code = known.get((word, p))
        if code is not None:
            word = code
            continue
        put(word)
        if following < 4096:
            known[word, p] = following
            following += 1
            if following > 1 << size and size < 12:
                size += 1
        else:
            put(clear)
            known, following, size = {}, end + 1, bits + 1
        word = p
    put(word)
    put(end)
    if held:
        out.append(hold & 255)
    return bytes(out)


def write_gif(file, whole, moving, left, entire=False):
    """whole: the rows of RGB of the first picture, with its time in hundredths of a second. moving: [(rows, time)] of the part that changes,
    which starts so many dots from the left. Only what really changed from one picture to the next is stored,
    unless entire: the installer shows them with a program that cannot put parts together."""
    colours = lambda row: [row[x:x + 3] for x in range(0, len(row), 3)]
    first, parts = [colours(row) for row in whole[0]], [([colours(row) for row in rows], wait) for rows, wait in moving]
    count = Counter()
    for rows in (first, *(rows for rows, _ in parts)):
        for row in rows:
            count.update(row)
    table = [c for c, _ in count.most_common(256)]
    near = {c: i for i, c in enumerate(table)}
    for c in count:
        if c not in near:
            near[c] = min(range(len(table)), key=lambda i: sum((a - b) ** 2 for a, b in zip(c, table[i])))
    wide, high = len(first[0]), len(first)
    out = bytearray(b"GIF89a" + struct.pack("<HHBBB", wide, high, 0xF7, 0, 0) + b"".join(table).ljust(768, b"\0") + b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\0\0\0")

    def add(rows, x, y, wait):
        data = squeeze(b"".join(rows), 8)
        out.extend(b"\x21\xF9\x04\x04" + struct.pack("<H", wait) + b"\0\0\x2C" + struct.pack("<HHHHB", x, y, len(rows[0]), len(rows), 0) + b"\x08")
        for i in range(0, len(data), 255):
            out.extend(bytes([len(data[i:i + 255])]) + data[i:i + 255])
        out.append(0)
    now = [bytes(near[c] for c in row) for row in first]
    add(now, 0, 0, whole[1])
    before = [row[left:left + len(parts[0][0][0])] for row in now]
    for rows, wait in parts:
        now = [bytes(near[c] for c in row) for row in rows]
        other = [y for y in range(high) if now[y] != before[y]] or [0]
        top, bottom = (0, high) if entire else (other[0], other[-1] + 1)
        columns = [x for x in range(len(now[0])) if any(now[y][x] != before[y][x] for y in other)] or [0]
        a, b = (0, len(now[0])) if entire else (columns[0], columns[-1] + 1)
        add([row[a:b] for row in now[top:bottom]], left + a, top, wait)
        before = now
    file.write_bytes(bytes(out) + b"\x3B")


PAGE = """(async () => {{
  const {{ squirrel }} = await import("/js/squirrel.js"), [ground, mark, eye, ink, soft] = {look}, big = {big}, root = document.documentElement, body = document.body;
  body.replaceChildren();
  root.style.cssText = `--mark: ${{mark}}; --mark-eye: ${{eye}}`;
  body.style.cssText = `display: flex; align-items: center; justify-content: center; gap: ${{big ? 64 : 40}}px; margin: 0; width: 100vw; height: 100vh; overflow: hidden; background: ${{ground}}`;
  const one = window.one = squirrel(big ? 300 : 156), words = document.createElement("div"), name = document.createElement("div"), line = document.createElement("div");
  one.style.cssText = "flex: none; overflow: visible";
  name.style.cssText = `font: 600 ${{big ? 136 : 84}}px/1.1 "Sitka Display", "Sitka Text", Sitka, Georgia, serif; color: ${{ink}}`;
  line.style.cssText = `font: ${{big ? 35 : 22}}px/1.4 "Segoe UI", sans-serif; color: ${{soft}}; margin-top: ${{big ? 10 : 3}}px`;
  name.textContent = "Curlicue"; line.textContent = "Your own AI, on your own PC";
  words.append(name, line); body.append(one, words);
  await document.fonts.ready;
  const r = one.getBoundingClientRect();
  return JSON.stringify([Math.floor(r.x) - 8, 0, Math.ceil(r.width) + 16, innerHeight]);
}})()"""


def main():
    import base64
    import json
    from main import Harness
    art = HOME / "docs" / "art"
    art.mkdir(parents=True, exist_ok=True)
    (HOME / "ui" / "setup").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
        harness = Harness(Path(box) / "h.db", port=0)
        harness.start()
        site = type("Site", (), {"origin": f"http://{harness.centre.address}"})
        browser = _Browser(site.origin, (WIDE, HIGH))
        tab = _Tab(browser, PageResult(), site)

        def size(wide, high, scale):
            tab.call("Emulation.setDeviceMetricsOverride", width=wide, height=high, deviceScaleFactor=scale, mobile=False)

        def picture(area):
            x, y, wide, high = area
            data = tab.call("Page.captureScreenshot", format="png", clip={"x": x, "y": y, "width": wide, "height": high, "scale": 1})["data"]
            return base64.b64decode(data)
        try:
            tab.open(harness.centre.launch_address())
            tab.pump(1)
            for name, look in LOOKS.items():
                size(WIDE, HIGH, SCALE)
                area = json.loads(tab.evaluate(PAGE.format(look=json.dumps(look), big="false"), 20))
                tab.evaluate("one.at()")
                _, whole = read_png(picture((0, 0, WIDE, HIGH)))
                moving = []
                # The finished logo comes first, because that is what stands still where pictures may not move. Then the line unwinds, and draws itself again
                for t in [n / STEPS for n in (*range(int(STEPS * 0.8), STEPS), *range(int(STEPS * 0.78)))]:
                    tab.evaluate(f"one.at({t})")
                    moving.append((read_png(picture(area))[1], round(ROUND / STEPS / 10)))
                write_gif(art / f"banner-{name}.gif", (whole, 260), moving, area[0] * SCALE)
                print(f"banner-{name}.gif, {(art / f'banner-{name}.gif').stat().st_size // 1024} KB, {len(moving) + 1} pictures")
            for dots in (200, 250, 300, 400):                    # for the window of the installer, on screens of 100 to 200%
                size(dots, dots, 1)
                tab.evaluate(PAGE.format(look=json.dumps(APP), big="false"), 20)
                tab.evaluate(f"one.nextSibling.remove(); one.setAttribute('width', {dots * 0.86}); one.setAttribute('height', {dots * 0.86}); one.at()")
                shown = lambda: read_png(picture((0, 0, dots, dots)))[1]
                whole, moving = shown(), []
                for t in [n / 100 for n in (*range(80, 100), *range(78))]:
                    tab.evaluate(f"one.at({t})")
                    moving.append((shown(), ROUND // 1000))
                write_gif(HOME / "ui" / "setup" / f"squirrel-{dots}.gif", (whole, 100), moving, 0, entire=True)
            size(1280, 640, 1)
            tab.evaluate(PAGE.format(look=json.dumps(LOOKS["dark"]), big="true"), 20)
            tab.evaluate("one.at()")
            (art / "social.png").write_bytes(picture((0, 0, 1280, 640)))
            size(500, 500, 1)
            tab.evaluate(PAGE.format(look=json.dumps(LOOKS["dark"]), big="true") , 20)
            tab.evaluate("one.at(); one.nextSibling.remove()")
            (art / "avatar.png").write_bytes(picture((0, 0, 500, 500)))
        finally:
            browser.close()
            harness.stop()


if __name__ == "__main__":
    main()
