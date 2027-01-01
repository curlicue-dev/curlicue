"""The rules a plan must follow, checked without any model."""
import json
import unittest
from unittest import mock
from types import SimpleNamespace

from tests.helpers import config                             # noqa: F401  (sets the paths up)
from harness.engine import Engine, complete_part                   # noqa: E402
from harness.planner import TEXTS, obj, rewritten, Planner, clean_step, faults, is_detailed, problems_with, wants_picture, whole_page


def step(**changes):
    return clean_step({"title": "T", "goal": "Make the rules of the game.", "files": ["rules.js"], "depends": [], "role": "code", "test": "none",
                       "interface": "", "must": ["add(2, 3) is 5"], "big": False, **changes})


class Plans(unittest.TestCase):
    def test_code_is_never_left_untested(self):
        for files, test in ((["rules.js"], "page"), (["index.html", "style.css"], "page"), (["calc.py"], "python")):
            for role in ("code", "write"):
                made = step(files=files, role=role)
                self.assertEqual((made["role"], made["test"]), ("code", test), files)

    def test_texts_and_pictures_have_no_tests(self):
        self.assertEqual((step(files=["story.txt"], role="write", test="page")["test"]), "none")
        self.assertEqual((step(files=["fox.png"], role="image", test="page")["test"]), "none")

    def test_names_are_tidied(self):
        self.assertEqual(step(files=["`./a.js`", "a.js", "tests/x.js", "css\\b.css"])["files"], ["a.js", "css/b.css"])

    def test_stubs_never_replace_details(self):
        group = [{"interface": "game.js defines class Game(width, height) with step(), turn(dx, dy), snake, food, score and over. " * 3}]
        full = {"number": 1, "interface": group[0]["interface"] + " More.", "must": ["With the head at x 5, step() moves it to x 6.", "Eating food makes score 1 and the snake longer."]}
        self.assertTrue(is_detailed(full, group))
        for change in ({"interface": "class Game with some methods"}, {"must": ["start", "turn", "step"]}, {"must": []}, {"number": 2}):
            self.assertFalse(is_detailed({**full, **change}, group), change)

    def test_plans_that_cannot_work_are_refused(self):
        rules = "rules.js defines class Rules(width, height). move(dx, dy): moves the head one square. snake is an array of {x, y}, head first."
        page = "Elements: canvas #board, #score, #start (a button). game is a global that holds the Rules. tick(): makes one move and draws it."
        group = [{"interface": rules, "files": ["rules.js"]}, {"interface": page, "files": ["index.html", "game.js"]}]
        good = {"number": 1, "interface": rules, "must": ["With the head at x 3, move(1, 0) puts the head at x 4.", "In new Rules(20, 20), snake has Math.floor(3.5) cells."]}
        self.assertEqual(faults(good, group), [])
        self.assertIn("spawnFood", faults({**good, "must": good["must"] + ["With a full board, spawnFood() changes nothing."]}, group)[0])
        self.assertIn("thinking", faults({**good, "must": good["must"] + ["The head is at y 4. Wait, y grows downwards, so it is y 6."]}, group)[0])
        self.assertEqual(len(faults({**good, "number": 2}, group)), 3)      # the rules again, no elements and no globals
        self.assertIn("repeats", faults({**good, "interface": rules + "\nMust be true:\n- It works."}, group)[0])
        self.assertEqual(faults({**good, "number": 2, "interface": page, "must": ["After clicking #start, tick() moves the snake.", "move(1, 0) moves game.snake one square."]}, group, rules), [])

    def test_a_plan_with_pretend_files_is_refused(self):
        text = "sorter.py defines class Sorter(folder). %s get_plan(): returns a dictionary of months and the files in them. It moves nothing."
        group = [{"interface": text % "", "files": ["sorter.py"]}]
        item = {"number": 1, "interface": text % "", "must": ["With a file a.txt of 5 March 2024 in folder, get_plan() returns {'2024-03': ['a.txt']}.", "A file of 1500000000 bytes is in the plan too."]}
        self.assertEqual(faults(item, group), [])
        for name in ("mock_files is a dictionary.", "fakeFiles is a list."):
            self.assertIn("pretend data", faults({**item, "interface": text % name}, group)[0])
        self.assertEqual(faults({**item, "interface": text % "mock_files is a dictionary."}, group, "", True), [])      # a project may have such a name already
        self.assertIn("a moment in seconds", faults({**item, "must": ["With {'a.txt': 1711929600}, get_plan() returns {'2024-03': ['a.txt']}.", item["must"][0]]}, group)[0])

    def test_a_game_of_the_play_kit_needs_no_elements(self):
        interface = "The page loads lib/play.js. game is a global Play.Game instance. g.bubbles is an array of {x, y, r}. tap(g, x, y) removes the bubble there."
        group = [{"interface": interface, "files": ["index.html", "game.js"], "goal": "A game"}]
        item = {"number": 1, "interface": interface, "must": ["In a new game, g.bubbles is an empty array.", "With a bubble at 100, 100, tap(g, 100, 100) removes it."]}
        self.assertEqual(faults(item, group), [])
        self.assertIn("names no elements", faults({**item, "interface": interface.replace("lib/play.js", "game.js").replace("Play.Game", "Game")}, group)[0])

    def test_the_best_version_is_used_when_none_is_perfect(self):
        page = "game.js defines game, a global object. bubbles is an array of {x, y, r}. tap(x, y) removes the bubble there. Version %d."
        must = ["In a new game, game.bubbles is an empty array.", "With a bubble at 100, 100, tap(100, 100) removes it."]
        for versions, used in (([page % n for n in range(4)], page % 0),                                        # each names no elements
                               ([page % 0 + " Wait, that is wrong."] * 4, "A page")):                               # thinking is never used
            steps = {"a": {"id": "a", "interface": "A page", "files": ["index.html", "game.js"], "title": "T", "goal": "G", "must": [], "role": "code", "test": "page", "depends": []}}
            replies = iter(versions)
            store = SimpleNamespace(step=lambda i: steps[i], event=lambda *_: None, update_step=lambda i, **new: steps[i].update(new))
            engine = SimpleNamespace(store=store, cast=SimpleNamespace(coder="", planner="", helper=""), ask_json=lambda *_, **__: {"steps": [{"number": 1, "interface": next(replies), "must": must}]})
            Planner(engine)._make_exact({"id": "j"}, [steps["a"]], "")
            self.assertEqual(steps["a"]["interface"], used)

    def test_the_whole_part_of_a_broken_reply_is_used(self):
        schema = obj(problems=TEXTS, steps=rewritten(2))
        full = {"problems": ["one [\"}", "two"], "steps": [{"number": 1, "interface": "a {b}", "must": ["x", "y"]}, {"number": 2, "interface": "c", "must": ["z", "never ends"]}]}
        text = json.dumps(full, indent=1)
        self.assertEqual(complete_part(text, schema), full)
        self.assertEqual(complete_part(text[:text.index("never")], schema), {**full, "steps": full["steps"][:1]})            # half a step is no step
        self.assertEqual(complete_part(text[:text.index('"steps"')], schema), {"problems": full["problems"], "steps": []})
        self.assertEqual(complete_part(text[:text.index("two")], schema), {"problems": full["problems"][:1], "steps": []})
        for broken in ("", "{", '{"problems": ["on', "Sorry, no."):
            self.assertIsNone(complete_part(broken, schema), broken)

    def test_a_page_beside_its_rules_stays_whole(self):
        rules, page = {"id": 1, "files": ["rules.js"]}, {"id": 2, "files": ["index.html", "style.css", "game.js"]}
        self.assertTrue(whole_page(page, [rules, page]))
        self.assertFalse(whole_page(page, [page]))                # everything in one step may be split
        self.assertFalse(whole_page(rules, [rules, page]))

    def test_pictures_are_not_forgotten(self):
        self.assertTrue(wants_picture("a page with a big picture of bread"))
        self.assertTrue(wants_picture("Two PHOTOS, please"))
        self.assertFalse(wants_picture("make me a Snake game"))

    def test_vague_steps_are_refused(self):
        self.assertEqual(problems_with(step()), [])
        self.assertTrue(problems_with(step(goal="Do it")))
        self.assertTrue(problems_with(step(files=[])))
        self.assertTrue(problems_with(step(must=[])))

    def test_choices_that_the_request_names_are_all_there_are(self):
        from harness.planner import beyond_the_choices
        tips = "A tip calculator: I type the bill, choose 10, 15 or 20 percent and how many people share it, and see what each one pays."
        for wishes, decision, found in ((tips, "Allow custom tip percentages.", "10, 15 or 20 percent"), (tips, "Only 10, 15 and 20 percent, no custom percentages.", ""), (tips, "Any number of people is allowed.", ""),
                                        (tips, "Results have two decimals.", ""), ("Shirts in small, medium or large sizes", "Other sizes can be typed in.", "small, medium or large sizes"),
                                        ("I type the bill and the percentage", "Any percentage is allowed.", ""), ("It shows cats, dogs or birds and a button", "Any button works.", "")):
            self.assertEqual(beyond_the_choices(wishes, decision), found, decision)

    def test_a_statement_holds_a_result_and_no_thoughts(self):
        from harness.planner import clean_step, without_thoughts
        odd = "After 10 letters in 30 seconds, getStats().wpm is 20 (since (10/5)/(30/60) = 2/0.5 = 4, wait: that is wrong. Calculation check: 2 / 0.5 = 4 WPM."
        good = ["await wait(100) is enough for one step.", "The page says 'Please wait' while it loads.", "wait(5) returns a promise.", "Mistakes start at 0."]
        self.assertEqual(without_thoughts([odd, *good]), good)
        self.assertEqual(without_thoughts([odd]), [odd], "a step without any statement would be worse")
        step = {"title": "a", "goal": "b", "files": ["a.js"], "role": "code", "test": "page", "interface": "x", "must": [odd, good[0]], "depends": []}
        self.assertEqual(clean_step(step)["must"], good[:1])


