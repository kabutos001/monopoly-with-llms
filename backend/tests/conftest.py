"""Shared test fixtures.

Tests run against the FastAPI app via ``TestClient``. Fixtures that need a
database are left to the project using this template — add an engine/session
fixture here once you have models worth testing.
"""

from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

# Before the app loads: tests must never touch the real game in saves/.
os.environ['SAVES_DIR'] = tempfile.mkdtemp(prefix='monopoly-test-saves-')

from app.main import app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    """A TestClient bound to the FastAPI app."""
    return TestClient(app)
