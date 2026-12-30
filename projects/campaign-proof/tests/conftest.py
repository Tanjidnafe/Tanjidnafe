import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from campaignproof.web import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "test.db")


@pytest.fixture
def store(app):
    return app.extensions["store"]


@pytest.fixture
def post(app):
    """Post a form the way the browser does, with the page's token."""
    client = app.test_client()

    def send(url, **form):
        token = re.search(r'name="token" value="(\w+)"', client.get("/clients/new").text).group(1)
        return client.post(url, data={"token": token, **form}, follow_redirects=True, content_type="multipart/form-data")
    send.client = client
    return send