class SecondCoder(unittest.TestCase):
    def test_it_comes_sooner_when_two_tries_end_the_same_way(self):
        rut = lambda tries, *notes: Engine._in_a_rut({"attempts": tries, "notes": list(notes)})
        self.assertTrue(rut(3, "Try 1: expected 5, got 4 (a.js line 3)", "Try 2: expected 5, got 4 (a.js line 9)"))
        self.assertFalse(rut(3, "Try 1: expected 5, got 4", "Try 2: start is not defined"))
        self.assertFalse(rut(2, "Try 1: x", "Try 2: x"))
        self.assertFalse(rut(3))

    def test_it_comes_after_the_first_try_that_went_in_circles(self):
        circles = lambda *notes: Engine._turned_in_circles({"attempts": 2, "notes": list(notes)})
        self.assertTrue(circles("Try 1: Many changes in a row did not help: the same tests still fail."))
        self.assertFalse(circles("Try 1: Many changes in a row did not help: x", "Try 2: start is not defined"))
        self.assertFalse(circles())


class WhoDoesWhat(unittest.TestCase):
    def test_a_job_has_its_own_models(self):
        from harness import scheduler
        with mock.patch.object(config, "MODELS", dict.fromkeys("abcd")), mock.patch.object(config, "PLANNER", "a"), mock.patch.object(config, "HELPER", "a"), mock.patch.object(config, "CODER", "b"), mock.patch.object(config, "SECOND_CODER", "a"):
            self.assertEqual(scheduler.cast(), scheduler.Cast("a", "b", "a", "a"))
            who = scheduler.cast({"models": {"planner": "c", "coder": "gone"}})
            self.assertEqual(who, scheduler.Cast("c", "b", "a", "c"))      # the helper follows the planner, and one that is gone is replaced
            step = {"id": "1", "parent": None, "role": "code", "test": "none", "state": "ready", "depends": [], "phase": None, "skipped_over": 0, "title": "x"}
            self.assertEqual([r["model"] for r in scheduler.preview([step], None, scheduler.cast({"models": {"coder": "d"}}))], ["d"])
            with mock.patch.object(config, "HELPER", "d"):
                self.assertEqual(scheduler.cast({"models": {"planner": "a"}}).helper, "d")
                self.assertEqual(scheduler.cast({"models": {"planner": "c", "coder": "c", "second_coder": "c"}}), scheduler.Cast("c", "c", "c", "c"), "no model that the user did not choose")


if __name__ == "__main__":
    unittest.main()
