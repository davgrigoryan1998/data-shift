"""Python errors in plain words: the right place, the right reason, and the values at that moment.

Every message here is a real one: the test runs the wrong code first, and then reads what the game says about it."""
import contextlib
import copy
import gzip
import io
import json
import linecache
import os
import random
import re
import sys
import tempfile
import traceback
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from datashift import live, pyerrors
from datashift.checks import level12, livecode, python_task as task
from datashift.checks.base import Reason, Report
from datashift.paths import ROOT

BETS = 'bets = [{"player": "anna", "stake": 5.0, "status": "won"}, {"player": "ben", "stake": 20, "status": "lost"}]\n'

# Code that Python can't read, the place that the page marks, and a part of both sentences.
UNREADABLE = [
    ("for x in [1, 2]:\n    yield x", "yield x", "`yield` only works in a function", "Is the `def` line missing"),
    # something is missing
    ("if x == 1\n    y = 2", "1", "the `:` is missing", "Write `:`"),
    ("def f(x)\n    return x", ")", "starts with `def`", "Write `:`"),
    ("while True   # forever\n    pass", "True", "the `:` is missing", "Write `:`"),
    ("else if x:\n    pass", "else if", "one word", "`elif`"),
    ("if x:\n    pass\nelse if y:\n    pass", "else if", "one word", "`elif`"),
    ('print("a"', "(", "nothing closes it", "the `)` at the end of the line"),
    ("x = [1, 2\nprint(x)", "[", "nothing closes it", "the `]` at the end of the line"),
    ('x = {"a": 1,\n     "b": 2\nfor k in x:\n    print(k)', "{", "nothing closes it", "the `}` at the end of line 2"),
    ("def f(x:\n    pass", "(", "nothing closes it", "the `)` before the `:`"),
    ("if (x == 1:\n    pass", "(", "nothing closes it", "the `)` before the `:`"),
    ("x = (1, 2]", "]", "is a `(`, but here comes a `]`", "Write `)`"),
    ("x = 1)", ")", "one `)` too many", "Delete it"),
    ('x = "anna', '"anna', "no quote at its end", 'the second `"`'),
    ('print(Hello")', '"', "the quote at the start is missing", 'the first `"`'),
    ('x = "a""', '"', 'one `"` too many', "Delete it"),
    ("x = 'It's'", "'It's", "ends the text too early", "double quotes"),
    ("x = f'a{b}", "f'a{b}", "no quote at its end", "the second `'`"),
    ("x = 'a\"", "'a\"", "starts with `'` and ends with `\"`", "the same"),
    ('x = """abc\nprint(x)', '"""', "three quotes", "where the text ends"),
    ("x = [1 2]", "1 2", "Before `2`, a comma is missing", "like `+`"),
    ('bets = [\n    {"a": 1},\n    {"a": 2}\n    {"a": 3},\n]', "}", "At the end of this line, a comma is missing", "also when every entry has its own line"),
    ('x = {"a" 1}', '"a" 1', "the `:` is missing", 'Write `"a": 1`'),
    ('x = {"a": 1, "b"}', '"b"', "every key has a value", "`:`"),
    ('x = {"a": }', ":", "no value", "after the `:`"),
    ("x = ", "=", "After `=`, something is missing", "Write the value"),
    ("x = 3 +", "+", "After `+`, something is missing", "Write the value"),
    ("if x and:\n    pass", "and", "After `and`, something is missing", "Write the question"),
    ("import random\nrandom.", ".", "After `.`, something is missing", "the name"),
    ("from random import", "import", "a name is missing", "toolbox"),
    ("x = 1 if y", "1 if y", "needs its `else`", "a if … else b"),
    ("try:\n    x = 1\ny = 2", "y", "There's a `try` above", "`except …:`"),
    ("def f:\n    pass", "f", "round brackets", "`def f():`"),
    ('print "hi"', 'print "hi"', "the round brackets are missing", "`print(…)`"),
    ("x = 5 6", "5 6", "Between `5` and `6`", "a sign"),
    ("for b x in y:\n    pass", None, "", ""),
    # one sign for another
    ('x = {"a" = 1}', "=", "a `:` stands between", "Write `:`"),
    ("if x = 5:\n    pass", "=", "A single `=`", "Write `==`"),
    ("x = a && b", "&&", "no sign `&&`", "`and`"),
    ("x = a || b", "||", "no sign `||`", "`or`"),
    ("if !x:\n    pass", "!", "no sign `!`", "`not`"),
    ("x++", "++", "no `++`", "`x += 1`"),
    ("if x === 1:\n    pass", "===", "no sign `===`", "`==`"),
    ("if x =< 1:\n    pass", "=<", "no sign `=<`", "`<=`"),
    ("if x => 1:\n    pass", "=>", "no sign `=>`", "`>=`"),
    ("if x <> 1:\n    pass", "<>", "no sign `<>`", "`!=`"),
    ("x = [1, 2, , 3]", ",", "one comma too many", "Delete it"),
    ("$x = 5", "$", "means nothing", "Delete it"),
    ("x = “a”", "“a”", "doesn't know these quotes", '`"a"`'),
    ("x = 5 – 3", "–", "isn't a minus", "`-`"),
    ("stake = 12.50 €", "€", "can't read the sign `€`", "quotes"),
    ("x\u00a0= 1", "\u00a0", "can't see", "type them again"),
    ("x = \\ 1", "\\", "the line goes on below", "`/`"),
    # words
    ("For b in x:\n    pass", "For", "Capital letters count", "`for`"),
    ("fro b in x:\n    pass", "fro", "no word `fro`", "`for`"),
    ("form random import x", "form", "no word `form`", "`from`"),
    ("whlie x:\n    pass", "whlie", "no word `whlie`", "`while`"),
    ("def f():\n    retrun x", "retrun", "no word `retrun`", "`return`"),
    ("try:\n    x = 1\nexecpt ValueError:\n    x = 2", "execpt", "no word `execpt`", "`except`"),
    ("function f():\n    pass", "function", "no word `function`", "`def`"),
    ("let x = 5", "let", "without a word like `let`", "`x = …`"),
    ("if x then:\n    pass", "then", "no word `then`", "Delete it"),
    ("for b on x:\n    pass", "on", "the word `in` must come", "`for b in …:`"),
    ("for i = 1:\n    pass", "=", "the word `in` must come", "`for i in range(5):`"),
    ("y = [b for b c in x]", None, "", ""),
    ("x = [b for b in y if b > 1 else 2]", "else", "can't have an `else`", "in front"),
    ("class = 5", "class", "a word of Python itself", "`class_`"),
    ("total stake = 5", "total stake", "can't have a space", "`total_stake = …`"),
    ("2nd = 5", "2nd", "can't start with a digit", "letter"),
    ("x = 5euros", "5euros", "as a number", "`12.50`"),
    ("x = 01", "01", "can't start with a 0", "Write `1`"),
    # f-strings
    ('x = f"{a"', "{", "a `{` has no `}`", "Write the `}`"),
    ('x = f"a}"', 'f"a}"', "a `}` has no `{`", "Write the `{`"),
    ('x = f"{}"', 'f"{}"', "there's nothing", "`{stake}`"),
    # who gets a value
    ("5 = x", "5 =", "`5` isn't one", "`x = 5`"),
    ("stake * odds = money", "stake * odds =", "there must be a name", "`money = stake * odds`"),
    ("None = 5", "None", "always means the same", "another name"),
    ("for 5 in x:\n    pass", "5", "After `for`, there must be a name", "`for bet in bets:`"),
    ("f(a=1, 2)", "2", "come last", "to the front"),
    ("def f(a=1, b):\n    pass", "b", "come last", "order"),
    # spaces at the start
    ("if x:\nprint(1)", "print(1)", "directly after the `if` in line 1", "four spaces"),
    ("for a in x:\n    for b in a:\n    print(b)", "print(b)", "directly after the `for` in line 2", "8 spaces at the start of this line. In VS Code, press **Tab** once."),
    ("for a in x:\n    for b in a:\nprint(b)", "print(b)", "directly after the `for` in line 2", "press **Tab** twice."),
    ("for a in x:\n  for b in a:\n  print(b)", "print(b)", "directly after the `for` in line 2", "Put four spaces"),
    ("def f(a, a):\n    pass", "a", "the same name, `a`", "its own name"),
    ("def f():", "def f():", "nothing belongs to the `def`", "in the next line"),
    ("x = 1\n  y = 2", "y = 2", "2 spaces, but the line above it with no space", "the same way"),
    ("if x:\n    a = 1\n  b = 2", "b = 2", "no line above it starts like that", "needs no space"),
    ("if x:\n    a = 1\n   b = 2", "b = 2", "3 spaces", "needs 4 spaces"),
    ("if x:\n    a=1\n\tb=2", "b=2", "with a tab", "four spaces"),
    ("if x:\n    a = 1\nprint(1)\nelse:\n    b = 1", "else", "has no `if`", "further left"),
    ("return 5", "return 5", "only works in a function", "spaces at the start"),
    ("for b in x:\n    print(b)\ncontinue", "continue", "only works in a loop", "spaces at the start"),
    # lines that aren't Python
    ("python practice/bet.py", "python practice/bet.py", "a command for the terminal", "in the terminal"),
    ("pip install duckdb", "pip install duckdb", "a command for the terminal", "in the terminal"),
    (">>> x = 1", ">>>", "copied it from", "Delete it"),
    ("```python\nx = 1", "```", "copied it from", "Delete it"),
    ('x = "C:\\Users\\a"', '"C:\\Users\\a"', "the paths of Windows", "with `/`"),
    # nobody can guess this one: only the place
    ("x := 5", ":=", "it gets lost", ""),
]

