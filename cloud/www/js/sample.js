// The file that the race on the website edits. It is a whole program and it runs: python, no packages
export const sample = String.raw`"""Keeps track of habits: what was done on which day, and how long a run is."""
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

DAY = timedelta(days=1)


@dataclass
class Habit:
    name: str
    goal: int = 7
    days: set = field(default_factory=set)
    notes: dict = field(default_factory=dict)

    def done_on(self, day, note=""):
        """Marks a day. Marking it twice changes nothing."""
        self.days.add(day)
        if note:
            self.notes[day] = note

    def undo(self, day):
        self.days.discard(day)
        self.notes.pop(day, None)

    def longest_run(self):
        """The most days in a row on which it was done."""
        best = now = 0
        before = None
        for day in sorted(self.days):
            now = now + 1 if before and day - before == DAY else 1
            best = max(best, now)
            before = day
        return best

    def current_run(self, today):
        """The days in a row up to today. Today may still be open."""
        day = today if today in self.days else today - DAY
        run = 0
        while day in self.days:
            run += 1
            day -= DAY
        return run

    def this_week(self, today):
        monday = today - timedelta(days=today.weekday())
        return sum(monday <= day <= today for day in self.days)

    def reached(self, today):
        return self.this_week(today) >= self.goal


class Tracker:
    def __init__(self, path):
        self.path = Path(path)
        self.habits = {}
        if self.path.exists():
            self.load()

    def add(self, name, goal=7):
        name = name.strip()
        if not name:
            raise ValueError("A habit needs a name.")
        if name in self.habits:
            raise ValueError(f"{name} is there already.")
        if not 1 <= goal <= 7:
            raise ValueError("The goal is 1 to 7 days a week.")
        self.habits[name] = Habit(name, goal)
        return self.habits[name]

    def remove(self, name):
        del self.habits[name]

    def rename(self, old, new):
        if new in self.habits:
            raise ValueError(f"{new} is there already.")
        habit = self.habits.pop(old)
        habit.name = new
        self.habits[new] = habit

    def save(self):
        rows = [
            {
                "name": habit.name,
                "goal": habit.goal,
                "days": [day.isoformat() for day in sorted(habit.days)],
                "notes": {day.isoformat(): text for day, text in habit.notes.items()},
            }
            for habit in self.habits.values()
        ]
        fresh = self.path.with_suffix(".new")
        fresh.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        fresh.replace(self.path)

    def load(self):
        for row in json.loads(self.path.read_text(encoding="utf-8")):
            habit = Habit(row["name"], row["goal"])
            habit.days = {date.fromisoformat(day) for day in row["days"]}
            habit.notes = {date.fromisoformat(d): t for d, t in row["notes"].items()}
            self.habits[habit.name] = habit

    def report(self, today):
        """One line for each habit, the longest run first."""
        lines = []
        for habit in sorted(self.habits.values(), key=lambda h: -h.longest_run()):
            mark = "x" if habit.reached(today) else " "
            week = f"{habit.this_week(today)} of {habit.goal}"
            run = f"{habit.current_run(today)} days in a row"
            best = f"best {habit.longest_run()}"
            lines.append(f"[{mark}] {habit.name:<14} {week:<8} {run}, {best}")
        return "\n".join(lines)


if __name__ == "__main__":
    today = date(2027, 1, 3)
    tracker = Tracker("habits.json")
    walk = tracker.habits.get("Walk") or tracker.add("Walk", goal=5)
    read = tracker.habits.get("Read") or tracker.add("Read", goal=3)
    for ago in (0, 1, 2, 3, 5, 6):
        walk.done_on(today - ago * DAY)
    for ago in (1, 2, 9):
        read.done_on(today - ago * DAY, note="Ten pages")
    assert walk.longest_run() == 4
    assert walk.current_run(today) == 4
    assert read.current_run(today) == 2
    print(tracker.report(today))
    tracker.save()`;
