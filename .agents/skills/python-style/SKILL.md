---
name: python-style
description: Python code style for FinRadar (backend and packages/finradar_core) - PEP 8 enforced by ruff, full type hints, Google-style docstrings, logging instead of print, frozen dataclass DTOs, pydantic for external contracts, pytest conventions. Use for ANY Python file you create or edit in this repo; apply before django-clean-drf / django-celery-expert patterns.
---

# Python style (PEP 8 + ruff)

Applies to `backend/**` and `packages/finradar_core/**`. Formatting is not a matter of
taste here: `make lint` must pass (`ruff check` + `ruff format --check`), configuration
lives in each `pyproject.toml` (`[tool.ruff]`, mirrored in `references/ruff.toml`).

## Non-negotiables

1. **PEP 8 via ruff**: line length 100, double quotes, 4-space indent, LF, rules
   `E W F I B C4 UP DJ N SIM`. Run `make fmt` before finishing a task.
2. **Imports**: `from __future__ import annotations` is *not* needed on 3.12 - use native
   `X | None`, `list[str]`, `dict[str, int]`. Order: stdlib → third-party → first-party
   (`apps`, `config`, `core`, `finradar_core`) → local. One import per line, absolute
   imports, `TYPE_CHECKING` for type-only imports that would create cycles.
3. **Type hints on every public function/method** (arguments and return). Private
   helpers too when the signature is not obvious.
4. **Docstrings** (Google style) on modules, public classes and functions that carry
   domain rules. Explain *why* and the contract, not what the code obviously does.
5. **No `print`**: `logger = logging.getLogger(__name__)`; structured `extra={...}`; never
   log secrets, tokens, API keys or full URLs with query strings.
6. **Naming**: `snake_case` functions/variables, `PascalCase` classes, `UPPER_CASE`
   module constants, verbs for functions (`compute_weights`, `load_filing`), nouns for
   data. No abbreviations except widely known (`bps`, `cov`, `mu`, `id`).
7. **Small units**: functions ≤ ~25 lines, ≤ 3 nesting levels, early returns / guard
   clauses. Three uses before an abstraction (YAGNI).
8. **Errors**: business-rule failures return values (`Output` DTO with `success/error`
   or `tuple[bool, str]`), see `django-clean-drf`. Exceptions are for programming errors
   and infrastructure faults. Never `except Exception: pass`; catch the narrowest type,
   log with `logger.exception`.
9. **DTOs**: `@dataclass(frozen=True, slots=True)`. **External contracts** (LLM JSON,
   FMP payloads): `pydantic.BaseModel` with validators that coerce/clamp, never crash on
   one out-of-vocabulary label.
10. **Numbers**: `Decimal` for money in Django models (`DecimalField`); floats only inside
    numpy/pandas maths. Keep unit/currency/period next to every stored number.
11. **Dates**: timezone-aware `datetime` (`django.utils.timezone.now()`), ISO strings at
    the boundaries. Point-in-time fields are explicit (see `finradar-domain`).
12. **Tests**: pytest, one behaviour per test, name `test_<unit>_<expected>()`, arrange-
    act-assert, factories (`factory_boy`) instead of fixtures with hand-built rows,
    `@pytest.mark.django_db` only where the DB is touched. Pure-Python code in
    `finradar_core` is tested without Django and without network (fixtures on disk).

## Layout of a module

```python
"""One-line purpose.

Longer explanation of the contract and the domain rule this module enforces.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from django.db import transaction

from core.models import BaseModel

logger = logging.getLogger(__name__)

MAX_VIEW_BPS = 300


@dataclass(frozen=True, slots=True)
class WeightsInput:
    tickers: tuple[str, ...]
    max_weight: Decimal


def compute_weights(data: WeightsInput) -> dict[str, Decimal]:
    """Return target weights per ticker, summing to 1 within 1e-6."""
    if not data.tickers:
        return {}
    ...
```

## Checklist before you say "done"

- [ ] `make lint` green (ruff check + format) and `make test` green
- [ ] public API typed and documented; no `Any` where a real type exists
- [ ] no `print`, no secrets in logs, no bare `except`
- [ ] new behaviour has a test; edge cases (empty input, missing data → `None`, not 0)
- [ ] module names and functions read as English sentences
