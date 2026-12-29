// The rules of three card games, without anything to look at: blackjack, poker (Texas hold'em) and Last leaf. See card_toys.js for the tables.

export const mix = (list) => { for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; } return list; };
/** 52 cards. suit: spades, hearts, clubs, diamonds. rank: 1 is the ace, 11 to 13 are jack, queen and king. */
export const deck = () => mix(Array.from({ length: 52 }, (_, i) => ({ suit: i % 4, rank: 1 + Math.floor(i / 4) })));

// ---------------------------------------------------------------- blackjack
/** What the cards are worth. soft: an ace counts as 11 in it, so one more card cannot be too many. */
export function total(cards) {
  let n = 0, aces = 0;
  for (const c of cards) { n += Math.min(10, c.rank); aces += c.rank === 1; }
  return aces && n <= 11 ? { n: n + 10, soft: true } : { n, soft: false };
}
export const natural = (cards) => cards.length === 2 && total(cards).n === 21;
/** What a careful player does. up: the open card of the dealer. */
export function careful(cards, up, may = true) {
  const { n, soft } = total(cards), d = up.rank === 1 ? 11 : Math.min(10, up.rank), two = may && cards.length === 2;
  if (soft) return n >= 19 || (n === 18 && d < 9) ? "stand" : two && n > 12 && (d === 5 || d === 6) ? "double" : "hit";
  if (two && (n === 11 || (n === 10 && d < 10) || (n === 9 && d > 2 && d < 7))) return "double";
  return n >= 17 || (n >= 13 && d < 7) || (n === 12 && d > 3 && d < 7) ? "stand" : "hit";
}
/** How many times the stake comes back: 0 is lost, 1 is a draw, 2 is won, 2.5 is a blackjack. */
export function paid(mine, dealer) {
  const a = total(mine).n, b = total(dealer).n;
  if (a > 21) return 0;
  if (natural(mine) || natural(dealer)) return natural(mine) ? (natural(dealer) ? 1 : 2.5) : 0;
  return b > 21 || a > b ? 2 : a === b ? 1 : 0;
}

// ---------------------------------------------------------------- poker
const HANDS = ["High card", "A pair", "Two pairs", "Three of a kind", "A straight", "A flush", "A full house", "Four of a kind", "A straight flush"];
const run = (has) => { for (let top = 14; top > 4; top--) { let k = 0; while (k < 5 && has[top - k === 1 ? 14 : top - k]) k++; if (k === 5) return top; } return 0; };
/** How good the best five of up to seven cards are, as one number: the higher one wins, the same number shares. */
export function worth(cards) {
  const many = Array(15).fill(0), suits = [[], [], [], []];
  for (const c of cards) { const r = c.rank === 1 ? 14 : c.rank; many[r]++; suits[c.suit].push(r); }
  const make = (kind, ...tops) => { let n = kind; for (let i = 0; i < 5; i++) n = n * 15 + (tops[i] || 0); return n; }, down = (test) => { const out = []; for (let r = 14; r > 1; r--) if (test(many[r])) out.push(r); return out; };
  const flush = suits.find((s) => s.length > 4), four = down((n) => n === 4), three = down((n) => n === 3), two = down((n) => n === 2), all = down((n) => n > 0);
  if (flush) { const has = []; for (const r of flush) has[r] = 1; const top = run(has); if (top) return make(8, top); }
  if (four.length) return make(7, four[0], all.find((r) => r !== four[0]));
  if (three.length > 1 || (three.length && two.length)) return make(6, three[0], Math.max(three[1] || 0, two[0] || 0));
  if (flush) return make(5, ...flush.sort((a, b) => b - a).slice(0, 5));
  const top = run(many); if (top) return make(4, top);
  if (three.length) return make(3, three[0], ...all.filter((r) => r !== three[0]).slice(0, 2));
  if (two.length > 1) return make(2, two[0], two[1], all.find((r) => r !== two[0] && r !== two[1]));
  if (two.length) return make(1, two[0], ...all.filter((r) => r !== two[0]).slice(0, 3));
  return make(0, ...all.slice(0, 5));
}
export const called = (value) => HANDS[Math.floor(value / 15 ** 5)];

