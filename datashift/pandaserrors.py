"""Errors that come from pandas: a column that isn't there, `and` between two columns, an amount with a comma.

This is a part of pyerrors.Stopped, like classerrors.py. The rules only count if pandas stands in the traceback, because a KeyError of a dictionary is something else.
Their messages are the ones of pandas 2 and 3."""
from __future__ import annotations

import ast
import difflib
import re

from .sqlerrors import Advice, _list

PANDAS = re.compile(r'File "[^"\n]*[\\/]pandas[\\/]')
WORDS = {"append": "`pd.concat([a, b])` puts two tables below each other.", "join_on": "It's called `merge`.", "select": "Columns stand in brackets: `t[[\"player\", \"amount\"]]`.",
         "filter_by": "A condition stands in brackets: `t[t[\"amount\"] > 5]`.", "order_by": "It's called `sort_values`.", "group_by": "It's called `groupby`, in one word.", "distinct": "It's called `drop_duplicates()`.",
         "sort": "It's called `sort_values(\"column\")`.", "count_values": "It's called `value_counts()`.", "dropduplicates": "It's called `drop_duplicates()`.", "to_csv_file": "It's called `to_csv`."}


class WithTables:
    """Every rule gives back an Advice, or None if the general rules in pyerrors.py say it better."""

    def _columns(self, n) -> list[str]:
        """The columns of the table with this name, if the game saw them when the script stopped."""
        v = self.value(n) if n is not None else None
        return [k.strip('"') for k in (v["keys"] or [])] if v and v["type"] == "DataFrame" else []

    def _table(self):
        """The table that stands in this line, and its columns."""
        for n in sorted((x for x in ast.walk(self.stmt or ast.Pass()) if isinstance(x, ast.Name)), key=lambda x: (x.lineno, x.col_offset)):
            if (columns := self._columns(n)):
                return n, columns
        return None, []

    # ------------------------------------------------------------ columns
    def no_column(self, k: str) -> Advice | None:
        names = [x for x in re.findall(r"'([^']*)'", k) if x != "str" and x != "object"] or [k.strip("'\"")]
        name = names[0].removeprefix("Column not found: ")
        if "not found in axis" in k:
            return Advice(f"`.drop(…)` looks for a **row** with the name `{name}`, and there's none.", f"To delete a column, say it: `.drop(columns=\"{name}\")`.")
        if k.startswith("(") and len(names) > 1:
            return Advice("Two columns need two pairs of brackets: the outer ones take something out of the table, and the inner ones are a list.", f"Write `[[{', '.join(chr(34) + x + chr(34) for x in names)}]]`.")
        n = self.node.value if isinstance(self.node, ast.Subscript) and isinstance(self.node.value, ast.Name) else None
        columns = self._columns(n)
        if n is None or not columns:
            n, columns = self._table()
        table = self.show(n, "The table")
        table = table[0].upper() + table[1:]
        if len(columns) == 1 and any(s in columns[0] for s in ";\t"):
            sign = ";" if ";" in columns[0] else "\\t"
            return Advice(f"{table} has only one column, and its name is {self._tick(columns[0])}. pandas looked for commas, but this file has something else between its values.", f"Say it when you read the file: `pd.read_csv(…, sep=\"{sign}\")`.")
        near = [c for c in columns if c.lower().strip() == name.lower().strip()] or difflib.get_close_matches(name, columns, 1, 0.6)
        if near and near[0] != name:
            return Advice(f"{table} has no column `{name}`.", f"Do you mean `{near[0]}`?" + (" Capital letters count." if near[0].lower() == name.lower() else ""))
        if name in columns:
            other = "In a `merge`, both tables need the column. " if isinstance(self.call(), ast.Call) and "merge" in (self.src(self.stmt, 400) or "") else ""
            return Advice(f"{table} has a column `{name}`, but the table that pandas asked here doesn't.", other + "Look at its columns with `print(….columns)`.")
        have = f" It has {_list(columns[:10])}." if columns else ""
        return Advice(f"There's no column `{name}` in this table.{have}", "Look for a typing mistake. `print(table.columns)` shows the names of all columns." if not columns else "Is it another table that you need, or did an earlier line take the column away?")

    @staticmethod
    def _tick(text: str) -> str:
        return "`" + text.replace("`", "'") + "`"

    def no_method(self, t: str, a: str) -> Advice | None:
        if a.lower() in WORDS:
            return Advice(f"A table of pandas has no `.{a}`.", WORDS[a.lower()])
        n = self.node.value if isinstance(self.node, ast.Attribute) else None
        columns = self._columns(n)
        near = difflib.get_close_matches(a, columns, 1, 0.6)
        if near:
            return Advice(f"{self.show(n, 'The table')} has no column `{a}`.", f"Do you mean `{near[0]}`? With brackets, it always works: `{self.src(n) or 'table'}[\"{near[0]}\"]`.")
        said = re.search(r"Did you mean: '(\w+)'", self.msg)
        what = "A table of pandas (`DataFrame`)" if t == "DataFrame" else "One column (`Series`)"
        return Advice(f"{what} has no `.{a}`.", f"Do you mean `.{said.group(1)}`?" if said else "Look for a typing mistake." + (" If it's a column, write it in brackets: `table[\"" + a + "\"]`." if t == "DataFrame" else ""))

    def only_text(self, *_) -> Advice:
        return Advice("`.str` only works with a column of texts, but this one has numbers in it.", "Look at the line that reads the file. With `dtype=str`, every column stays a text until you change it yourself. Or has an earlier line already done the job?")

    def only_dates(self, *_) -> Advice:
        return Advice("`.dt` only works with a column of dates, but this one is still text.", "Turn it into dates first: `pd.to_datetime(column, format=\"%d.%m.%Y\")`.")

    # ------------------------------------------------------------ conditions
    def two_answers(self, *_) -> Advice:
        words = [x for x in ast.walk(self.stmt or ast.Pass()) if isinstance(x, (ast.BoolOp, ast.UnaryOp)) and (isinstance(x, ast.BoolOp) or isinstance(x.op, ast.Not))]
        if words:
            old, new = ("and", "&") if isinstance(words[0], ast.BoolOp) and isinstance(words[0].op, ast.And) else ("or", "|") if isinstance(words[0], ast.BoolOp) else ("not", "~")
            example = "~t[\"paid\"]" if new == "~" else f"(t[\"a\"] > 1) {new} (t[\"b\"] == \"x\")"
            return Advice(f"A column has one answer for each row, but `{old}` wants a single one for all of them.", f"For columns, it's called `{new}`, and each part needs its own round brackets: `{example}`." if new != "~" else f"For columns, it's called `~`: `{example}`.",
                          self.spot_of(words[0]))
        return Advice("This condition has one answer for each row, and an `if` needs a single one.", "Do you mean \"at least one row\"? Then put `.any()` behind it. \"Every row\" is `.all()`. To keep only some rows, use brackets: `table[condition]`.")

    def no_brackets(self, *_) -> Advice:
        return Advice("Python reads `&` and `|` before `==` and `>`. So here, it puts the wrong parts together.", "Give each part its own round brackets: `(t[\"a\"] > 1) & (t[\"b\"] == \"x\")`.")

    # ------------------------------------------------------------ texts and numbers
    def comma_number(self, text: str) -> Advice:
        inside = text[1:-1]
        if not inside.strip():
            return Advice("There's an empty text in this column, and that isn't a number.", "Which rows are empty, and why? Look at them first: `table[table[\"amount\"] == \"\"]`.")
        if re.fullmatch(r"\s*-?[\d.]*,\d+\s*", inside):
            wrong = self._plain_replace()
            if wrong:
                return Advice(f"`{inside}` still has its comma. Without `.str`, `replace` only changes values that are **exactly** `,`.", "Write `.str.replace(\",\", \".\")`.")
            both = "." in inside
            return Advice(f"`{inside}` has a comma for the cents" + (", and a point for the thousands" if both else "") + ". Python only knows the point for the cents.",
                          "Change the text first: " + ("`.str.replace(\".\", \"\").str.replace(\",\", \".\")`, in this order." if both else "`.str.replace(\",\", \".\")`. Are there bigger amounts, like `1.250,00`? Then take out the point before that."))
        if inside.count(".") > 1:
            return Advice(f"`{inside}` has two points. One was for the thousands, and one was the comma.", "The order matters. First take out the points, then make a point out of the comma: `.str.replace(\".\", \"\").str.replace(\",\", \".\")`.")
        return Advice(f"In this column, there's the text `{inside}`, and that isn't a number.", "Look at these rows first. Do they belong into your table at all?")

    def _plain_replace(self) -> bool:
        return any(isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr == "replace" and not (isinstance(x.func.value, ast.Attribute) and x.func.value.attr == "str")
                   for x in ast.walk(self.stmt or ast.Pass()))

    def text_column(self, *_) -> Advice:
        return Advice("One of these columns is still text, so pandas can't calculate with it or compare it with a number.", "Turn it into numbers first, for example with `.astype(float)`. `print(table.dtypes)` shows what every column is.")

    def empty_places(self, *_) -> Advice:
        return Advice("There are empty places in this column (`NaN`), and a whole number can't be empty.", "First say what an empty place means: `.fillna(0)`. Or is it an ID? Then it should stay a text: read the file with `dtype=str`.")

    def not_one(self, *_) -> Advice:
        return Advice("`.item()` takes the only value out of a column. But here, there isn't exactly one.", "Print what stands in front of `.item()`. No row? Then the condition doesn't fit, or an earlier line has already taken this row away. More than one? Then the condition isn't exact enough.")

    # ------------------------------------------------------------ merge
    def twice(self, side: str) -> Advice:
        call = next((x for x in ast.walk(self.stmt or ast.Pass()) if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr == "merge"), None)
        on = next((k.value.value for k in call.keywords if k.arg == "on" and isinstance(k.value, ast.Constant)), "") if call else ""
        table = (self.src(call.args[0]) if side == "right" and call.args else self.src(call.func.value)) if call else ""
        return Advice(f"`validate` has done its job: in `{table}`, some values of `{on}` stand more than once. Without the check, the rows on the other side would be doubled, and nobody would notice." if table and on else
                      "`validate` has done its job: one of the tables has the same value more than once. Without the check, rows would be doubled.",
                      f"Look at them: `{table or 'table'}[{table or 'table'}[\"{on or 'player'}\"].duplicated(keep=False)]`. Then decide which row counts, and only keep this one.")

    def twice_both(self) -> Advice:
        return self.twice("right")

    def other_types(self, a: str, b: str, column: str) -> Advice:
        return Advice(f"`{column}` is a text in one table, and a number in the other one. So nothing can fit together.", "Read both files in the same way. IDs should be texts: `dtype=str`.")

    # ------------------------------------------------------------ reading files
    def broken_lines(self, want: str, line: str, saw: str) -> Advice:
        return Advice(f"pandas thinks that this file has {want} column{'' if want == '1' else 's'}, but in line {line}, it finds {saw}. Usually, it cut the lines at the wrong sign.", "Open the file in VS Code. What stands between the values? Say it with `sep`: `pd.read_csv(…, sep=\";\")`.")

    def other_date(self, text: str, form: str) -> Advice:
        d = re.fullmatch(r"(\d\d?)([./-])(\d\d?)\2(\d{4})", text)
        if d and form.startswith("%m"):
            return Advice(f"pandas reads the month first, like in America. `{text}` can't be right then.", f"Say how your dates look: `pd.to_datetime(…, format=\"%d{d.group(2)}%m{d.group(2)}%Y\")`.")
        return Advice(f"`{text}` doesn't look like `{form}`.", "`%d` is the day, `%m` the month, and `%Y` the year with four digits. Everything between them has to be the same as in the file.")