# Code that stops while it runs.
STOPPED = [
    # names
    ('money = 5\nprint(f"{mony:.2f}")', "mony", "the name `mony`", "`money`?"),
    ('Print("a")', "Print", "the name `Print`", "Capital letters count"),
    ("status = won", "won", "the name `won`", '`"won"`'),
    ("x = null", "null", "the name `null`", "`None`"),
    ("x = true", "true", "the name `true`", "`True`, with a capital letter"),
    ("x = random.randint(1, 5)", "random", "a toolbox", "`import random`"),
    ("day = datetime.now()", "datetime", "a toolbox", "`from datetime import datetime`"),
    ("print(total)\ntotal = 5", "total", "only gets a value in line 2", "before this one"),
    ("total = total + 5", "total", "already needs one", "`total = 0`"),
    ("if False:\n    a = 1\nprint(a)", "a", "Line 2 gives `a` a value", "a first value"),
    ("def f():\n    money = 5\n    return money\nf()\nprint(money)", "money", "inside of the function `f`", "`money = f(…)`"),
    ("print(add(1))\ndef add(x):\n    return x", "add", "only starts in line 2", "at the top"),
    ("total = 0\ndef f():\n    total += 5\nf()", "total", "nothing to do with the `total` outside", "inside of `f`"),
    ('def f(s):\n    if s == "won":\n        m = 5\n    return m\nf("lost")', "m", "Line 3 gives `m` a value", "`m = 0`"),
    ("def f(x):\n    for i in x:\n        n += 1\nf([1])", "n", "no value yet", "before the loop"),
    # a text and a number
    ('stake = "12.50"\nmoney = stake * 2.4', "stake * 2.4", "`stake` is a text", "`float(stake)`"),
    ('stake = "12"\nx = stake + 5', "stake + 5", "`stake` is a text, and `5` is a whole number", "`int(stake)`"),
    ('stake = "12,5"\nx = stake * 2.5', "stake * 2.5", "`stake` is a text", '`.replace(",", ".")`'),
    ('total = 5\nprint("Total: " + total)', '"Total: " + total', "can't mix them", '`f"Total: {total}"`'),
    ('stake = "5"\nif stake >= 10:\n    pass', "stake >= 10", "can't compare the two", "`int(stake)`"),
    ('x = "a" - "b"', '"a" - "b"', "Nobody can calculate with texts", 'float("a") - float("b")'),
    ('x = sorted([1, "a"])', 'sorted([1, "a"])', "texts and other things", "`float(x)`"),
    ('x = sum(["1", "2"])', 'sum(["1", "2"])', "there are texts", "`float(x)`"),
    ("stake = 12,50\nprint(stake * 2.4)", "stake * 2.4", "In line 1, the comma makes two numbers out of it, 12 and 50", "`12.50`"),
    ('stake = 12,50\nprint(f"{stake:.2f}")', "{stake:.2f}", "in line 1, a comma", "`12.50`"),
    ('s = "5"\nprint(f"{s:.2f}")', "{s:.2f}", "`s` is a text", "`{float(s):.2f}`"),
    ('round("5.5")', 'round("5.5")', "needs a number", '`float("5.5")`'),
    ('x = "a" ++ "b"', '+ "b"', "a sign directly before it", "one sign too many"),
    ("x = [1]\nx + 5", "x + 5", "another list", "`x.append(5)`"),
    ("x = ...\nprint(x + 1)", "x + 1", "still a `...`", "Replace it"),
    ('", ".join([1, 2])', '", ".join([1, 2])', "only join texts", "str(x) for x in"),
    ("from datetime import datetime\ndatetime(2026, 1, 1) + 5", "datetime(2026, 1, 1) + 5", "days, hours or seconds", "`timedelta(days=5)`"),
    ('from decimal import Decimal\nx = Decimal("5")\nx * 0.5', "x * 0.5", "isn't exact", "Decimal(str(0.5))"),
    # None
    ("def f(x):\n    x * 2\nm = f(3)\nprint(m + 1)", "m + 1", "`m` is `None`", "your function `f`. It has no `return`"),
    ("def f(x):\n    if x > 5:\n        return 1\nm = f(3)\nprint(m + 1)", "m + 1", "`m` is `None`", "Not every way"),
    ("x = [3, 1].sort()\nprint(x[0])", "x[0]", "`x` is `None`", "`x = sorted([3, 1])`"),
    ("x = [3, 1]\nx = x.append(5)\nfor i in x:\n    print(i)", "x", "`x` is `None`", "Write `x.append(5)` alone".lower()[6:]),
    ('d = {}\nx = d.get("a")\nprint(x * 2)', "x * 2", "`x` is `None`", '`d.get("a", …)`'),
    ("x = print()\nprint(x + 1)", "x + 1", "`x` is `None`", "only shows something"),
    ('d = {"a": None}\nprint(d["a"] + 1)', 'd["a"] + 1', '`d["a"]` is `None`', '`if d["a"] is not None:`'),
    ('s = None\nprint(f"{s:.2f}")', "{s:.2f}", "`s` is `None`", "is not None"),
    ("x = None\nx.upper()", "x.upper", "it has no `.upper`", "is not None"),
    ("x = None + 1", "None + 1", "`None` means \"nothing\"", "Write the value"),
    ("x = max([1, None])", "max([1, None])", "there's a `None` between", "Leave it out"),
    # brackets, places and keys
    ("for i in 5:\n    print(i)", "5", "many entries", "`range(5)`"),
    ("x = 5\ny = [i for i in x]", "x", "many entries", "`range(x)`"),
    ("x = [1, 2, 3]\nfor i in range(x):\n    pass", "range(x)", "needs a whole number", "`for entry in x:`"),
    ('x = "5"\nfor i in range(x):\n    pass', "range(x)", "`x` is a text", "`int(x)`"),
    ("x = [1, 2, 3]\nrange(len(x) / 2)", "range(len(x) / 2)", "needs a whole number", "`//` divides"),
    ("x = [1, 2]\nx[:len(x) / 2]", "x[:len(x) / 2]", "`len(x) / 2` is a number with decimals", "`//` divides"),
    ("x = [1, 2]\nx[1.0]", "x[1.0]", "has decimals", "`int(…)`"),
    ("sum = 0\nfor x in [1]:\n    sum += x\nprint(sum([1, 2]))", "sum([1, 2])", "In line 3, you gave the name `sum`", "another name"),
    ("import random\nx = random(1, 5)", "random(1, 5)", "the whole toolbox", "`random.randint(…)`"),
    ("x = 5(2 + 3)", "5(2 + 3)", "not a function", "write the `*`"),
    ('x = {"a": 1}\nx("a")', 'x("a")', "not a function", '`x["a"]`'),
    ("def f():\n    return [1]\nprint(f[0])", "f[0]", "a function needs round brackets", "`f(0)`"),
    ("def f():\n    return [1]\nfor x in f:\n    pass", "f", "hasn't done its work", "`f()`"),
    (BETS + 'print(bets["player"])', 'bets["player"]', "only knows places", '`bets[0]["player"]`'),
    (BETS + 'for bet in bets:\n    print(bets["player"])', 'bets["player"]', "the whole list", '`bet["player"]`'),
    (BETS + "for bet in bets:\n    print(bets[bet])", "bets[bet]", "`bet` is a dictionary", "already the entry itself"),
    (BETS + 'for bet in bets[0]:\n    print(bet["player"])', 'bet["player"]', "one entry of `bets[0]`", "in bets[0].items():`"),
    ('text = "{}"\ntext["player"]', 'text["player"]', "`text` is a text", "`json.loads(…)`"),
    ("x = [[1, 2]]\nprint(x[0, 1])", "x[0, 1]", "a comma in the square brackets", "`x[0][1]`"),
    ("x = {1, 2}\nprint(x[0])", "x[0]", "no fixed places", "`list(x)[0]`"),
    ('x = {"a": 1}\nx["a",]', 'x["a",]', "a comma after the key", '`x["a"]`'),
    ('x = {"a": 1}\nx[1:]', "x[1:]", "no places", "`list(x.values())`"),
    ('t = (1, 2)\nt[0] = 5', "t[0]", "nobody can change a part of it", "square brackets"),
    ('s = "abc"\ns[0] = "x"', "s[0]", "nobody can change a part of it", "`.replace(old, new)`"),
    ("d = {}\nk = [1, 2]\nd[k] = 5", "d[k]", "`k` is a list", "`tuple(k)`"),
    (BETS + "t = {}\nfor bet in bets:\n    t[bet] = 1", "t[bet]", "`bet` is a dictionary", '`bet["player"]`'),
    (BETS + 'stakes = {}\nfor bet in bets:\n    stakes[bet["player"]] += bet["stake"]', 'stakes[bet["player"]]', "The first time", 'stakes.get(bet["player"], 0) + bet["stake"]`'),
    ('g = {}\ng["a"].append(1)', 'g["a"]', "there's no list yet", '`g.setdefault("a", []).append(…)`'),
    (BETS + 'print(bets[0]["Player"])', 'bets[0]["Player"]', "has no key", '`"player"`? Capital letters count'),
    (BETS + 'print(bets[0]["stakes"])', 'bets[0]["stakes"]', "has no key", '`"stake"`?'),
    (BETS + 'print(bets[0]["odds"])', 'bets[0]["odds"]', 'It has `"player"`, `"stake"` and `"status"`', '`if "odds" in bets[0]:`'),
    ('import os\nos.environ["NOPE"]', 'os.environ["NOPE"]', "no setting `NOPE`", "`.env`"),
    (BETS + "print(bets[2])", "bets[2]", "`bets` has 2 entries", "`bets[-1]`"),
    ("x = []\nprint(x[0])", "x[0]", "`x` is empty", "`if x:`"),
    ("x = [1, 2, 3]\nfor i in range(len(x)):\n    x[i + 1]", "x[i + 1]", "the last one is `x[2]`", "`range(len(x) - 1)`"),
    ("x = []\nx[0] = 5", "x[0]", "doesn't grow by itself", "`x.append(…)`"),
    ("x = []\nx.pop()", "x.pop()", "nothing to take out", "`if x:`"),
    # what a value can do
    ("x = [1]\nx.add(5)", "x.add", "no `.add()`", "`.append(5)`"),
    (BETS + "print(bets[0].player)", "bets[0].player", "square brackets, not with a point", '`bets[0]["player"]`'),
    (BETS + "bets.items()", "bets.items", "only a dictionary has `.items()`", "`for x in bets:`"),
    ("x = [1]\nprint(x.length)", "x.length", "no `.length`", "`len(x)`"),
    ("x = {}\nx.append(5)", "x.append", "only a list has `.append()`", "`x[key] = 5`"),
    ("x = 5\nx.upper()", "x.upper", "only works with a text", "`str(x)`"),
    ('s = "2026-12-24"\ns.year', "s.year", "only looks like a date", "`datetime.fromisoformat(s)`"),
    ('s = "a"\ns.uper()', "s.uper", "no `.uper`", "`.upper`?"),
    ("x = {}\nx.ekys()", "x.ekys", "no `.ekys`", "`.keys`?"),
    ("import datetime\ndatetime.now()", "datetime.now", "two things with the name `datetime`", "`from datetime import datetime`"),
    ("import random\nrandom.randInt(1, 5)", "random.randInt", "no `randInt`", "`randint`?"),
    ("from collections import counter", "from collections import counter", "no `counter`", "`Counter`? Capital letters count"),
    ("import requsts", "import requsts", "`requsts`", "`requests`?"),
    ("import surely_not_there", "import surely_not_there", "isn't installed", "Look for a typing mistake first"),          # and not only: install it
    ("import bs4", "import bs4", "isn't installed", "`python -m pip install beautifulsoup4`"),            # pip has another name for it
    # the brackets of a function
    ("def f(a, b):\n    return a\nf(1)", "f(1)", "one more value: `b`", "after `def f`"),
    ("def f(a, b, c):\n    return a\nf(1)", "f(1)", "2 more values: `b` and `c`", "after `def f`"),
    ("def f(a):\n    return a\nf(1, 2)", "f(1, 2)", "takes one value, but here it gets 2", "after `def`"),
    ("class A:\n    def g(self, a):\n        pass\nA().g(1, 2)", "A().g(1, 2)", "`g()` takes one value, but here it gets 2", "after `def`"),
    ("def f(a):\n    return a\nf(b=1)", "f(b=1)", "nothing with the name `b`", "Look up"),
    ("import random\nrandom.uniform(5)", "random.uniform(5)", "`uniform()` needs one more value: `b`", "round brackets."),
    ("x = []\nx.append(1, 2)", "x.append(1, 2)", "takes one value, but here it gets 2", "`.append((a, b))`"),
    ("isinstance(5)", "isinstance(5)", "needs 2 values, but here it only gets 1", "what's missing"),
    ("sorted([1], key=lambda: 1)", "sorted([1], key=lambda: 1)", "This `lambda` takes no value, but here it gets 1", "`lambda bet: …`"),
    ("len(5)", "len(5)", "has no length", "len(str(5))"),
    ("def f(x):\n    return f(x)\nf(1)", "f(x)", "calls itself again and again", "without calling itself"),
    ("def f(x):\n    if x:\n        return f(x - 1)\n    return 0\nf(5000)", "f(x - 1)", "After about 1,000 times", "a loop is better"),
    # several names at once
    ("a, b = 5", "a, b", "only a whole number", "one name"),
    ("a, b, c = 1, 2", "a, b, c", "there are 3 names, but there are only 2 values", "`print`"),
    ('d = {"a": 1}\nfor k, v in d:\n    pass', "k, v", "only gives its keys", "`for k, v in d.items():`"),
    ("x = [1, 2]\nfor i, v in x:\n    pass", "i, v", "One entry of `x` is a whole number", "enumerate(x)"),
    # values that aren't what they look like
    ('int("12.50")', 'int("12.50")', "has decimals", "`float()`"),
    ('x = "12,50"\ny = float(x)', "float(x)", "has a comma", '`float(x.replace(",", "."))`'),
    ('float("")', 'float("")', "is empty", "if x else 0"),
    ('float("€5")', 'float("€5")', "isn't a number", '.replace("€", "")'),
    ('int("abc")', 'int("abc")', "isn't a whole number", "the right column"),
    ('from datetime import datetime\ndatetime.fromisoformat("24.12.2026")', 'datetime.fromisoformat("24.12.2026")', "as a date", "`2026-12-31`"),
    ('from datetime import datetime\ndatetime.strptime("24.12.2026", "%Y-%m-%d")', 'datetime.strptime("24.12.2026", "%Y-%m-%d")', "don't look the same", "`%Y`"),
    ('import json\njson.loads("")', 'json.loads("")', "isn't JSON", "`print`"),
    ("import json\njson.loads(\"{'a': 1}\")", "json.loads(\"{'a': 1}\")", "isn't correct JSON", "double quotes"),
    ("import json\nfrom datetime import date\njson.dumps(date(2026, 1, 1))", "json.dumps(date(2026, 1, 1))", "no dates", "`.isoformat()`"),
    ("max([])", "max([])", "no `max()`", "`max(…, default=0)`"),
    ('import random\nrandom.choices(["a", "b"], weights=[1])', 'random.choices(["a", "b"], weights=[1])', "aren't equally long", "one weight"),
    ("[1, 2].remove(5)", "[1, 2].remove(5)", "isn't in the list", "`if x in …:`"),
    ("a = 5\nb = 0\nprint(a / b)", "a / b", "`b` is 0 here", "`a / b if b else 0`"),
    ('open("bets.csv")', 'open("bets.csv")', "no file `bets.csv`", "the project folder"),
    ("next(x for x in [1] if x > 5)", "next(x for x in [1] if x > 5)", "nothing (left)", "`next(…, None)`"),
    ('raise ValueError("no")', 'raise ValueError("no")', "`raise`", "the data wrong"),
    # more signs than letters, and a line over several rows
    ('print("ä€ 🎲", 5 + "a")', '5 + "a"', "`5` is a whole number", '`f"5a"`'),
    ('x = 5\ny = (x +\n     "a")', "x +", "`x` is a whole number", '`f"{x}a"`'),
]


