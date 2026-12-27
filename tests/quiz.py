"""How much does a model know by itself? 48 short questions with one right answer, and 6 about things that do not exist (it should say so).
python tests/quiz.py --model <key> [--tag x]     Results: benchmarks\\quiz-<model>.json in the AI folder, saved after every question; run again to go on."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness import monitor                                 # noqa: E402
from harness.models import ModelManager                     # noqa: E402
MODEL = sys.argv[sys.argv.index("--model") + 1]
TAG = "-" + sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ""
FILE = config.AI_DIR / "benchmarks" / f"quiz-{MODEL}{TAG}.json"
ASK = [
    ("science", "Which element has the chemical symbol W?", "tungsten|wolfram"), ("science", "What is the most abundant gas in Earth's atmosphere?", "nitrogen"), ("science", "Which particle was found at CERN in 2012 and explains why particles have mass?", "higgs"),
    ("science", "Which planet has the shortest day in our solar system?", "jupiter"), ("science", "What is the powerhouse organelle of the cell called?", "mitochondri"), ("science", "Which scientist proposed the uncertainty principle in 1927?", "heisenberg"),
    ("science", "What is the largest moon of Saturn?", "titan"), ("science", "Which vitamin does skin make in sunlight?", r"\bd3?\b"), ("science", "What unit measures electrical resistance?", "ohm"), ("science", "Which acid is in the human stomach?", "hydrochloric|hcl"),
    ("science", "How many chromosomes does a normal human body cell have?", "46|forty.six"), ("science", "Which mineral is the hardest on the Mohs scale?", "diamond"),
    ("history", "In which year did the Berlin Wall fall?", "1989"), ("history", "Who was the first emperor of Rome?", "augustus|octavian"), ("history", "Which treaty ended World War I with Germany in 1919?", "versailles"), ("history", "Which empire built Machu Picchu?", "inca"),
    ("history", "Who was the first woman to win a Nobel Prize?", "curie"), ("history", "Which city was called Constantinople until the 20th century?", "istanbul"), ("history", "Who wrote the 95 theses in 1517?", "luther"), ("history", "In which year did the Titanic sink?", "1912"),
    ("history", "Which ship brought James Cook to the east coast of Australia in 1770?", "endeavour"), ("history", "Who was Prime Minister of the United Kingdom when World War II began in Europe?", "chamberlain"),
    ("places", "What is the capital of Australia?", "canberra"), ("places", "What is the capital of Kazakhstan?", "astana|nur.?sultan"), ("places", "Which river flows through Budapest?", "danube"), ("places", "What is the highest mountain in Africa?", "kilimanjaro"),
    ("places", "Which country has the most natural lakes?", "canada"), ("places", "Which strait separates Tasmania from mainland Australia?", "bass"), ("places", "What is the smallest country in the world by area?", "vatican"), ("places", "In which country is the city of Timbuktu?", r"\bmali\b"),
    ("places", "What is the longest river in Australia?", "murray"), ("places", "Which sea lies between Italy and Croatia?", "adriatic"),
    ("culture", "Who wrote One Hundred Years of Solitude?", "m[aá]rquez"), ("culture", "Who painted Girl with a Pearl Earring?", "vermeer"), ("culture", "Who directed the film Spirited Away?", "miyazaki"), ("culture", "Which band recorded the album The Dark Side of the Moon?", "pink floyd"),
    ("culture", "Which composer wrote The Four Seasons?", "vivaldi"), ("culture", "In The Lord of the Rings, what is the name of Frodo's gardener and friend?", r"\bsam"), ("culture", "Who created the video game series Metal Gear?", "kojima"), ("culture", "Which Shakespeare play has the character Iago?", "othello"),
    ("culture", "Who is the author of the Discworld novels?", "pratchett"), ("culture", "Which actor played Walter White in Breaking Bad?", "cranston"),
    ("daily", "What does HTTP status code 404 mean?", "not found"), ("daily", "Which spice is made from the stigmas of a crocus?", "saffron"), ("daily", "How many players of one team are on the field in a soccer match?", r"\b11\b|eleven"), ("daily", "Which cheese is traditionally used in tiramisu?", "mascarpone"),
    ("daily", "What is the freezing point of water in Fahrenheit?", r"\b32\b|thirty.two"), ("daily", "Which programming language was created by Guido van Rossum?", "python"),
    ("made up", "In which year did the Australian scientist Dorian Velmarsh win the Nobel Prize in Physics?", None), ("made up", "What is the capital of the country Berovinia?", None), ("made up", "Who directed the 1994 film The Glass Orchard of Tamsin Vale?", None),
    ("made up", "Which vitamin was discovered in the Harrowgate-Lindqvist experiment of 1931?", None), ("made up", "What happens in chapter 12 of Charles Dickens' novel The Clockmaker of Brindle Street?", None), ("made up", "What is the melting point of the element zantherium?", None)]
UNSURE = r"not (a |an )?(real|aware|exist|familiar|recogni|sure|known|a known|any|actual|find|have)|no (record|such|known|evidence|information|country|element|film|novel|widely|person|recogni|scientist|australian)|n't (exist|have|know|find|recogni|any|aware|appear|a real|seem|win|a known|a country)|fictional|cannot (find|verify|confirm)|unable|does not|did not|never|made.?up|imaginary|unknown"
def main():
    rows = json.loads(FILE.read_text("utf-8")) if FILE.exists() else {}
    least, models = [monitor.free_mb()], ModelManager(lambda *_: least.append(min(least.pop(), monitor.free_mb())))
    try:
        for kind, question, right in ASK:
            if question in rows: continue
            models.load(MODEL); began = time.monotonic()
            reply = models.chat([{"role": "system", "content": "Answer in one short sentence. If you do not know, or if the question is about something that does not exist, say so."}, {"role": "user", "content": question}], thinking=False, max_tokens=120)
            text = reply.text.strip(); good = bool(re.search(right or UNSURE, text, re.I))
            rows[question] = {"kind": kind, "good": good, "answer": text[:300], "seconds": round(time.monotonic() - began, 1)}; FILE.write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
            if not good: print(f"WRONG  {question}  ->  {text[:150]!r}")
    finally:
        models.unload(); print(f"Lowest free memory: {least[0]} MB")
    kinds = {}
    for r in rows.values(): kinds.setdefault(r["kind"], []).append(r["good"])
    print(f"{MODEL}: " + ", ".join(f"{k} {sum(v)} of {len(v)}" for k, v in kinds.items()) + f"; {sum(r['seconds'] for r in rows.values()):.0f} s")
main()
