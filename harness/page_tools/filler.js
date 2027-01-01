// Uses a page as its visitor would: fills in the empty fields with sensible values and presses the button that belongs to them. FOUND by a real job: a budget page was judged while
// it was still empty, so nobody saw that its chart had no names. Called once per round, and says what it did, or "" if there is nothing (more) to fill in.
(round) => {
  const shown = (e) => e.getBoundingClientRect().width > 0 && getComputedStyle(e).visibility !== "hidden" && !e.disabled && !e.readOnly;
  const label = (e) => [e.labels?.[0]?.innerText, e.getAttribute("aria-label"), e.placeholder, e.name, e.id].filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
  const mine = (e) => shown(e) && !/^(checkbox|radio|range|color|file|hidden|button|submit|reset|image|search)$/.test(e.type) && !/search|filter|find/i.test(label(e));
  const not = /delete|remove|clear|reset|cancel|close|back|menu|theme|dark|export|import|search/i, says = (b) => (b.innerText || b.value || b.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
  const away = /^(?:[×✕✖✗✘❌🗑➖−–-]\uFE0F?|x)$/iu;      // FOUND: it wrote a card and pressed the × of its column, and then the empty board was called a fault
  const press = (place) => { const all = [...place.querySelectorAll("button, input[type=submit], input[type=button], [role=button]")].filter((b) => shown(b) && !not.test(says(b) + " " + b.id) && !away.test(says(b)) && !/danger|delete|remove|\bclose\b/i.test(b.getAttribute("class") || "")); return all.find((b) => b.type === "submit" && b.form) || all.find((b) => /add|save|send|submit|calc|convert|create|go|ok/i.test(says(b))) || all[0]; };
  const fields = [...document.querySelectorAll("input, textarea, select")].filter(mine), empty = fields.filter((e) => e.tagName !== "SELECT" && !e.value);
  if (!empty.length) return "";
  const form = empty[0].form, enter = form && ![...form.elements].some((e) => /^(submit|button|image)$/.test(e.type) && shown(e));      // a form that only knows the Enter key
  let place = form || empty[0].parentElement; while (!enter && place && place !== document.body && !press(place)) place = place.parentElement;
  const button = enter ? null : place && press(place); if (!button && !enter) return "";
  const pick = (...list) => list[round % list.length], day = new Date(Date.now() - round * 864e5), two = (n) => String(n).padStart(2, "0"), date = `${day.getFullYear()}-${two(day.getMonth() + 1)}-${two(day.getDate())}`;
  const value = (e) => {
    const about = label(e);
    if (e.type === "number") { const low = e.min === "" ? -Infinity : Number(e.min), high = e.max === "" ? Infinity : Number(e.max); return String(Math.max(low, Math.min(high, pick(12, 30, 7)))); }
    if (e.type === "date") return date; if (e.type === "month") return date.slice(0, 7); if (e.type === "time") return pick("09:00", "14:30", "18:15"); if (e.type === "datetime-local") return `${date}T09:00`; if (e.type === "week") return `${day.getFullYear()}-W10`;
    if (e.type === "email" || /e-?mail/i.test(about)) return "anna@example.com"; if (e.type === "tel" || /phone/i.test(about)) return "0151 234567"; if (e.type === "url" || /\burl\b|link|address of/i.test(about)) return "https://example.com"; if (e.type === "password") return "Example-Pass-1";
    if (/amount|price|cost|number|how many|\bage\b|weight|height|quantity/i.test(about)) return pick("12", "30", "7"); if (/message|comment|describe|text/i.test(about) && e.tagName === "TEXTAREA") return "Hello, do you have bread without nuts?";
    return /your name|first name|full name|person|player/i.test(about) || (/^name\b/i.test(about) && e.form?.querySelector("textarea, input[type=email]")) ? pick("Anna", "Ben", "Clara") : pick("Coffee", "Train ticket", "Books");
  };
  const put = (e, v) => { Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value").set.call(e, v.slice(0, e.maxLength > 0 ? e.maxLength : undefined)); for (const kind of ["input", "change"]) e.dispatchEvent(new Event(kind, { bubbles: true })); };
  const said = [], word = enter ? "" : says(button).slice(0, 40) || "a button";
  for (const e of fields.filter((f) => place.contains(f))) {
    if (e.tagName === "SELECT") { const real = [...e.options].filter((o) => o.value && !o.disabled); if (real.length > 1) put(e, real[round % real.length].value); } else if (!e.value) { const v = value(e); put(e, v); said.push(`“${v}”`); }
  }
  if (enter) { setTimeout(() => form.requestSubmit(), 20); return `writing ${said.slice(0, 5).join(", ")} and pressing Enter`; }
  button.scrollIntoView({ block: "center", behavior: "instant" }); setTimeout(() => button.click(), 20);      // not at once: FOUND that an alert("Thank you!") would hold up this call for ever
  return `writing ${said.slice(0, 5).join(", ")} and clicking “${word}”`;
}
