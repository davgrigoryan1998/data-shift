"""A tiny stand-in for pytest, only for the game's own tests of Level 10: they must also run where pytest isn't installed.

It knows what the level uses: test_*.py files, tmp_path, parametrize, skip, -x and --junitxml, with pytest's exit codes. With the
environment variable DATASHIFT_PYTEST (a folder that has the real pytest in it), the tests use the real one instead.
"""
import importlib.util
import inspect
import sys
import tempfile
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path


class mark:
    @staticmethod
    def parametrize(names, values):
        names = [n.strip() for n in names.split(",")]

        def add(function):
            function.cases = [dict(zip(names, v if len(names) > 1 else (v,))) for v in values]
            return function
        return add

    @staticmethod
    def skip(reason=""):
        def add(function):
            function.skipped = True
            return function
        return add


def main() -> int:
    args, paths, options = sys.argv[1:], [], {}
    while args:
        arg = args.pop(0)
        if arg == "-p":
            args.pop(0)
        elif arg.startswith("-"):
            options[arg.split("=")[0]] = arg.partition("=")[2]
        else:
            paths.append(Path(arg))
    files = [f for p in paths or [Path(".")] for f in ([p] if p.is_file() else sorted(p.rglob("test_*.py"))) if ".venv" not in f.parts]
    suite, code, count = ET.Element("testsuite", name="pytest"), 0, 0
    for file in files:
        name = file.with_suffix("").as_posix().replace("/", ".")
        try:
            spec = importlib.util.spec_from_file_location(file.stem, file)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(file.resolve().parent))
            spec.loader.exec_module(module)
        except Exception as exc:
            case = ET.SubElement(suite, "testcase", classname="", name=name)
            ET.SubElement(case, "error", message="collection failure").text = f"Traceback:\nE   {type(exc).__name__}: {exc}"
            print(f"ERROR {file} - {type(exc).__name__}: {exc}")
            code, count = 2, count + 1
            continue
        for title, function in list(vars(module).items()):               # in the order of the file, like pytest
            if not title.startswith("test") or not inspect.isfunction(function) or function.__module__ != module.__name__:
                continue
            for values in getattr(function, "cases", [{}]):
                shown = title + (f"[{'-'.join(map(str, values.values()))}]" if values else "")
                case, count = ET.SubElement(suite, "testcase", classname=name, name=shown), count + 1
                if getattr(function, "skipped", False):
                    ET.SubElement(case, "skipped", message="skipped")
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    try:
                        function(**values, **({"tmp_path": Path(tmp)} if "tmp_path" in inspect.signature(function).parameters else {}))
                    except Exception as exc:
                        line = traceback.extract_tb(exc.__traceback__)[-1].line
                        message = f"AssertionError: {exc}\n{line}" if str(exc) else line
                        message = message if isinstance(exc, AssertionError) else f"{type(exc).__name__}: {exc}"
                        short = message.split("\n")          # pytest cuts off long messages, too
                        short = short if len(short) < 8 else short[:6] + [f"[+{len(short) - 6} more lines; full report in element text]"]
                        ET.SubElement(case, "failure", message="\n".join(short)).text = "".join(f"E       {part}\n" for part in message.split("\n"))
                        print(f"FAILED {file}::{shown} - {message}")
                        code = 1
                if code and "-x" in options:
                    break
            if code and "-x" in options:
                break
    code = code or (0 if count else 5)
    print(f"{count} tests, exit code {code}" if count else "no tests ran in 0.00s")
    if "--junitxml" in options:
        ET.ElementTree(suite).write(options["--junitxml"], encoding="utf-8", xml_declaration=True)
    return code


if __name__ == "__main__":
    sys.modules["pytest"] = sys.modules["__main__"]
    sys.exit(main())