def marked(why: dict) -> str:
    """The part of the last line that the page marks. It counts like JavaScript."""
    line = why["lines"][-1]
    return line["text"].encode("utf-16-le")[2 * line["from"]:2 * line["to"]].decode("utf-16-le")


class Endless(BaseException):
    pass


def fail(code: str, calls=(), steps: int = 0) -> tuple[str, dict | None] | None:
    """Run code that belongs to this file, like the game does it in another process. Returns the traceback and what the game remembers."""
    path = Path(fail.folder, "answer.py")
    path.write_text(code, encoding="utf-8", newline="")
    linecache.clearcache()
    left = [steps]

    def step(frame, event, arg):
        left[0] -= 1
        if left[0] < 0:
            raise Endless
        return step

    space = {"__name__": "answer"}
    before = sys.gettrace()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if steps:
                sys.settrace(step)
            try:
                exec(compile(code, str(path), "exec"), space)
                for name, args in calls:
                    space[name](*args)
            finally:
                sys.settrace(before)
    except Endless:
        return None
    except Exception as exc:  # noqa: BLE001 - that's what we want
        return traceback.format_exc(), None if isinstance(exc, SyntaxError) else pyerrors.remember(exc, "answer.py")
    return None


class PyErrorsCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="datashift-test-")
        cls.addClassCleanup(folder.cleanup)
        fail.folder = folder.name

    def why(self, code: str, practice: bool = False) -> dict:
        text, seen = fail(code)
        out = pyerrors._explain(code, text, "answer.py", seen, practice)
        self.assertIsNotNone(out, code)
        json.dumps(out)
        return out


