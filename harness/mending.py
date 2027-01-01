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

ASK = "The program below is meant to follow these rules, but it has several mistakes. Find them all and send the whole corrected program.\n\nThe rules: {}\n\nThe program:\n```\n{}```"
TASKS = {
    "mend the shelf": (shelf, ASK.format("The text is a size and then commands, separated by ; for a store that holds at most that many things. put NAME VALUE N stores a value that lasts N minutes; under a name that is there already it replaces the old one. wait N lets N minutes pass. A thing is gone as soon as its minutes are over: one put for 5 minutes is there after 4 and gone after 5. get NAME prints the value, or - if it is not there. If the store is full when a new name is put, the thing that was not used for the longest time has to go; put and a get that finds something both count as use. Things that are gone take no room. Print all answers separated by spaces.", SHELF),
        ["2;put a 1 9;get a;get b", "2;put a 1 9;put b 2 9;put c 3 9;get a;get c", "2;put a 1 9;put b 2 9;get a;put c 3 9;get a;get b", "2;put a 1 5;wait 4;get a;wait 1;get a", "2;put a 1 9;put b 2 9;put b 3 9;get a;get b",
         "2;put a 1 9;put b 2 2;wait 3;put c 3 9;get a;get b;get c", "1;put a 1 2;wait 1;put a 2 2;wait 1;get a", "3;put a 1 9;put b 2 9;put c 3 9;get a;put b 4 9;put d 5 9;get c;get a;get b;get d"]),
    "mend the basket": (basket, ASK.format("The text is a basket, then | and a discount that may be empty. The basket is a list of items separated by spaces, each written as COUNTxPRICE with the price in cents. Of every item, each third piece is free: of 7 pieces 2 are free. A discount is either -N% for N percent, or -N for N cents; it is taken off the sum after the free pieces, and the result never goes below 0. Only then it is rounded to whole cents, and half a cent goes up. Sending costs 495 cents more, unless the rounded sum is 5000 or more, or exactly 0. Return the amount to pay in cents.", BASKET),
        ["2x100|", "3x200 1x50|-10%", "7x100|", "1x5000|", "1x300|-500", "1x105|-10%", "6x999 2x1250|-5%", "1x5001|-1", "9x10 1x5|-50%", "1x400|-400"]),
}
