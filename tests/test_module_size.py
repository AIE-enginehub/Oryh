"""The four largest modules may shrink, never grow.

Review 2026-12-09, finding 11 (and 2026-11-12, finding 9): `app/schemas.py`,
`app/models.py`, `app/api/master_data.py` and `app/api/billing.py` grew with
every feature. New request and response models belong with their router
(docs/development/router-local-models.md), so these files have no reason to
get longer.

When one of them shrinks, lower its number here in the same change. Never
raise a number to make this test pass; put the new code where it belongs.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BASELINE = {
    "app/schemas.py": 6980,
    "app/models.py": 5449,
    "app/api/master_data.py": 3783,
    "app/api/billing.py": 3673,
}


def lines(path: str) -> int:
    return len((ROOT / path).read_text(encoding="utf-8").splitlines())


def test_the_large_modules_do_not_grow() -> None:
    grown = {path: (lines(path), limit) for path, limit in BASELINE.items() if lines(path) > limit}
    assert not grown, (
        "these modules grew past their baseline (now, limit): "
        f"{grown}. Put new models in their router (docs/development/router-local-models.md); "
        "do not raise the baseline."
    )


def test_the_api_reports_a_release_version() -> None:
    """2026-11-12 finding 9: the OpenAPI document said 0.1.0 to agents. It
    carries the release tag's number (app/version.py), vYYYY.M.D[.N]."""
    import re

    from app.main import app
    from app.version import RELEASE_VERSION

    assert re.fullmatch(r"20\d\d\.(1[0-2]|[1-9])\.([1-9]|[12]\d|3[01])(\.\d+)?", RELEASE_VERSION)
    assert app.openapi()["info"]["version"] == RELEASE_VERSION
