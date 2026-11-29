import textwrap


def md(text: str) -> str:
    """Dedent a triple-quoted markdown block."""
    return textwrap.dedent(text).strip()
