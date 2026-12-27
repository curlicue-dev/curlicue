"""Runs test files INSIDE the sandbox. Copied to a read-only folder first; never imported by the harness.

Usage: python runner_script.py <project folder> <marker> <test file> [<test file> ...]
"""
import importlib
import importlib.util
import inspect
import json
import os
import sys
import time
import traceback
import types
import unittest


def tidy(text, root):
    lines = [line for line in text.replace(root + os.sep, "").splitlines()
             if "unittest" not in line or "Error" in line]
    return "\n".join(lines[-14:])[-1500:]


class Collector(unittest.TestResult):
    def __init__(self, file, root):
        super().__init__()
        self.file, self.root, self.rows = file, root, []

    def add(self, test, ok, error=""):
        name = test._testFunc.__name__ if isinstance(test, unittest.FunctionTestCase) else getattr(test, "_testMethodName", str(test))
        self.rows.append({"file": self.file, "name": name, "ok": ok, "error": error})

    def addSuccess(self, test):
        self.add(test, True)

    def addError(self, test, err):
        kind, error, trace = err
        while trace and trace.tb_next and "unittest" in trace.tb_frame.f_code.co_filename:      # only the test's own lines help
            trace = trace.tb_next
        self.add(test, False, tidy("".join(traceback.format_exception(kind, error, trace)), self.root))

    addFailure = addError

    def addSkip(self, test, reason):
        self.add(test, False, "the test skipped itself: " + reason)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.add(test, False, f"{subtest}: " + tidy("".join(traceback.format_exception(*err)), self.root))


def load(name, file):
    folder = os.path.dirname(file)
    if os.path.exists(os.path.join(folder, "__init__.py")):      # tests in a package may use "from .helpers import ..."
        dotted = os.path.relpath(file, sys.path[0])[:-3].replace(os.sep, ".")
        if not dotted.startswith("."):
            sys.modules.pop(dotted, None)
            return importlib.import_module(dotted)
    if folder not in sys.path:                                   # or "import helpers" for a file beside them
        sys.path.append(folder)
    spec = importlib.util.spec_from_file_location(name[:-3], file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name[:-3]] = module
    spec.loader.exec_module(module)
    return module


def collect(module):
    """unittest classes, and simple functions named test_... as pytest has them."""
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    for name, item in vars(module).items():
        if name.startswith("test") and inspect.isfunction(item) and item.__module__ == module.__name__ and not inspect.signature(item).parameters:
            suite.addTest(unittest.FunctionTestCase(item))
    return suite


def own_mistake(name, file, error, root):
    """The error, if the test file would not even open with finished code. A missing module hides that, so stand-ins take its place."""
    from unittest import mock
    stand_ins = []
    try:
        while isinstance(error, ImportError) and error.name and error.name not in stand_ins and len(stand_ins) < 10:
            stand_in = types.ModuleType(error.name)
            stand_in.__getattr__ = lambda wanted: mock.MagicMock() if not wanted.startswith("__") else (_ for _ in ()).throw(AttributeError(wanted))
            sys.modules[error.name] = stand_in
            stand_ins.append(error.name)
            try:
                load(name, file)
                return ""
            except BaseException as after:
                error = after
        if isinstance(error, SyntaxError) and error.filename and not os.path.samefile(error.filename, file):
            return ""                                            # the mistake is in the code
        last = traceback.extract_tb(error.__traceback__)[-1:]
        return tidy("".join(traceback.format_exception(error)), root) if last and os.path.samefile(last[0].filename, file) and not isinstance(error, ImportError) else ""
    except OSError:
        return ""
    finally:
        for stand_in in stand_ins:
            sys.modules.pop(stand_in, None)


def main():
    root, marker, *files = sys.argv[1:]
    sys.argv = [files[0]]
    sys.path[0] = root
    if os.path.isdir(os.path.join(root, "src")):
        sys.path.append(os.path.join(root, "src"))
    rows = []
    for file in files:
        name, shown = os.path.basename(file), os.path.relpath(file, root).replace(os.sep, "/")
        try:
            suite = collect(load(name, file))
        except BaseException as error:
            mistake = own_mistake(name, file, error, root)
            if mistake:
                rows.append({"file": shown, "name": "the test file", "ok": False, "error": mistake})
                continue
            rows.append({"file": shown, "name": "opening the test file", "ok": False,
                         "error": tidy("".join(traceback.format_exception(error)), root)})
            continue
        if not suite.countTestCases():
            rows.append({"file": shown, "name": "the test file", "ok": False, "error": "it contains no tests"})
        collector = Collector(shown, root)
        try:
            suite.run(collector)
        except BaseException as error:                            # SystemExit, KeyboardInterrupt
            collector.add("running the tests", False, f"the code ended the program: {error!r}")
        rows += collector.rows
    sys.stdout.flush()
    sys.stdout.write("\n" + marker + json.dumps(rows) + "\n")
    sys.stdout.flush()
    os._exit(0)                                                   # do not wait for threads the code left running


main()
