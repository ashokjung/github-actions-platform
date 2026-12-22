import os

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("RUN_INTEGRATION"), reason="set RUN_INTEGRATION=1 to run")
def test_full_flow_against_running_stack() -> None:
    """Example integration test; CI excludes it with test-args: -m 'not integration'."""
    client = TestClient(app)
    assert client.get("/health").status_code == 200
