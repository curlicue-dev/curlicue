"""Programs with mistakes in them, for the coding test: the model gets the rules and a program that breaks some of them, and sends back one that is right.

Every program here runs and gets the easy examples right, so the mistakes have to be found by reading. The right answers come from the functions, written apart from the broken programs.
"""
from fractions import Fraction


def shelf(t):
    head, *commands = t.split(";")
    size, now, kept, out = int(head), 0, {}, []                  # name: (value, end), the longest unused first
    for command in commands:
        word, *rest = command.split()
        if word == "wait":
            now += int(rest[0])
        kept = {k: v for k, v in kept.items() if v[1] > now}
        if word == "put":
            name, value, lasts = rest
            kept.pop(name, None)
            if len(kept) == size:
                kept.pop(next(iter(kept)))
            kept[name] = (value, now + int(lasts))
        elif word == "get":
            if rest[0] in kept:
                kept[rest[0]] = kept.pop(rest[0])
                out.append(kept[rest[0]][0])
            else:
                out.append("-")
    return " ".join(out)


SHELF = '''import sys

class Shelf:
    def __init__(self, size):
        self.size, self.now, self.items, self.order = size, 0, {}, []

    def wait(self, n):
        self.now += n

    def put(self, name, value, lasts):
        if len(self.items) >= self.size:
            oldest = self.order.pop(0)
            del self.items[oldest]
        if name in self.order:
            self.order.remove(name)
        self.items[name] = (value, self.now + lasts)
        self.order.append(name)

    def get(self, name):
        if name not in self.items:
            return "-"
        value, end = self.items[name]
        if end < self.now:
            del self.items[name]
            self.order.remove(name)
            return "-"
        return value

head, *commands = sys.argv[1].split(";")
shelf, out = Shelf(int(head)), []
for command in commands:
    word, *rest = command.split()
    if word == "wait":
        shelf.wait(int(rest[0]))
    elif word == "put":
        shelf.put(rest[0], rest[1], int(rest[2]))
    else:
        out.append(shelf.get(rest[0]))
print(" ".join(out))
'''


