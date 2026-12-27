"""Python errors that come from classes. Every example really runs, and the explanation has to name the right place and the right repair."""
import unittest

from tests import test_pyerrors
from datashift import classerrors, pyerrors

GOOD = '''\
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Round:
    round_id: str
    stake: Decimal
    win: Decimal
    cancelled: bool


class Studio:
    name = ""
    share = Decimal("0")

    def __init__(self, month):
        self.month = month

    def rounds(self):
        raise NotImplementedError("Every studio has to read its own file")

    def fee(self):
        lost = Decimal("0")
        for r in self.rounds():
            if not r.cancelled:
                lost += r.stake - r.win
        return round(lost * self.share, 2)


class Kettle(Studio):
    name = "Blue Kettle"
    share = Decimal("0.12")

    def rounds(self):
        for n in range(3):
            yield Round(round_id=f"{self.month}-{n}", stake=Decimal("5.00"), win=Decimal("1.00"), cancelled=n == 0)


class Owl(Kettle):
    def fee(self):
        return max(super().fee(), Decimal("500"))


studios = [Kettle("2026-11"), Owl("2026-11")]
for studio in studios:
    fee = studio.fee()
    print(f"{studio.name}: {fee:.2f}")
'''
INIT = '    share = Decimal("0.12")\n'
# (what to change, the start of Python's message, what the explanation says, what the repair says)
MISTAKES = [
    ([('win=Decimal("1.00"), cancelled=n == 0', 'win=Decimal("1.00")')], "TypeError: Round.__init__() missing", "`Round(…)` needs one more value: `cancelled`", "`cancelled=…`"),
    ([("studios = [", 'Round("a", 1)\nstudios = [')], "TypeError: Round.__init__() missing", "2 more values: `win` and `cancelled`", "the fields of `Round`"),
    ([("studios = [", 'Round("a", 1, 2, True, 5)\nstudios = [')], "TypeError: Round.__init__() takes", "takes 4 values, but here it gets 5", "the fields of `Round`"),
    ([("cancelled=n == 0", "canceled=n == 0")], "TypeError: Round.__init__() got", "`Round` has no field `canceled`", "`cancelled`"),
    ([("    stake: Decimal\n", "    stake = Decimal\n")], "TypeError: Round.__init__() got", "`stake` has no type", "`stake: Decimal`"),
    ([("@dataclass\n", "")], "TypeError: Round() takes no arguments", "nothing that fills them in", "Write `@dataclass` in the line above `class Round:`"),
    ([("    def fee(self):\n        lost", "    def fee():\n        lost")], "TypeError: Studio.fee() takes 0", "`fee` has no place for it", "`def fee(self):` in line 23"),
    ([("def __init__(self, month):", "def __init__(month):")], "TypeError: Studio.__init__() takes 1", "`__init__` has no place for it", "`def __init__(self, month):`"),
    ([("in self.rounds():", "in rounds():")], "NameError: name 'rounds'", "a method of `Studio`", "`self.rounds(…)`"),
    ([("lost * self.share", "lost * share")], "NameError: name 'share'", "belongs to the object", "`self.share`"),
    ([("{self.month}", "{month}")], "NameError: name 'month'", "belongs to the object", "`self.month`"),
    ([("fee = studio.fee()", "fee = rounds()")], "NameError: name 'rounds'", "a method of `Studio`, so it needs an object", "`x.rounds(…)`"),
    ([(INIT, INIT + "    print(self.name)\n")], "NameError: name 'self'", "right under `class`", "Move it into a method"),
    ([("    fee = studio.fee()", "    fee = self.fee()")], "NameError: name 'self'", "only exists in the methods", "the name of your object"),
    ([("studios = [Kettle(", "studios = [Ketle(")], "NameError: name 'Ketle'", "doesn't know the name `Ketle`", "`Kettle`"),
    ([("class Round:", "class Bet:")], "NameError: name 'Round'", "doesn't know a class with the name `Round`", "Is `class Round:` in this file?"),
    ([("from dataclasses import dataclass\n", "")], "NameError: name 'dataclass'", "a toolbox that isn't open", "`from dataclasses import dataclass`"),
    ([('Kettle("2026-11"), ', "Kettle, ")], "TypeError: Studio.fee() missing", "`studio` is the class `Kettle` itself", "In line 45"),
    ([("    fee = studio.fee()", "    fee = Kettle.fee()")], "TypeError: Studio.fee() missing", "`Kettle` is the class", "`Kettle(…).fee()`"),
    ([('Kettle("2026-11"), ', "Kettle(), ")], "TypeError: Studio.__init__() missing", "`Kettle(…)` needs one more value: `month`", "after `def __init__`"),
    ([("class Kettle(Studio):", "class Kettle:")], "TypeError: Kettle() takes no arguments", "no parent that has one", "`class Kettle(Studio):`"),
    ([("def __init__(self, month):", "def _init_(self, month):")], "TypeError: Kettle() takes no arguments", "the method is called `_init_`", "two underscores on each side"),
    ([("def __init__(self, month):", "def __int__(self, month):")], "TypeError: Kettle() takes no arguments", "the method is called `__int__`", "`__init__`"),
    ([("self.month = month", "month = month")], "AttributeError: 'Kettle' object has no attribute 'month'", "In line 18, `month` is only a name inside of `__init__`", "`self.month = month`"),
    ([("self.month = month", "pass")], "AttributeError: 'Kettle' object has no attribute 'month'", "doesn't keep it", "`self.month = month`"),
    ([(INIT, INIT + "\n    def __init__(self, month):\n        self.path = month\n")], "AttributeError: 'Kettle' object has no attribute 'month'", "the one of its parent doesn't run anymore", "`super().__init__(month)`"),
    ([(INIT, INIT + "\n    def __init__(self, month):\n        super().__init__()\n")], "TypeError: Studio.__init__() missing", "The `__init__` of the parent, `Studio`", "`super().__init__(month)`"),
    ([("    def fee(self):\n        lost", "def fee(self):\n        lost")], "AttributeError: ", "starts at the left edge", "under `class Studio`"),
    ([("r.stake - r.win", "r.stake - r.winn")], "AttributeError: 'Round' object", "`r` is a `Round`, and it has no `.winn`", "`.win`"),
    ([("r.stake - r.win", 'r["stake"] - r["win"]')], "TypeError: 'Round' object is not subscriptable", "not a dictionary", "`r.stake`"),
    ([("            yield Round(", "            return Round(")], "TypeError: 'Round' object is not iterable", "gives back only one `Round`", "`yield` instead of `return` in line 37"),
    ([("            yield Round(", "            Round(")], "TypeError: 'NoneType' object is not iterable", "doesn't give it back", "`yield Round(…)`"),
    ([("        return round(lost * self.share, 2)", "        round(lost * self.share, 2)"), ("Owl(\"2026-11\")", ""), ("studios = [Kettle", "studios = [Owl")],
     "TypeError: '>' not supported", "`super().fee()` is `None`", "`return`"),
    ([("yield Round(", "yield round(")], "TypeError: round()", "Your class is called `Round`", "`Round(…)`"),
    ([("fee = studio.fee()", "fee = studio.fee")], "TypeError: unsupported format string", "hasn't done its work yet", "in line 47: `studio.fee()`"),
    ([("max(super().fee(),", "max(super().fee,")], "TypeError: '>' not supported", "`super().fee` is a method", "`super().fee()`"),
    ([("max(super().fee(),", "max(super(),")], "TypeError: '>' not supported", "`super()` alone is the parent", "`super().fee()`"),
    ([("max(super().fee(),", "max(super.fee(),")], "AttributeError: type object 'super'", "`super` needs its round brackets", "`super().fee()`"),
    ([('Decimal("500"))', '"500")')], "TypeError: '>' not supported", '`"500"` is a text', '`Decimal("500")`'),
    ([('stake=Decimal("5.00")', 'stake="5.00"')], "TypeError: unsupported operand", "The type hint in the class doesn't change that", "`stake=Decimal(…)`"),
    ([('stake=Decimal("5.00")', "stake=5.0")], "TypeError: unsupported operand", "a `float` isn't exact", "`stake=Decimal(str(…))`"),
    ([(INIT, "    share = 0.12\n")], "TypeError: unsupported operand", "a `float` isn't exact", '`share = Decimal("0.12")` in line 33'),
    ([('Decimal("5.00")', 'Decimal("5,00")')], "decimal.InvalidOperation", "has a comma", '`Decimal("5.00")`'),
    ([("    win: Decimal\n", '    win: Decimal = Decimal("0")\n')], "TypeError: non-default argument", "`win` has a default value, and `cancelled` comes after it", "Move `win` to the end"),
    ([("    cancelled: bool\n", "    cancelled: bool\n    notes: list = []\n")], "ValueError: mutable default", "share this one list", "`notes: list = field(default_factory=list)`"),
    ([("@dataclass\n", "@dataclass(frozen=True)\n"), ("            if not r.cancelled:", "            r.stake = 0\n            if not r.cancelled:")], "dataclasses.FrozenInstanceError", "`frozen`", "`replace(x, stake=…)`"),
    ([("    def rounds(self):\n        for", "    def round(self):\n        for")], "NotImplementedError", "`Kettle` has no `rounds` of its own", "It has a `round`"),
    ([("studios = [Kettle(", "studios = [Studio(")], "NotImplementedError", "you make an object of `Studio` itself", "`Kettle(…)`"),
    ([("class Studio:\n", "from abc import ABC, abstractmethod\nclass Studio(ABC):\n"), ("    def rounds(self):\n        raise", "    @abstractmethod\n    def rounds(self):\n        raise"),
      ("    def rounds(self):\n        for", "    def games(self):\n        for")], "TypeError: Can't instantiate", "every child needs its own `rounds`", "`def rounds(self):` in `Kettle`"),
]