class WhatItSaysTest(PyErrorsCase):
    def test_code_that_python_cannot_read(self):
        for code, mark, what, fix in UNREADABLE:
            with self.subTest(code):
                if mark is None:        # two mistakes at once: any answer is fine, as long as there's one
                    self.why(code)
                    continue
                out = self.why(code)
                self.assertIn(what, out["what"])
                self.assertIn(fix, out["fix"])
                self.assertEqual(marked(out), mark)
                self.assertEqual(out["values"], [])
                self.assertRegex(out["said"], "^(Syntax|Indentation|Tab)Error: ")

    def test_code_that_stops(self):
        for code, mark, what, fix in STOPPED:
            with self.subTest(code):
                out = self.why(code)
                self.assertIn(what, out["what"])
                self.assertIn(fix, out["fix"])
                self.assertEqual(marked(out), mark)

    def test_without_the_values(self):
        """Levels 9 to 12 only have the text of the error. The place is the same, and nothing breaks."""
        for code, mark, _, _ in STOPPED:
            with self.subTest(code):
                text, seen = fail(code)
                out = pyerrors._explain(code, text, "answer.py", None, False)
                self.assertTrue(out["what"])
                self.assertEqual(out["values"], [])
                line, spot = pyerrors._spot(code, text, "answer.py")
                self.assertEqual(line, seen["line"])
                if spot and "\n" not in "".join(code.split("\n")[line - 1:line]) and seen["spot"][0] == seen["spot"][2]:
                    self.assertEqual(spot, seen["spot"])
                    self.assertEqual(marked(out), mark)

    def test_the_sentences(self):
        for code, *_ in UNREADABLE + STOPPED:
            out = self.why(code)
            for text in (out["what"], out["fix"]):
                with self.subTest(text):
                    self.assertEqual(text.count("`") % 2, 0)
                    self.assertNotRegex(re.sub("`[^`]*`", "x", text), r"\bNone\b|\bnull\b|  |object|instance|argument|\biter")
                    self.assertTrue(not text or text[-1] in ".?", text)

    def test_the_original_message_stays(self):
        out = self.why("x = 5\nx.upper()")
        self.assertEqual((out["who"], out["said"]), ("Python", "AttributeError: 'int' object has no attribute 'upper'"))

    def test_only_the_place(self):
        """Nobody can explain every library. But the place in the player's own code is always worth something."""
        out = self.why("import re\nx = 1\nre.compile('(')")
        self.assertEqual((out["what"], out["fix"], marked(out)), ("", "", "re.compile('(')"))

    def test_a_generator(self):
        """`len(list(events))` is the usual advice, but for a file that's bigger than the memory (task 2.P), it's the worst one."""
        code = "def read():\n    yield 1\nevents = read()\n"
        out = self.why(code + "print(len(events))")
        self.assertIn("is a generator", out["what"])
        self.assertTrue(out["fix"].startswith("Count in the loop"))
        self.assertIn("keeps all of them in the memory", out["fix"])
        self.assertIn("`next(events)`", self.why(code + "print(events[0])")["fix"])
        self.assertNotIn("next(", self.why(code + "print(events[5])")["fix"])
        self.assertNotIn("list(", self.why(code + "print(events[5])")["fix"])

    def test_packed_files(self):
        with tempfile.TemporaryDirectory(prefix="datashift-test-") as folder:
            log, plain, half = (Path(folder, name).as_posix() for name in ("log.jsonl.gz", "plain.gz", "half.gz"))
            with gzip.open(log, "wt", encoding="utf-8") as file:
                file.write('{"a": 1}\n' * 50)
            Path(plain).write_text('{"a": 1}\n', encoding="utf-8")
            Path(half).write_bytes(Path(log).read_bytes()[:-12])
            for code, what, fix in (
                (f"with open('{log}', encoding='utf-8') as f:\n    f.read()", "packed with gzip", "`import gzip`"),
                (f"import json\nwith open('{log}', encoding='latin-1') as f:\n    json.loads(f.readline())", "packed with gzip", "gzip.open("),
                (f"import gzip\nwith gzip.open('{plain}', 'rt') as f:\n    f.read()", "isn't packed with gzip", "`open(…)`"),
                (f"import gzip\nwith gzip.open('{half}', 'rt') as f:\n    f.read()", "stops in the middle", "again"),
                (f"import gzip\nwith gzip.open('{log}') as f:\n    f.readline().split(',')", "**bytes**", '`"rt"`'),
            ):
                with self.subTest(what):
                    out = self.why(code)
                    self.assertIn(what, out["what"])
                    self.assertIn(fix, out["fix"])
            letters = Path(folder, "letters.txt")
            letters.write_bytes("Zoë".encode("latin-1"))
            self.assertIn("has letters", self.why(f"open('{letters.as_posix()}', encoding='utf-8').read()")["what"])

    def test_the_memory(self):
        out = self.why("x = [0] * (2 ** 62)")
        self.assertIn("more memory than there is", out["what"])
        self.assertIn("piece by piece", out["fix"])

    def test_an_error_deep_in_a_toolbox(self):
        """The words of an error can look like one of the player's, but it comes from the inside of a library."""
        code = "import statistics\nstatistics.mean(['a'])"
        out = self.why(code)
        self.assertNotIn("float(", out["fix"])
        for line in ('uniform("a", 5)', 'choice({"a": 1})', 'sample([1, 2], "a")', 'shuffle((1, 2))'):       # only the place, and no words about a list that isn't there
            with self.subTest(line):
                far = self.why(f"import random\nrandom.{line}")
                self.assertEqual((far["what"], far["fix"], marked(far)), ("", "", f"random.{line}"))
        self.assertEqual(marked(out), "statistics.mean(['a'])")

    def test_the_practice_has_no_files(self):
        self.assertIn("an empty folder", self.why('open("x.csv")', practice=True)["what"])
        self.assertIn("the project folder", self.why('open("x.csv")')["fix"])


