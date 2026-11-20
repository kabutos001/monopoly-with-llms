"""Shared test fixtures.

Tests run against the FastAPI app via ``TestClient``. Fixtures that need a
database are left to the project using this template — add an engine/session
fixture here once you have models worth testing.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """A TestClient bound to the FastAPI app."""
    return TestClient(app)