/** One table. Every player has chips, bet (in this round), put (in this hand), out and cards. What can be done stands in may(), and act() does it. */
export class Poker {
  constructor(chips, small = 10) { this.players = chips.map((n) => ({ chips: n, bet: 0, put: 0, out: true, cards: [] })); this.small = small; this.dealer = Math.floor(Math.random() * chips.length); this.over = true; this.board = []; }
  next(i, test) { for (let k = 1; k <= this.players.length; k++) { const j = (i + k) % this.players.length; if (test(this.players[j])) return j; } return -1; }
  get pot() { return this.players.reduce((n, p) => n + p.put, 0); }
  get high() { return Math.max(...this.players.map((p) => p.bet)); }
  pay(p, n) { n = Math.min(n, p.chips); p.chips -= n; p.bet += n; p.put += n; }
  start() {
    this.cards = deck(); this.board = []; this.round = 0; this.over = false; this.won = []; this.shown = false; this.raises = 0; this.step = this.small * 2;
    for (const p of this.players) Object.assign(p, { bet: 0, put: 0, out: p.chips <= 0, cards: p.chips > 0 ? [this.cards.pop(), this.cards.pop()] : [], acted: false });
    const here = (p) => !p.out; this.dealer = this.next(this.dealer, here);
    const first = this.players.filter(here).length === 2 ? this.dealer : this.next(this.dealer, here), second = this.next(first, here);
    this.pay(this.players[first], this.small); this.pay(this.players[second], this.small * 2); this.turn = second; this.go();
  }
  /** The next one who has something to decide, or the next cards, or the end. */
  go() {
    const left = this.players.filter((p) => !p.out);
    if (left.length === 1) return this.end();
    const open = this.next(this.turn, (p) => !p.out && p.chips > 0 && (!p.acted || p.bet < this.high)), able = left.filter((p) => p.chips > 0);
    if (open >= 0 && (able.length > 1 || this.players[open].bet < this.high)) { this.turn = open; return; }
    for (const p of this.players) { p.bet = 0; p.acted = false; } this.raises = 0; this.step = this.small * 2;
    if (this.round === 3) return this.end();
    this.round++; for (let k = this.round === 1 ? 3 : 1; k > 0; k--) this.board.push(this.cards.pop());
    this.turn = this.dealer; return this.go();
  }
  /** call: what it costs to stay. from, to: the bet that a raise may make it, or 0 and 0. */
  may(i = this.turn) {
    const p = this.players[i], call = Math.min(p.chips, this.high - p.bet), all = p.bet + p.chips, others = this.players.some((q) => q !== p && !q.out && q.chips > 0);
    return { call, from: all > this.high && others && this.raises < 5 ? Math.min(all, this.high + this.step) : 0, to: all > this.high && others && this.raises < 5 ? all : 0 };
  }
  act(what, to = 0) {
    const p = this.players[this.turn], may = this.may(); p.acted = true;
    if (what === "fold") p.out = true;
    else if (what === "raise" && may.to) { const was = this.high; to = Math.max(may.from, Math.min(may.to, Math.round(to))); this.pay(p, to - p.bet); this.step = Math.max(this.step, p.bet - was); this.raises++; for (const q of this.players) if (q !== p) q.acted = false; }
    else this.pay(p, may.call);
    this.go();
  }
  /** Shares the pot out. Who had fewer chips than the others can only win that much from each of them. */
  end() {
    const left = this.players.filter((p) => !p.out), size = this.players.length; this.shown = left.length > 1; let floor = 0;
    this.won = this.players.map(() => 0);
    for (const level of [...new Set(this.players.filter((p) => p.put).map((p) => p.put))].sort((a, b) => a - b)) {
      const share = this.players.reduce((n, p) => n + Math.max(0, Math.min(p.put, level) - floor), 0), in_ = left.filter((p) => p.put >= level); floor = level;
      const from = in_.length ? in_ : left, values = from.map((p) => (from.length > 1 ? worth([...p.cards, ...this.board]) : 1)), best = Math.max(...values), winners = from.filter((_, k) => values[k] === best).map((p) => this.players.indexOf(p)).sort((a, b) => ((a - this.dealer - 1 + size) % size) - ((b - this.dealer - 1 + size) % size));
      winners.forEach((w, k) => { this.won[w] += Math.floor(share / winners.length) + (k < share % winners.length ? 1 : 0); });
    }
    this.players.forEach((p, i) => { p.chips += this.won[i]; p.put = 0; p.bet = 0; }); this.over = true;
  }
}
/** The chance to win against others with cards that nobody knows: by playing it out many times. */
export function chance(cards, board, others, times = 90) {
  const seen = new Set([...cards, ...board].map((c) => c.suit * 13 + c.rank - 1)), rest = []; for (let i = 0; i < 52; i++) if (!seen.has(i)) rest.push({ suit: Math.floor(i / 13), rank: 1 + (i % 13) });
  let won = 0;
  for (let t = 0; t < times; t++) {
    const need = 5 - board.length + others * 2; for (let i = 0; i < need; i++) { const j = i + Math.floor(Math.random() * (rest.length - i)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
    const full = [...board, ...rest.slice(0, 5 - board.length)], mine = worth([...cards, ...full]); let same = 1, beaten = false;
    for (let k = 0; k < others && !beaten; k++) { const v = worth([rest[5 - board.length + k * 2], rest[6 - board.length + k * 2], ...full]); if (v > mine) beaten = true; else if (v === mine) same++; }
    if (!beaten) won += 1 / same;
  }
  return won / times;
}
/** What a computer player does. It knows its own cards and the board, never the cards of the others. bold: 0 to 1. */
export function decide(table, bold = 0.5) {
  const p = table.players[table.turn], others = table.players.filter((q) => !q.out && q !== p).length, may = table.may(), luck = Math.random(), fair = 1 / (others + 1), pot = table.pot;
  const good = chance(p.cards, table.board, others), sized = (part) => table.high + Math.max(table.step, Math.round((pot + may.call) * part / table.small) * table.small);
  const strong = good > fair * (1.75 - bold * 0.35), bluff = luck < 0.03 + bold * 0.07;
  if (!may.call) return (strong && luck < 0.85) || bluff ? ["raise", sized(strong ? 0.4 + luck * 0.5 : 0.45)] : ["call"];
  const price = may.call / (pot + may.call), big = may.call > p.chips * 0.4;
  if (good < price + (big ? 0.1 : 0.02) - bold * 0.03) return bluff && table.raises < 2 && !big ? ["raise", sized(0.6)] : ["fold"];
  if (good > Math.max(0.55, fair * (2.1 - bold * 0.3)) && luck < 0.6 && table.raises < 3) return ["raise", sized(0.5 + luck)];
  return ["call"];
}

// ---------------------------------------------------------------- Last leaf: the old game of crazy eights, with cards that do something
export const SKIP = 10, TURN = 11, TWO = 12, WILD = 13, FOUR = 14;
/** 108 cards. leaf: 0 to 3, or -1 for a card of every colour. n: 0 to 9, or one of the names above. */
export function leaves() {
  const all = []; for (let leaf = 0; leaf < 4; leaf++) { all.push({ leaf, n: 0 }); for (let n = 1; n < 13; n++) all.push({ leaf, n }, { leaf, n }); }
  for (let k = 0; k < 4; k++) all.push({ leaf: -1, n: WILD }, { leaf: -1, n: FOUR }); return mix(all);
}
export class LastLeaf {
  constructor(players = 4) {
    this.stock = leaves(); this.hands = Array.from({ length: players }, () => this.stock.splice(-7)); this.pile = []; this.way = 1; this.turn = 0; this.drawn = null; this.winner = -1; this.owed = 0;      // owed: cards that +2 and +4 have piled up for the one whose turn it is
    const first = this.stock.findIndex((c) => c.n < 10); this.pile.push(...this.stock.splice(first, 1)); this.leaf = this.top.leaf;
  }
  get top() { return this.pile[this.pile.length - 1]; }
  fits(c) { if (this.owed) return this.answers(c); return c.leaf < 0 || c.leaf === this.leaf || c.n === this.top.n; }
  /** A +2 can be passed on with a +2 or a +4, and a +4 with a +4. */
  answers(c) { return c.n === FOUR || (c.n === TWO && this.top.n === TWO); }
  after(steps = 1) { const n = this.hands.length; return (((this.turn + this.way * steps) % n) + n) % n; }
  take(who, many) {
    const got = [];
    for (let k = 0; k < many; k++) { if (!this.stock.length) { const top = this.pile.pop(); this.stock = mix(this.pile); this.pile = [top]; } if (!this.stock.length) break; const c = this.stock.pop(); this.hands[who].push(c); got.push(c); }
    return got;
  }
  /** Lays a card of the one whose turn it is. leaf: the colour that a card of every colour asks for. Answers what happened to whom. */
  lay(card, leaf = 0) {
    const hand = this.hands[this.turn], at = hand.indexOf(card); if (at < 0 || !this.fits(card) || this.winner >= 0 || (this.drawn && card !== this.drawn)) return null;
    hand.splice(at, 1); this.pile.push(card); this.leaf = card.leaf < 0 ? leaf : card.leaf; this.drawn = null;
    const said = { who: this.turn, card, hit: -1, got: [] };
    if (!hand.length) { this.winner = this.turn; return said; }
    if (card.n === TURN) { this.way = -this.way; if (this.hands.length === 2) { said.hit = this.after(); return said; } }
    if (card.n === TWO || card.n === FOUR) { this.owed += card.n === TWO ? 2 : 4; said.hit = this.after(); if (this.hands[said.hit].some((c) => this.answers(c))) { this.turn = said.hit; return said; } said.got = this.take(said.hit, this.owed); this.owed = 0; }
    this.turn = this.after(card.n === SKIP || card.n === TWO || card.n === FOUR ? 2 : 1); if (card.n === SKIP) said.hit = this.after(-1);
    return said;
  }
  /** One card from the stock, or all that are owed. A single one that fits may be laid at once, otherwise the turn is over. Answers the cards. */
  draw() { if (this.drawn || this.winner >= 0) return []; const owed = this.owed; this.owed = 0; const got = this.take(this.turn, owed || 1); if (!owed && got[0] && this.fits(got[0])) this.drawn = got[0]; else this.turn = this.after(); return got; }
  pass() { if (this.drawn) { this.drawn = null; this.turn = this.after(); } }
  /** What a computer player lays, or null to draw. It counts how many cards the next one holds, but does not look at them. */
  choose() {
    const hand = this.drawn ? [this.drawn] : this.hands[this.turn], can = hand.filter((c) => this.fits(c)); if (!can.length) return null;
    const own = this.hands[this.turn], many = (leaf) => own.filter((c) => c.leaf === leaf).length, close = this.hands[this.after()].length < 3;
    const value = (c) => (c.leaf < 0 ? (close || own.length < 4 ? 6 : -8) + (c.n === FOUR && close ? 6 : 0) : many(c.leaf) + (c.n > 9 ? (close ? 9 : 2) : c.n / 12)) + Math.random() * 0.5;
    const card = can.sort((a, b) => value(b) - value(a))[0], leaf = [0, 1, 2, 3].sort((a, b) => many(b) - many(a))[0]; return [card, leaf];
  }
}
