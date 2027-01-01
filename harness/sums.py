"""Adds up the columns of a table. MEASURED: small models find the right table and then add wrong (11,604 instead of 2,539). So the totals are worked out here,
and stand above the table when a model gets it. What is not clear, such as 1,234 that may be a fraction or a thousand, is left alone: no total is better than a wrong one."""
import csv
import io
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

ROWS = 50_000
NO_SUM = re.compile(r"(^|[\W_])(id|ids|nr|no|num|number|nummer|zip|plz|postcode|phone|telefon|mobile|year|jahr|month|monat|day|tag|date|datum|code|iban|account|konto|week|woche|lat|lon|latitude|longitude|version)([\W_]|$)", re.I)
NO_TOTAL = re.compile(r"(^|[\W_])(balance|saldo|kontostand|stand|z\u00e4hlerstand|reading|odometer|stock|bestand|level|price|preis|rate|kurs|temp|temperature|temperatur|percent|prozent|weight|gewicht|height|age|alter|score|rating)([\W_]|$)|[%\u00b0]", re.I)   # adding these up says nothing
ENDS = re.compile(r"^\W*(grand |sub)?(total|totals|sum|summe|gesamt|insgesamt|zwischensumme)\b", re.I)
MONEY = re.compile(r"^(EUR|USD|GBP|CHF|AUD|CAD|[€$£¥])?\s*|\s*(EUR|USD|GBP|CHF|AUD|CAD|[€$£¥])$", re.I)
DATED = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.]\d{1,2}\b|^\d{1,2}[./-](\d{1,2})[./-](\d{4})\b")


def _numbers(cells):
    """The cells as numbers, None where one is empty. Nothing at all when they are no numbers, or can be read in two ways."""
    plain = []
    for cell in cells:
        text = MONEY.sub("", cell.strip()).replace("\u00a0", "").replace("\u202f", "").replace("\u2212", "-").strip()
        if text[:1] == "(" and text[-1:] == ")":                 # how bookkeepers write a minus
            text = "-" + text[1:-1]
        plain.append(re.sub(r"(?<=\d) (?=\d{3}\b)|(?<=\d)['’](?=\d{3}\b)", "", text))
    full = [t for t in plain if t not in ("", "-")]
    if len(full) < 2 or not all(re.fullmatch(r"[-+]?[\d.,]*\d", t) for t in full):
        return None
    commas, points = [t for t in full if "," in t], [t for t in full if "." in t]
    decimal = "."
    if commas:
        both = [t for t in commas if "." in t]
        if both:
            if len({t.rfind(",") > t.rfind(".") for t in both}) > 1:
                return None
            decimal = "," if both[0].rfind(",") > both[0].rfind(".") else "."
        elif any(not re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+", t) for t in commas):
            decimal = ","
        elif not any(t.count(",") > 1 for t in commas):
            return None                                          # 1,234: one and a bit, or a thousand?
    elif any(t.count(".") > 1 for t in points):
        decimal = ","
    elif points and all(re.fullmatch(r"[-+]?[1-9]\d{0,2}\.\d{3}", t) for t in points):
        return None                                              # 1.234 is a thousand in half of Europe
    found = []
    for t in plain:
        if t in ("", "-"):
            found.append(None)
            continue
        whole, _, part = t.partition(decimal) if decimal in t else (t, "", "")
        other = "," if decimal == "." else "."
        if other in whole and not re.fullmatch(rf"[-+]?\d{{1,3}}(\{other}\d{{3}})+", whole) or other in part or decimal in part:
            return None
        try:
            found.append(Decimal(whole.replace(other, "") + (f".{part}" if part else "")))
        except InvalidOperation:
            return None
    return found


def _say(number):
    number = round(number, 2)
    return f"{number:f}".rstrip("0").rstrip(".") if "." in f"{number:f}" else f"{number:f}"


def _rows(text):
    lines = [line for line in text.splitlines()[:ROWS] if line.strip()]
    if len(lines) < 3:
        return []
    sample = lines[:20]
    counts = {sign: [line.count(sign) for line in sample] for sign in "\t;,|"}
    sign = max(counts, key=lambda s: (min(counts[s]) > 0, min(counts[s]), s != ","))
    if not min(counts[sign]):
        return []
    try:
        return [[c.strip() for c in row] for row in csv.reader(io.StringIO("\n".join(lines)), delimiter=sign)]
    except csv.Error:
        return []


def _day(cell):
    """A date as something that can be put in order, or None."""
    if m := re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", cell):
        return int(m[1]), int(m[2]), int(m[3])
    if m := re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})\b", cell):      # 03/04/2025 can be read in two ways
        return int(m[3]), int(m[2]), int(m[1])
    return None