# They come first, but only if pandas stands in the traceback. A rule that gives back None leaves the error to the others.
RULES = [(re.compile(rule, re.S), call) for rule, call in [
    (r"^KeyError: (.+)$", "no_column"),
    (r"^AttributeError: '(DataFrame|Series)' object has no attribute '(\w+)'", "no_method"),
    (r"^AttributeError: Can only use \.str accessor", "only_text"),
    (r"^AttributeError: Can only use \.dt accessor", "only_dates"),
    (r"^ValueError: The truth value of a (?:Series|DataFrame) is ambiguous", "two_answers"),
    (r"^TypeError: operation 'r?(?:and|or)_' not supported|^TypeError: unsupported operand type\(s\) for [&|]|^TypeError: Cannot perform 'r?(?:and|or)_'", "no_brackets"),
    (r"^ValueError: could not convert string to float: (.*)$", "comma_number"),
    (r"^ValueError: Unable to parse string (\"[^\"]*\"|'[^']*')", "comma_number"),
    (r"^TypeError: (?:Cannot perform reduction|operation '\w+' not supported for dtype 'str'|Invalid comparison between dtype=str|Could not convert string)", "text_column"),
    (r"^(?:pandas\.errors\.)?IntCastingNaNError|^ValueError: cannot convert float NaN to integer", "empty_places"),
    (r"^ValueError: can only convert an array of size 1", "not_one"),
    (r"^(?:pandas\.errors\.)?MergeError: Merge keys are not unique in (left|right) dataset", "twice"),
    (r"^(?:pandas\.errors\.)?MergeError: Merge keys are not unique in either dataset", "twice_both"),
    (r"^ValueError: You are trying to merge on (\S+) and (\S+) columns for key '([^']*)'", "other_types"),
    (r"^(?:pandas\.errors\.)?ParserError: Error tokenizing data\. C error: Expected (\d+) fields in line (\d+), saw (\d+)", "broken_lines"),
    (r"^ValueError: time data \"([^\"]*)\" doesn't match format \"([^\"]*)\"", "other_date"),
]]