class ValuesTest(PyErrorsCase):
    def values(self, code: str) -> dict:
        return {v["name"]: (v["is"], v["kind"]) for v in self.why(code)["values"]}

    def test_what_the_names_stood_for(self):
        self.assertEqual(self.values('stake = "12.50"\nodds = 2.4\nother = 1\nmoney = stake * odds'), {"stake": ('"12.50"', "a text"), "odds": ("2.4", "a number")})
        self.assertEqual(self.values('a = 1\nx = None\nx + 5'), {"x": ("None", "nothing")})
        self.assertEqual(self.values('x = ""\ny = True\nx + y'), {"x": ('""', "an empty text"), "y": ("True", "true or false")})
        self.assertEqual(self.values(BETS + 'for bet in bets:\n    bet["odds"]'), {"bet": ('{"player": "anna", "stake": 5.0, "status": "won"}', "a dictionary with 3 keys")})

    def test_it_says_which_round_of_the_loop(self):
        code = 'rows = ["5", "x"]\nfor row in rows:\n    int(row)'
        self.assertEqual(self.values(code), {"row": ('"x"', "a text")})
        self.assertEqual(self.values('def f(n):\n    return 5 / n\n[f(n) for n in (2, 1, 0)]'), {"n": ("0", "a whole number")})

    def test_a_name_in_a_function_is_not_the_one_outside(self):
        self.assertEqual(self.values("total = 0\ndef f():\n    total += 5\nf()"), {})

    def test_the_part_that_failed_comes_first(self):
        self.assertEqual(list(self.values('a = 1\nb = "2"\nc = 3\nprint(c, a + b)')), ["a", "b"])
        self.assertEqual(list(self.values('a = 1\nb = "2"\nc = 3\nprint(c, a, a + b)')), ["a", "b"])
        # and in a sum(…), it isn't the whole line
        self.assertEqual(list(self.values(BETS + 'x = sum(bet["stake"] for bet in bets if bet["odds"] > 1)')), ["bet"])

    def test_a_name_that_is_gone(self):
        """Python forgets the names of [… for … in …] after an error. One from outside with the same name isn't the right one."""
        line = 'x = [bet["stake"] for bet in bets if bet["odds"] > 1]'
        self.assertEqual(list(self.values(BETS + "bet = 5\n" + line)), ["bets"])
        self.assertEqual(list(self.values(BETS + f"def f(bet):\n    {line}\nf(5)")), ["bets"])
        self.assertIn("`bet` has no key `\"odds\"`", self.why(BETS + "bet = 5\n" + line)["what"])

    def test_long_values(self):
        out = self.values('x = "a" * 500\nx + 1')["x"][0]
        self.assertTrue(len(out) < 70 and out.endswith('…"'), out)
        self.assertEqual(self.values(BETS + "b = bets * 50\nb + 1")["b"], ('[{"player": "anna", "stake": 5.0, "status": "won"}, {"player": "ben", "stake": 20, "status": "lost"}, …]', "a list with 100 entries"))
        self.assertEqual(self.values('x = [[[["deep"]]], 1]\nx + 1')["x"][0], "[[…], 1]")
        for code in ("x = list(range(10_000))\nx + 1", "x = {i: [i] * 50 for i in range(500)}\nx + 1", "x = 10 ** 9000\nx + ''", "x = 10 ** 3000\nx + ''", "x = [[[['deep']]]]\nx + 1"):
            with self.subTest(code):
                self.assertLess(len(self.values(code)["x"][0]), 130)

    def test_strange_values(self):
        self.assertEqual(self.values("class A:\n    pass\nx = A()\nx + 1"), {})             # <A object at 0x7f…> helps nobody
        self.assertEqual(self.values("class A:\n    def __repr__(self):\n        return 1 / 0\nx = A()\nx + 1"), {"x": ("…", "A")})
        self.assertEqual(self.values("x = (5,)\nx + 1"), {"x": ("(5,)", "a tuple with one entry")})
        self.assertEqual(self.values("x = 'it\"s'\nx + 1"), {"x": ("'it\"s'", "a text")})
        self.assertEqual(self.values("import math\nmath + 1"), {})

    def test_nothing_runs_a_second_time(self):
        """Looking at a value must not call the player's functions again."""
        code = "count = []\ndef f():\n    count.append(1)\n    return 'a'\nclass Box:\n    def __getitem__(self, k):\n        count.append(1)\n        return 'a'\nbox = Box()\nf() + box[0] + 5"
        text, seen = fail(code + "\n")
        self.assertEqual([v[0] for v in seen["values"]], ["box"])