def _climbs(columns, found):
    """What a meter used from date to date, if this column only ever goes up with the dates. Otherwise nothing."""
    for column in columns:
        days = [_day(c) for c in column]
        if None in days or None in found or len(found) < 3 or len(set(days)) < len(days):
            continue
        steps = sorted(zip(days, column, found))
        if steps[0][2] > 0 and all(b[2] >= a[2] for a, b in zip(steps, steps[1:])) and steps[-1][2] > steps[0][2]:
            return steps
    return []


def _table(rows):
    wide = len(rows[0]) if rows else 0
    if wide < 2 or len(rows) < 3 or any(re.fullmatch(r"[-+\d.,]+", c) for c in rows[0]) or not all(rows[0][:1]):      # without titles nobody knows what was added up
        return []
    titles, body = rows[0], [(r + [""] * wide)[:wide] for r in rows[1:] if any(r)]
    ends = [r for r in body if any(ENDS.match(c) for c in r)]
    body = [r for r in body if r not in ends]
    if len(body) < 2:
        return []
    columns = [[r[n] for r in body] for n in range(wide)]
    sums = {n: found for n in range(wide) if titles[n] and not NO_SUM.search(titles[n]) and (found := _numbers(columns[n]))}
    said, plain = [], {}
    for n, found in list(sums.items())[:12]:
        real = [v for v in found if v is not None]
        if steps := _climbs(columns, found):                     # MEASURED: with a total for each year, a model added up the readings of a meter
            first, last = steps[0], steps[-1]
            said.append(f"- {titles[n]}: it only ever goes up, like a meter. Used from {first[1]} to {last[1]}: {_say(last[2] - first[2])}"
                        + (" (" + ", ".join(f"{a[1]} to {b[1]}: {_say(b[2] - a[2])}" for a, b in zip(steps, steps[1:])) + ")" if 3 <= len(steps) <= 25 else "")
                        + ("" if NO_TOTAL.search(titles[n]) else f". Only if these are amounts and not a meter: total {_say(sum(real))}"))
            continue
        if not NO_TOTAL.search(titles[n]):
            plain[n] = found
        said.append(f"- {titles[n]}: " + (f"total {_say(sum(real))}, " if n in plain else "") + f"average {_say(sum(real) / len(real))}, smallest {_say(min(real))}, largest {_say(max(real))}, {len(real)} values. "
                    f"First {_say(real[0])}, last {_say(real[-1])}, last minus first {_say(real[-1] - real[0])}")
    if not said:
        return []
    groups = []
    for n in range(wide):
        if n in sums:
            continue
        when = [DATED.match(c) for c in columns[n]]
        if sum(map(bool, when)) >= 0.9 * len(body):
            years = [m and (m[1] or m[4]) for m in when]
            groups.append((f"{titles[n]}, by year", years))
            if len(set(years)) <= 2:
                groups.append((f"{titles[n]}, by month", [m and f"{m[1] or m[4]}-{int(m[2] or m[3]):02}" for m in when]))
        elif 2 <= len(many := Counter(c for c in columns[n] if c)) <= 20 and len(many) <= len(body) / 2:
            groups.append((titles[n], columns[n]))
    for title, keys in groups[:4]:
        known = list(dict.fromkeys(k for k in keys if k))
        if not 2 <= len(known) <= 24:
            continue
        for n, found in list(plain.items())[:3]:
            said.append(f"- {titles[n]} for each {title}: " + ", ".join(f"{k[:40]} {_say(sum(v for v, own in zip(found, keys) if own == k and v is not None))}" for k in known))
    return [f"{len(body)} rows" + (f", without {len(ends)} that held a total already" if ends else "") + ":", *said]


def told(text):
    """What the columns of a table add up to, in words for a model. "" when there is nothing to add."""
    parts = re.split(r"^## Sheet: (.*)$", text, flags=re.M)
    sheets = [("", parts[0])] if len(parts) == 1 else list(zip(parts[1::2], parts[2::2]))[:12]
    out = []
    for name, part in sheets:
        if found := _table(_rows(part)):
            out += [f"Sheet {name}, {found[0]}" if name else found[0], *found[1:]]
    return "Worked out by Curlicue from the table below, so these numbers are exact:\n" + "\n".join(out)[:6000] if out else ""
