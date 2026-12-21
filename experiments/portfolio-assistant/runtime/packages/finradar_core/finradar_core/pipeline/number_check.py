"""Find numbers in an answer that its sources do not contain.

A number is supported when some source number, rounded to the answer's precision, equals it.
Signs and units are not compared and nothing is derived (no sums or differences), so a passed
check does not mean the sentence around a number is right.
"""

import re
from collections.abc import Iterable, Mapping

# Not quantities: identifiers, citation markers, filing form names, list numbering.
_IGNORED = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
    r"|\[(?:view|quote):[^\]]*\]|\[\d+\]"
    r"|\b(?:10-K|10-Q|8-K)\b|\bS&P ?500\b"
    r"|^[ \t]*\d{1,2}[.)](?=[ \t])",
    re.IGNORECASE | re.MULTILINE,
)
_NUMBER = re.compile(
    r"(?<![A-Za-zА-Яа-яІіЇїЄєҐґ_\d])"
    r"(?:(?<![.,])\d{1,3}(?:[   ]\d{3}(?!\d))+(?:[.,]\d+)?|\d+(?:[.,]\d+)*)"
)
_GROUPED = re.compile(r"\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3}){2,}")

Reading = tuple[float, int]  # value and the number of decimals it was written with


def _readings(token: str) -> list[list[Reading]]:
    """Numbers in one token; each number has one or two ways to read its separators."""
    token = re.sub(r"[   ]", "", token)
    if "," in token and "." in token:
        mark = max(token.rfind(","), token.rfind("."))
        whole, fraction = re.sub(r"[.,]", "", token[:mark]), token[mark + 1 :]
        return [[(float(f"{whole}.{fraction}"), len(fraction))]]
    found: list[Reading] = []
    if _GROUPED.fullmatch(token):
        found.append((float(re.sub(r"[.,]", "", token)), 0))
    if token.count(",") + token.count(".") <= 1:
        fraction = re.split(r"[.,]", token)[1:] or [""]
        found.append((float(token.replace(",", ".")), len(fraction[0])))
    if found:
        return [found]
    return [[(float(part), 0)] for part in re.split(r"[.,]", token)]  # e.g. a dotted date


def _written(text: str) -> list[tuple[str, list[Reading]]]:
    cleaned = _IGNORED.sub(" ", text)
    return [(m.group(), r) for m in _NUMBER.finditer(cleaned) for r in _readings(m.group())]


def source_numbers(source: object) -> set[float]:
    """Absolute values of every number in nested data, including list lengths."""
    if isinstance(source, bool) or source is None:
        return set()
    if isinstance(source, int | float):
        return {abs(float(source))}
    if isinstance(source, str):
        return {value for _, readings in _written(source) for value, _ in readings}
    if isinstance(source, Mapping):
        items: Iterable[object] = [*source.keys(), *source.values()]
        found: set[float] = set()
    elif isinstance(source, list | tuple):
        items, found = source, {float(len(source))}
    else:
        return source_numbers(str(source))
    for item in items:
        found |= source_numbers(item)
    return found


def unsupported_numbers(answer: str, sources: Iterable[object]) -> list[str]:
    """Numbers of ``answer``, as written, that no source supports."""
    known = {0.0, 100.0}
    for source in sources:
        known |= source_numbers(source)
    return [
        token
        for token, readings in _written(answer)
        if not any(
            abs(value - other) <= 0.5 * 10**-decimals + 1e-9
            for value, decimals in readings
            for other in known
        )
    ]