def basket(t):
    items, code = t.split("|")
    total = Fraction(0)
    for item in items.split():
        many, price = (int(p) for p in item.split("x"))
        total += (many - many // 3) * price                      # every third one is free
    if code.startswith("-") and code.endswith("%"):
        total -= total * int(code[1:-1]) / 100
    elif code.startswith("-"):
        total = max(Fraction(0), total - int(code[1:]))
    cents = int(total + Fraction(1, 2))                          # half a cent goes up
    return str(cents + (0 if cents >= 5000 or not cents else 495))


BASKET = '''function solve(text) {
  const [items, code] = text.split("|");
  let total = 0, count = 0;
  for (const item of items.split(" ")) {
    const [many, price] = item.split("x").map(Number);
    count += many;
    total += many * price;
    if (many >= 3) total -= price;
  }
  if (code.endsWith("%")) total -= Math.round(total * parseInt(code.slice(1)) / 100);
  else if (code) total -= Number(code.slice(1));
  if (total > 5000) return String(total);
  return String(total + 495);
}
'''

def parcels(t):
    """A long list of rules, of which some overrule others."""
    out = []
    for line in t.split(";"):
        kind, grams, zone, day, *marks = line.split()
        grams, price = int(grams), None
        if grams > 20000 or kind == "letter" and grams > 500 or "frozen" in marks and zone == "3":
            out.append("refused")
            continue
        if kind == "letter":
            price = 120 if grams <= 50 else 210
        else:
            price = {"1": 500, "2": 800, "3": 1500}[zone] + max(0, -(-(grams - 1000) // 500)) * (50 if zone == "1" else 90)
        if "frozen" in marks:
            price += 700
        if day in ("sat", "sun") and kind != "letter":
            price += price // 10
        if "member" in marks and "frozen" not in marks:
            price -= min(200, price // 5)
        if "insured" in marks:
            price += 250 if kind != "letter" else 100
        out.append(str(price))
    done = [int(p) for p in out if p != "refused"]
    return " ".join([*out, f"total={sum(done) - (sum(done) // 20 if len(done) >= 3 else 0)}"])


RULES = """The text is a list of things to send, separated by ; and each written as KIND GRAMS ZONE DAY and then any number of marks, separated by spaces. KIND is letter or parcel, ZONE is 1, 2 or 3, DAY is mon, tue, wed, thu, fri, sat or sun, and the marks are frozen, member and insured, in any order. Work out the price of each in cents. All divisions are rounded down, unless a rule says otherwise. The rules count in this order:
1. These are refused, and print refused instead of a price: anything over 20000 grams, a letter over 500 grams, and anything frozen to zone 3.
2. A letter costs 120 up to and including 50 grams, and 210 above that, in every zone.
3. A parcel costs 500 in zone 1, 800 in zone 2 and 1500 in zone 3. That covers the first 1000 grams. Each further 500 grams, also when only begun, costs 50 more in zone 1 and 90 more in the other zones.
4. Frozen adds 700.
5. On sat and sun a parcel costs a tenth more, counted from the price so far. Letters do not.
6. A member pays a fifth less, counted from the price so far, but never more than 200 less. Frozen things get nothing off.
7. Insured adds 250 to a parcel and 100 to a letter. Nothing is taken off that, and no weekend is added to it.
Print the prices in the order of the list, separated by spaces, then a space and total=N, the sum of all prices without the refused things. If three or more things are not refused, a twentieth of that sum is taken off the total."""

ASK = "The program below is meant to follow these rules, but it has several mistakes. Find them all and send the whole corrected program.\n\nThe rules: {}\n\nThe program:\n```\n{}```"
TASKS = {
    "parcels": (parcels, RULES,
        ["letter 50 1 mon", "parcel 1001 2 sat member", "letter 501 1 mon;parcel 900 3 tue frozen;parcel 20001 1 wed", "parcel 2500 1 sun frozen member;letter 51 3 sat member insured", "parcel 1500 1 fri insured member;letter 20 2 sun;parcel 1000 3 sat",
         "parcel 20000 3 sun insured member", "letter 500 2 thu frozen member;letter 50 3 sat frozen", "parcel 1 1 mon member;parcel 2 2 tue;parcel 3 3 wed;letter 600 1 thu", "parcel 3001 2 sat frozen insured member", "parcel 700 2 mon;letter 900 1 tue;parcel 1000 1 wed"]),
    "mend the shelf": (shelf, ASK.format("The text is a size and then commands, separated by ; for a store that holds at most that many things. put NAME VALUE N stores a value that lasts N minutes; under a name that is there already it replaces the old one. wait N lets N minutes pass. A thing is gone as soon as its minutes are over: one put for 5 minutes is there after 4 and gone after 5. get NAME prints the value, or - if it is not there. If the store is full when a new name is put, the thing that was not used for the longest time has to go; put and a get that finds something both count as use. Things that are gone take no room. Print all answers separated by spaces.", SHELF),
        ["2;put a 1 9;get a;get b", "2;put a 1 9;put b 2 9;put c 3 9;get a;get c", "2;put a 1 9;put b 2 9;get a;put c 3 9;get a;get b", "2;put a 1 5;wait 4;get a;wait 1;get a", "2;put a 1 9;put b 2 9;put b 3 9;get a;get b",
         "2;put a 1 9;put b 2 2;wait 3;put c 3 9;get a;get b;get c", "1;put a 1 2;wait 1;put a 2 2;wait 1;get a", "3;put a 1 9;put b 2 9;put c 3 9;get a;put b 4 9;put d 5 9;get c;get a;get b;get d"]),
    "mend the basket": (basket, ASK.format("The text is a basket, then | and a discount that may be empty. The basket is a list of items separated by spaces, each written as COUNTxPRICE with the price in cents. Of every item, each third piece is free: of 7 pieces 2 are free. A discount is either -N% for N percent, or -N for N cents; it is taken off the sum after the free pieces, and the result never goes below 0. Only then it is rounded to whole cents, and half a cent goes up. Sending costs 495 cents more, unless the rounded sum is 5000 or more, or exactly 0. Return the amount to pay in cents.", BASKET),
        ["2x100|", "3x200 1x50|-10%", "7x100|", "1x5000|", "1x300|-500", "1x105|-10%", "6x999 2x1250|-5%", "1x5001|-1", "9x10 1x5|-50%", "1x400|-400"]),
}
