import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import docx
import openpyxl
import pytest

from answerdesk import ai


def test_pages_open(post, sample):
    bid_id, _ = sample
    for url in ("/", "/library", "/library/new", "/library/uptime", "/bids/new", f"/bids/{bid_id}"):
        assert post.client.get(url).status_code == 200, url
    assert post.client.get("/bids/999").status_code == 404


def test_post_without_token_and_foreign_host_are_refused(post, sample):
    assert post.client.post(f"/bids/{sample[0]}/delete").status_code == 400
    assert post.client.get("/", headers={"Host": "evil.example"}).status_code == 400


def test_sample_bid(sample):
    _, find = sample
    assert find("encrypt")["entry_id"] == "data-encryption"
    assert find("SMS")["level"] == "gap"
    assert find("SMS")["entry_id"] is None


def test_upload_word_file(post, store):
    document = docx.Document()
    document.add_heading("Security", 1)
    document.add_table(1, 2).cell(0, 1).text = "The supplier must encrypt data."
    file = io.BytesIO()
    document.save(file)
    post("/bids/new", title="Word bid", file=(io.BytesIO(file.getvalue()), "rfp.docx"))
    item = store.items(store.bids()[0]["id"])[0]
    assert (item["section"], item["text"]) == ("Security", "The supplier must encrypt data.")


@pytest.mark.parametrize("name, data, message", [
    ("rfp.pdf", b"not a pdf", "could not be read"), ("rfp.exe", b"x", "Use a .docx"), ("rfp.txt", b" ", "No text")])
def test_bad_files_get_a_clear_message(post, store, name, data, message):
    page = post("/bids/new", title="Bad", file=(io.BytesIO(data), name))
    assert message in page.text and store.bids() == []


def test_different_numbers_block_approval_until_ticked(post, store, sample):
    item = sample[1]("data breach")
    form = {"action": "approve", "entry_id": "security-incident", "answer": "We tell you within 48 hours."}
    assert "24 hours" in post(f"/items/{item['id']}", **form).text
    assert store.item(item["id"])["status"] == "draft"
    post(f"/items/{item['id']}", compared="1", **form)
    assert store.item(item["id"])["status"] == "approved"


def test_empty_answer_cannot_be_approved(post, store, sample):
    item = sample[1]("SMS")
    assert "Write an answer" in post(f"/items/{item['id']}", action="approve", answer=" ").text
    assert store.item(item["id"])["status"] == "open"


def test_new_answer_joins_the_library_and_is_found_next_time(post, store, sample):
    bid_id, find = sample
    post(f"/items/{find('SMS')['id']}", action="approve", answer="We send reminders by SMS.", new_title="SMS reminders")
    best = store.suggestions("The system must send patients a text reminder (SMS)")[0]
    assert best.entry_id == "sms-reminders"


def test_match_again_keeps_drafts(post, store, sample):
    bid_id, find = sample
    post(f"/items/{find('encrypt')['id']}", action="save", entry_id="uptime", answer="My own text")
    post(f"/bids/{bid_id}/match")
    assert find("encrypt")["answer"] == "My own text" and find("encrypt")["entry_id"] == "uptime"


def test_left_out_sentence_can_be_added_and_removed(post, store, sample):
    bid_id, _ = sample
    sentence, before = store.left_out(bid_id)[0], len(store.items(bid_id))
    post(f"/items/{sentence['id']}/add", kind="should")
    assert len(store.items(bid_id)) == before + 1
    post(f"/items/{sentence['id']}", action="leave_out")
    assert len(store.items(bid_id)) == before


def test_exports(post, store, sample):
    bid_id, find = sample
    post(f"/items/{find('encrypt')['id']}", action="approve", entry_id="data-encryption", answer="=1+1")
    post(f"/items/{find('multi-factor')['id']}", action="save", answer="Secret draft text")
    sheet = openpyxl.load_workbook(io.BytesIO(post.client.get(f"/bids/{bid_id}/export.xlsx").data)).active
    assert sheet.max_row == len(store.items(bid_id)) + 1
    assert (sheet["G2"].value, sheet["G2"].data_type) == ("=1+1", "s")
    word = docx.Document(io.BytesIO(post.client.get(f"/bids/{bid_id}/export.docx").data))
    text = "\n".join(p.text for p in word.paragraphs)
    assert "=1+1" in text and "DRAFT" in text and "Secret draft text" not in text


@pytest.fixture
def fake_ollama(monkeypatch):
    """A small local server that answers like Ollama. No real model is used in the tests."""
    reply = {"text": ""}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"message": {"role": "assistant", "content": reply["text"]}}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(ai, "URL", f"http://127.0.0.1:{server.server_port}")
    yield reply
    server.shutdown()
    server.server_close()


def test_ai_draft_is_shown_but_not_saved(post, store, sample, fake_ollama):
    item = sample[1]("encrypt")
    fake_ollama["text"] = "We encrypt your data with AES-256."
    page = post(f"/items/{item['id']}", action="ai", entry_id="data-encryption", answer="My text")
    assert "We encrypt your data with AES-256." in page.text
    assert store.item(item["id"])["answer"] == "My text"


def test_ai_draft_with_invented_number_is_thrown_away(post, store, sample, fake_ollama):
    item = sample[1]("encrypt")
    fake_ollama["text"] = "We hold ISO 27001 and encrypt data."
    page = post(f"/items/{item['id']}", action="ai", entry_id="data-encryption", answer="My text")
    assert "thrown away" in page.text and "My text" in page.text


def test_app_works_without_ollama(post, store, sample, monkeypatch):
    monkeypatch.setattr(ai, "URL", "http://127.0.0.1:9")
    item = sample[1]("encrypt")
    page = post(f"/items/{item['id']}", action="ai", entry_id="data-encryption", answer="My text")
    assert "Ollama is not running" in page.text and "My text" in page.text
