import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from answerdesk.web import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    app = create_app(tmp_path / "test.db")
    app.testing = True
    return app


@pytest.fixture
def store(app):
    return app.extensions["store"]


@pytest.fixture
def post(app):
    """Post a form the way the browser does, with the page's token."""
    client = app.test_client()

    def send(url, **form):
        token = re.search(r'name="token" value="(\w+)"', client.get("/library/new").text).group(1)
        return client.post(url, data={"token": token, **form}, follow_redirects=True,
                           content_type="multipart/form-data")
    send.client = client
    return send


@pytest.fixture
def sample(store):
    """The sample bid, as (bid id, a function that finds a requirement by a word)."""
    bid_id = store.load_sample(ROOT / "data")

    def find(word):
        return next(i for i in store.items(bid_id) if word in i["text"])
    return bid_id, find