class SafeTest(PyErrorsCase):
    def test_reading_never_runs_the_code(self):
        ran = Path(fail.folder, "ran.txt")
        code = f"open({str(ran)!r}, 'w')\nx = "
        self.assertIn("something is missing", self.explain(code, "SyntaxError: invalid syntax")["what"])
        self.assertIn("isn't a number", self.explain(f"open({str(ran)!r}, 'w')\nfloat('a')", "Traceback (most recent call last):\n  File \"answer.py\", line 2, in <module>\n    float('a')\nValueError: could not convert string to float: 'a'")["what"])
        self.assertFalse(ran.exists())

    @staticmethod
    def explain(code, error):
        return pyerrors.explain(code, error, "answer.py")

    def test_a_mistake_in_here_hides_nothing(self):
        with mock.patch.object(pyerrors, "_explain", side_effect=ZeroDivisionError):
            self.assertIsNone(self.explain("x = ", "SyntaxError: invalid syntax"))

    def test_no_explanation(self):
        self.assertIsNone(self.explain("x = 1", "SyntaxError: invalid syntax"))         # the mistake is in another file
        self.assertIsNone(self.explain("x = 1", "KeyError: 'a'"))                        # no traceback
        self.assertIsNone(self.explain("x = 1", 'Traceback (most recent call last):\n  File "answer.py", line 7, in <module>\nKeyError: \'a\''))
        # the file isn't the one that was running
        self.assertIsNone(self.explain("x = 1\ny = 2", 'Traceback (most recent call last):\n  File "answer.py", line 2, in <module>\n    d["a"]\n    ~^^^^^\nKeyError: \'a\''))

    def test_a_place_without_a_width(self):
        """Python sometimes stops between two steps. Then the whole line is marked."""
        code = "def f(x):\n    return x"
        text = 'Traceback (most recent call last):\n  File "answer.py", line 1, in f\n    def f(x):\nRecursionError: maximum recursion depth exceeded'
        self.assertEqual(marked(pyerrors._explain(code, text, "answer.py", {"line": 1, "spot": [1, 0, 1, 0], "values": []}, False)), "def f(x):")

    def test_windows_line_ends_and_the_sign_at_the_start(self):
        out = self.explain("\ufeffx = 1\r\ny = \r\n", "SyntaxError: invalid syntax")
        self.assertEqual((out["lines"][-1]["n"], marked(out)), (2, "="))

    def test_thousands_of_broken_answers(self):
        """The game's own solutions with one random mistake: no crash, never a place outside of the line, and an explanation for most of them."""
        rng, words, said, all_ = random.Random(7), re.compile(r'\w+|"[^"]*"|[^\w\s]|\n +|\n| +'), 0, 0
        problems = [p for p in livecode.PROBLEM.values() if p["kind"] != "sql"]
        for n in range(500):
            p = rng.choice(problems)
            t = words.findall(p["solution"])
            i = rng.randrange(len(t))
            match n % 6:
                case 0: del t[i]
                case 1: t.insert(i, rng.choice([")", "(", "]", ":", ",", "=", '"', "'", "}"]))
                case 2: t[i] = rng.choice(["None", "0", '"x"', "[]", "{}", "5.5", "...", "sum", "total"])
                case 3: t[i] = t[i][1:] + t[i][:1]
                case 4: t[i] = rng.choice([w for w in t if w.isidentifier()])
                case 5: t[i:i + 2] = reversed(t[i:i + 2])
            code = "".join(t)
            got = fail(code, [(p["call"], copy.deepcopy(args)) for args in p["examples"]], steps=50_000)
            if not got or "answer.py" not in got[0]:
                continue
            all_ += 1
            with self.subTest(code):
                for seen in {id(s): s for s in (got[1], None)}.values():
                    out = pyerrors._explain(code, got[0], "answer.py", seen, True)
                    if out:
                        line = out["lines"][-1]
                        self.assertTrue(0 <= line["from"] < line["to"] <= max(1, len(line["text"].encode("utf-16-le")) // 2), line)
                said += bool(out and out["what"] and "gets lost" not in out["what"])
        self.assertGreater(all_, 300)
        self.assertGreater(said / all_, 0.75)


class ReasonTest(unittest.TestCase):
    def test_words_around_it(self):
        why = {"who": "Python", "what": "x"}
        text = "First. " + Reason.of("It stopped.", why) + " Then."
        self.assertEqual((text, text.why, text.before, text.after), ("First. It stopped. Then.", why, "First. ", " Then."))
        rep = Report()
        rep.check("a", False, text)
        rep.check("b", True, text)
        rep.check("c", False, Reason.of("It stopped.", None))
        rep.check("d", False, Reason.of("It stopped", why) + "." + " Why?")
        a, b, c, d = rep.to_dict()["checks"]
        self.assertEqual(a, {"label": "a", "ok": False, "detail": "First. It stopped. Then.", "why": {**why, "before": "First.", "after": "Then."}})
        self.assertIs(type(a["detail"]), str)
        self.assertNotIn("why", b)
        self.assertEqual(c, {"label": "c", "ok": False, "detail": "It stopped."})
        self.assertEqual((d["detail"], d["why"]["after"]), ("It stopped. Why?", "Why?"))


class OnThePagesTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("practice", "pipelines")

    @staticmethod
    def put(name: str, code: str) -> None:
        (ROOT / name).write_text(code, encoding="utf-8")

    def last(self, rep) -> dict:
        item = rep.to_dict()["checks"][-1]
        self.assertFalse(item["ok"])
        json.dumps(item)
        return item

    BET = 'player = "anna"\nstake = {stake}\nodds = 2.4\nstatus = "won"\nif status == "won":\n    money = stake * odds\nelif status == "cancelled":\n    money = {cancelled}\nelse:\n    money = 0\nprint(f"{{player}} gets {{money:.2f}} euros")\n'

    def test_the_first_script(self):
        self.put(task.BET, self.BET.format(stake="12,50", cancelled="stake"))
        item = self.last(task.first_script({}))
        self.assertIn("Python stopped in line 6", item["detail"])
        self.assertIn("In line 2, the comma", item["why"]["what"])
        self.assertEqual([v["name"] for v in item["why"]["values"]], ["stake", "odds"])
        # it only stops with another bet, and the values are those of that bet
        self.put(task.BET, self.BET.format(stake="12.50", cancelled='stake + " back"'))
        item = task.first_script({}).to_dict()["checks"][2]
        self.assertEqual((item["why"]["values"][0]["is"], marked(item["why"])), ("6.5", 'stake + " back"'))
        self.assertIn('`status = "cancelled"`: it should say `eva gets 6.50 euros`', item["why"]["before"])
        # the page shows the lines as they were with this bet, and not those of the file
        self.put(task.BET, 'player = "anna"\nstake = 12.50\nodds = 2.4\nstatus = "won"\nmoney = {"won": stake * odds, "lost": 0}[status]\nprint(f"{player} gets {money:.2f} euros")\n')
        item = task.first_script({}).to_dict()["checks"][2]
        self.assertEqual(item["why"]["lines"][0], {"n": 4, "text": 'status = "cancelled"'})
        self.assertIn('no key `"cancelled"`', item["why"]["what"])
        self.put(task.BET, 'stake = 5\nif stake > 3\n    print("a")\n')
        self.assertIn("`:` is missing", self.last(task.first_script({}))["why"]["what"])

    def test_the_loop_stops_with_tomorrows_bets(self):
        self.put(task.BETS, f"bets = {task.TODAY!r}\nstakes = {{'anna': 0, 'ben': 0, 'carla': 0, 'dario': 0}}\nfor bet in bets:\n    stakes[bet['player']] += bet['stake']\n"
                 "for player, stake in stakes.items():\n    print(f'{player}: {stake:.2f}')\n")
        why = self.last(task.bets_in_a_loop({}))["why"]
        self.assertEqual((why["before"], why["lines"][-1]["n"], why["said"]), ("With another list, it stops.", 4, "KeyError: 'eva'"))
        self.assertIn({"name": "bet['player']", "is": '"eva"', "kind": "a text"}, why["values"])

    def test_the_function_that_the_game_calls(self):
        self.put(task.PLAYERS, 'def make_player(player_id):\n    username = "player" + player_id\n    return (player_id, username, "Malta", None)\n')
        why = self.last(task.make_players({}))["why"]
        self.assertEqual(why["values"], [{"name": "player_id", "is": "1", "kind": "a whole number"}])
        self.assertIn('`f"player{player_id}"`', why["fix"])

    def test_a_script_that_fails_in_another_way_the_second_time(self):
        """The values must belong to the error on the page. If they don't, they stay away."""
        self.put(task.BET, "import random\nx = random.random()\n{}[x]\n")
        why = self.last(task.first_script({}))["why"]
        self.assertEqual((why["values"], marked(why)), ([], "{}[x]"))

    def test_a_script_runs_only_once_if_it_works(self):
        self.put(task.BET, "print('fine')\n")
        with mock.patch.object(task, "run_python", wraps=task.run_python) as run:
            self.assertEqual(task.run_script(task.BET).code, 0)
            self.assertEqual(run.call_count, 1)

    def test_special_cases_keep_their_own_words(self):
        for code, words in (("exit()\n", "exit()"), ("input()\n", "without `input()`"), ("while True:\n    pass\n", "a loop that never ends")):
            with self.subTest(code), mock.patch.object(task, "SECONDS", 2):
                self.put(task.BET, code)
                item = self.last(task.first_script({}))
                self.assertNotIn("why", item)
                self.assertIn(words, item["detail"]) if code != "exit()\n" else None

    def test_the_later_levels(self):
        """They run a script once, because it changes things, so there are no values. But the place and the reason are there."""
        self.put("pipelines/live_bets.py", 'rows = [{"stake": "5"}]\ntotal = 0\nfor row in rows:\n    total += row["stake"]\n')
        run = task.run_python("pipelines/live_bets.py")
        said = "It stopped by itself. " + task.why(run, "pipelines/live_bets.py")
        self.assertEqual((marked(said.why), said.why["values"], said.before), ('total += row["stake"]', [], "It stopped by itself. "))
        self.assertIn('`row["stake"]` is a text', said.why["what"])
        # Level 12 works with a copy in a folder that may be gone
        gone = run._replace(err=run.err.replace(str(ROOT / "pipelines"), str(ROOT / "gone")).replace('"pipelines', '"gone'))
        self.assertEqual(marked(task.why(gone, "pipelines/live_bets.py").why), 'total += row["stake"]')
        self.assertIs(level12.why, task.why)

    WRONG = "def stakes(bets):\n    out = {}\n    for bet in bets:\n        out[bet['player']] += bet['stake']\n    return out\n"

    def test_the_practice(self):
        out = livecode.try_out("show-1.P2", self.WRONG)
        json.dumps(out)
        self.assertIn("The first time", out["calls"][0]["why"]["what"])
        self.assertIn("Python stopped in line 4", out["calls"][0]["error"])
        self.assertEqual(out["calls"][0]["why"]["values"][0], {"name": "out", "is": "{}", "kind": "a dictionary, and it's empty"})
        out = livecode.try_out("show-1.P2", "def stakes(bets)\n    return 1\n")
        self.assertEqual((marked(out["why"]), out["why"]["said"]), (")", "SyntaxError: expected ':'"))
        self.assertNotIn("why", livecode.try_out("show-1.P2", "def other():\n    pass\n"))
        self.assertNotIn("why", livecode.try_out("show-1.P2", "exit()\n"))

    def test_python_itself_breaks_down(self):
        with mock.patch.object(livecode, "run_python", return_value=task.Run(3221225725, "", "", False)):
            self.assertEqual(livecode.try_out("show-1.P2", "x = 1\n")["error"], task.DIED)
        self.assertEqual(task.why(task.Run(3221225725, "", "", False), task.BET), task.DIED)

    def test_the_report_of_the_practice(self):
        item = self.last(livecode.grade("show-1.P2", self.WRONG))
        self.assertEqual((item["label"], item["why"]["after"]), ("The example from the task", ""))
        # it only stops in a situation that nobody asked about: the question comes after the explanation
        p = livecode.PROBLEM["ab-revenue"]
        code = f"def {p['call']}(items):\n    out = {{}}\n    for row in items:\n        out[row['product']] = out.get(row['product'], 0) + row['quantity'] * row['price']\n    return out\n"
        item = next(c for c in livecode.grade("ab-revenue", code).to_dict()["checks"] if not c["ok"])
        self.assertIn("no key `\"quantity\"`", item["why"]["what"])
        self.assertIn("You could have asked", item["why"]["after"])
        self.assertFalse(item["why"]["after"].startswith("."))
        self.assertIn("You could have asked", item["detail"])

    def test_two_examples_with_the_same_mistake(self):
        p = next(p for p in livecode.PROBLEM.values() if p["kind"] != "sql" and len(p["examples"]) > 1)
        out = livecode.try_out(p["id"], f"def {p['call']}(*args):\n    return args + 5\n")
        self.assertEqual(["why" in c for c in out["calls"]], [True] + [False] * (len(p["examples"]) - 1))
        self.assertTrue(all("TypeError" in c["error"] for c in out["calls"]))

    def test_the_technical_screen_does_not_explain(self):
        pid = next(p["id"] for p in livecode.PROBLEM.values() if p["kind"] != "sql" and p["id"] in live.PROBLEM)
        call = livecode.PROBLEM[pid]["call"]
        for code in (f"def {call}(*args)\n    pass", f"def {call}(*args):\n    return args + 5"):
            with self.subTest(code):
                self.assertIn('"why"', json.dumps(live.run(pid, code)))
                with mock.patch.object(live, "_screen", return_value={"problems": [pid]}):
                    out = json.dumps(live.run(pid, code))
                self.assertNotIn('"why"', out)
                self.assertIn("Error", out)


if __name__ == "__main__":
    unittest.main()
