from pathlib import Path
from typing import Any

import pytest

from labs.lab04.tests.factories import SAMPLE_PATH, make_payload


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture
def sample_path() -> Path:
    return SAMPLE_PATH


@pytest.fixture
def payload() -> dict[str, Any]:
    return make_payload()
