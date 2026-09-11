import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def aos_10q_html() -> str:
    return (FIXTURES / "AOS_10-Q_2012-11-06.html").read_text(encoding="utf-8", errors="ignore")


@pytest.fixture(scope="session")
def aos_view() -> dict:
    return json.loads((FIXTURES / "AOS_view_2012-11-06.json").read_text())