def change(text: str, pairs) -> str:
    for old, new in pairs:
        if old not in text:
            raise AssertionError(f"not there: {old}")
        text = text.replace(old, new, 1)
    return text


def explained(code: str, values: bool = True) -> dict | None:
    """Run it, and explain the error. The values come from the moment of the error, like in the checks."""
    got = test_pyerrors.fail(code)
    if got is None:
        raise AssertionError("It runs without an error")
    return pyerrors.explain(code, got[0], "answer.py", got[1] if values else None)


class ClassErrorsTest(test_pyerrors.PyErrorsCase):
    def test_the_good_one_runs(self):
        with self.assertRaisesRegex(AssertionError, "without an error"):
            explained(GOOD)

    def test_every_mistake(self):
        for n, (pairs, message, what, fix) in enumerate(MISTAKES):
            code = change(GOOD, pairs)
            for values in (True, False) if "InvalidOperation" not in message else (True,):
                with self.subTest(n=n, change=pairs[0][1], values=values):
                    got = explained(code, values)
                    self.assertIsNotNone(got)
                    self.assertTrue(got["said"].startswith(message), got["said"])
                    self.assertIn(what, got["what"])
                    self.assertIn(fix, got["fix"])
                    for text in (got["what"], got["fix"]):
                        self.assertEqual(text.count("`") % 2, 0, text)
                        self.assertNotRegex(text, r"-\d+ values| a `[AEIOU]|None`\.$")
                    self.assertTrue(got["lines"])

    def test_every_rule_is_tried(self):
        used = {call for rule, call in classerrors.RULES for _, message, *_ in MISTAKES if rule.search(self.said(message))}
        self.assertEqual({call for _, call in classerrors.RULES} - used, set())

    def said(self, start: str) -> str:
        if not hasattr(ClassErrorsTest, "all"):
            ClassErrorsTest.all = [explained(change(GOOD, m[0]))["said"] for m in MISTAKES]
        return next(s for s in ClassErrorsTest.all if s.startswith(start))

    def test_code_without_classes_keeps_its_answers(self):
        got = explained("def price(x):\n    return x * 2\n\nprint(prise(3))\n")
        self.assertIn("`price`", got["fix"])
        got = explained("def f(a):\n    return a\n\nf(1, 2)\n")
        self.assertIn("takes one value, but here it gets 2", got["what"])
        got = explained("Print(3)\n")
        self.assertIn("Capital letters count", got["fix"])
        got = explained("x = None\nfor a in x:\n    pass\n")
        self.assertIn("`x` is `None`", got["what"])


if __name__ == "__main__":
    unittest.main()
