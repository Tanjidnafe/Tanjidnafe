import io

from campaignproof.insights import overview
from campaignproof.words import TEXT, Words


def test_sample_gives_the_known_answers(post, store):
    """The sample was made with a raise in Kacchi sales and an October post without effect."""
    page = post("/sample").text
    assert "Clearly higher" in page and "No clear change" in page
    kacchi, boost = store.campaigns(1)
    english, bangla = (post.client.get(f"/campaigns/{kacchi['id']}?lang={lang}").text for lang in ("en", "bn"))
    assert "Sales were clearly higher" in english and "Sample report with invented data" in english
    assert "বিক্রি স্পষ্টভাবে বেড়েছে" in bangla
    unclear = post.client.get(f"/campaigns/{boost['id']}").text
    assert "do not count this money" in unclear and "Left after the cost" not in unclear


def test_import_twice_adds_orders_once(post, store):
    post("/clients/new", name="Shop", prepared_by="Me", margin="40")
    data = b"Order No,Date,Item,Amount,Phone\n1,01/05/2026,<b>Tea</b>,20,01711000001\n1,01/05/2026,Cake,50,01711000001\n"
    for _ in range(2):
        page = post("/clients/1/upload", file=(io.BytesIO(data), "orders.csv"))
        assert "Check the columns" in page.text
        page = post(page.request.path, order="0", when="1", item="2", amount="3", customer="4")
    assert "already here" in page.text and "<b>Tea</b>" not in page.text
    lines = store.lines(1)
    assert len(lines) == 2 and lines[0]["hour"] is None
    assert b"1711000001" not in store.path.read_bytes()


def test_bad_forms_are_refused(post, store):
    assert post("/clients/new", name="Shop", margin="400").status_code == 400
    post("/clients/new", name="Shop", margin="40")
    form = {"name": "X", "start": "2026-05-10", "end": "2026-05-01", "cost": "0", "margin": "40"}
    assert "on or after the start" in post("/clients/1/campaigns", **form).text
    assert store.campaigns(1) == []


def test_campaign_without_orders_does_not_crash(post, store):
    post("/clients/new", name="Shop", margin="40")
    page = post("/clients/1/campaigns", name="Early", start="2026-05-01", end="2026-05-03", cost="0", margin="40")
    assert page.status_code == 200 and "no orders for these dates" in page.text


def test_token_and_foreign_host(post, store):
    post("/clients/new", name="Shop", margin="40")
    assert post.client.post("/clients/1/edit", data={"action": "delete"}).status_code == 400
    assert post.client.get("/", headers={"Host": "evil.example"}).status_code == 400
    assert post.client.get("/campaigns/99").status_code == 404


def test_delete_client_removes_orders(post, store):
    post("/sample")
    post("/clients/1/edit", action="delete")
    assert store.clients() == [] and store.lines(1) == [] and store.campaigns(1) == []


def test_sample_ideas_match_how_it_was_made(post, store):
    post("/sample")
    facts = overview(store.lines(1))
    assert {"Chicken Burger", "French Fries"} == {facts["pairs"][0]["a"], facts["pairs"][0]["b"]}
    assert facts["customers"]["lapsed"] >= 15  # 18 regulars were made to stop


def test_words():
    assert Words("en").money(1234567) == "৳12,34,567" and Words("en").money(-950) == "-৳950"
    assert Words("bn").money(1500) == "৳১,৫০০" and Words("bn").day("2026-12-31") == "৩১ ডিসেম্বর ২০২৬"
    assert all(len(pair) == 2 and all(pair) for pair in TEXT.values())
