"""The web pages. Runs on this computer only."""

import secrets
from datetime import date, datetime
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.exceptions import SecurityError

from . import ai, files
from .extract import KINDS
from .quantities import to_compare
from .store import Store, summarise

ROOT = Path(__file__).resolve().parent.parent
REVIEW_AFTER_DAYS = 365
FILTERS = {"all": "All", "open": "Not approved", "gap": "Possible gaps", "must": "Mandatory"}


def is_old(entry):
    return (date.today() - date.fromisoformat(entry["reviewed"])).days > REVIEW_AFTER_DAYS


def nice_date(value):
    if not value:
        return "No deadline"
    day = date.fromisoformat(value)
    return f"{day.day} {day:%b %Y}"


def days_left(value):
    if not value:
        return ""
    days = (date.fromisoformat(value) - date.today()).days
    return "deadline passed" if days < 0 else "due today" if days == 0 else f"{days} day{'s' if days != 1 else ''} left"


def create_app(database=None, sample_folder=ROOT / "data"):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=10 * 1024 * 1024,
                      SESSION_COOKIE_SAMESITE="Strict", TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    store = Store(database or ROOT / "instance" / "answerdesk.db")
    app.extensions["store"] = store
    ai_drafts = {}  # AI text waiting to be shown once; it is only saved when a person saves it
    app.jinja_env.filters.update(nice_date=nice_date, days_left=days_left)
    app.jinja_env.tests["old"] = is_old
    app.jinja_env.globals.update(KINDS=KINDS, LEVELS=files.LEVELS, STATUSES=files.STATUSES, FILTERS=FILTERS)

    @app.context_processor
    def form_token():
        session.setdefault("token", secrets.token_hex(16))
        return {"token": session["token"]}

    @app.before_request
    def check_token():
        """Other websites open in the browser must not be able to post to this app."""
        if request.method == "POST" and not secrets.compare_digest(
                request.form.get("token", "").encode(), session.get("token", "-").encode()):
            abort(400, "The form is out of date. Go back, reload the page and try again.")

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def problem(error):
        if isinstance(error, SecurityError):  # wrong host name: no page links can be built
            return "Open this app at http://127.0.0.1:5000", 400
        text = {404: "This page does not exist.", 413: "The file is too large. The limit is 10 MB."}
        return render_template("error.html", message=text.get(error.code, error.description)), error.code

    def need(row):
        return row or abort(404)

    def field(name, limit=200):
        return request.form.get(name, "").strip()[:limit]

    # Bids

    @app.get("/")
    def home():
        return render_template("home.html", bids=store.bids(), entry_count=len(store.entries()))

    @app.post("/sample")
    def sample():
        return redirect(url_for("bid", bid_id=store.load_sample(sample_folder)))

    @app.route("/bids/new", methods=["GET", "POST"])
    def new_bid():
        if request.method == "GET":
            return render_template("new_bid.html", form={})
        text, upload = request.form.get("text", ""), request.files.get("file")
        try:
            if not field("title"):
                raise files.FileError("Give the bid a name.")
            if field("deadline"):
                try:
                    datetime.strptime(field("deadline"), "%Y-%m-%d")
                except ValueError as error:
                    raise files.FileError("The deadline is not a valid date.") from error
            if upload and upload.filename:
                text = files.read_upload(upload.filename, upload.read())
            if not text.strip():
                raise files.FileError("Choose a file or paste the text of the RFP.")
        except files.FileError as error:
            flash(str(error), "error")
            return render_template("new_bid.html", form=request.form), 400
        return redirect(url_for("bid", bid_id=store.add_bid(field("title"), field("client"), field("deadline"), text)))

    @app.get("/bids/<int:bid_id>")
    def bid(bid_id):
        record, items = need(store.bid(bid_id)), store.items(bid_id)
        show = request.args.get("show", "all")
        tests = {"open": lambda i: i["status"] != "approved", "must": lambda i: i["kind"] == "must",
                 "gap": lambda i: i["level"] == "gap" and i["status"] != "approved"}
        shown = [i for i in items if tests.get(show, lambda i: True)(i)]
        wanted = request.args.get("item", type=int)
        current = next((i for i in items if i["id"] == wanted), shown[0] if shown else None)
        page = {"bid": record, "items": items, "shown": shown, "show": show if show in FILTERS else "all",
                "current": current, "summary": summarise(items), "left_out": store.left_out(bid_id)}
        if current:
            entries = {e["id"]: e for e in store.entries()}
            suggestions = [(s, entries[s.entry_id]) for s in store.suggestions(current["text"])]
            chosen = entries.get(request.args.get("use") or current["entry_id"])
            answer = current["answer"]
            if chosen and (request.args.get("use") or not answer):
                answer = chosen["body"]
            answer = ai_drafts.pop(current["id"], answer)
            page.update(entries=entries, suggestions=suggestions, chosen=chosen, answer=answer, compare=to_compare(current["text"], answer))
        return render_template("bid.html", **page)

    @app.post("/items/<int:item_id>")
    def save_item(item_id):
        item = need(store.item(item_id))
        action, answer = request.form.get("action"), field("answer", 10000)
        entry = store.entry(field("entry_id"))
        entry_id, owner = entry["id"] if entry else None, field("owner", 80)
        here = url_for("bid", bid_id=item["bid_id"], item=item_id, show=request.form.get("show", "all"))

        if action == "leave_out":
            store.set_kind(item_id, None)
            flash("Moved to the sentences that were left out.")
            return redirect(url_for("bid", bid_id=item["bid_id"]))
        if action == "ai":
            # Keep what the person typed. Unchanged approved answers stay approved.
            same = answer == item["answer"]
            store.save_answer(item_id, entry_id, answer, item["status"] if same else "draft", owner)
            if not entry:
                flash("Choose a library entry first. The AI may only use facts from an entry.", "error")
                return redirect(here)
            try:
                ai_drafts[item_id] = ai.reword(item["text"], entry["body"])
                flash("This is an AI draft and is not saved yet. Read it against the library entry first.")
            except ai.AIError as error:
                flash(str(error), "error")
            return redirect(here)
        if action != "approve":
            store.save_answer(item_id, entry_id, answer, "draft" if answer else "open", owner)
            flash("Saved as a draft." if answer else "Saved without an answer.")
            return redirect(here)

        # Approving is the one step that lets text into the response document.
        problem = None
        if not answer:
            problem = "Write an answer before you approve it."
        elif to_compare(item["text"], answer) and not request.form.get("compared"):
            problem = "The client's numbers differ from yours. Compare them and tick the box before you approve."
        if problem:
            store.save_answer(item_id, entry_id, answer, "draft" if answer else "open", owner)
            flash(problem, "error")
            return redirect(here)
        if field("new_title"):
            entry_id = store.save_entry(field("new_title"), answer)
        store.save_answer(item_id, entry_id, answer, "approved", owner)
        flash("Approved.")
        ids = [i["id"] for i in store.items(item["bid_id"]) if i["status"] != "approved"]
        following = next((i for i in ids if i > item_id), ids[0] if ids else item_id)
        return redirect(url_for("bid", bid_id=item["bid_id"], item=following, show=request.form.get("show", "all")))

    @app.post("/items/<int:item_id>/add")
    def add_item(item_id):
        item = need(store.item(item_id))
        kind = request.form.get("kind")
        store.set_kind(item_id, kind if kind in KINDS else "must")
        return redirect(url_for("bid", bid_id=item["bid_id"], item=item_id))

    @app.post("/bids/<int:bid_id>/<action>")
    def bid_action(bid_id, action):
        need(store.bid(bid_id))
        if action == "delete":
            store.delete_bid(bid_id)
            flash("Bid deleted.")
            return redirect(url_for("home"))
        if action != "match":
            abort(404)
        store.match_again(bid_id)
        flash("Matched again with the current library. Drafts and approved answers were not changed.")
        return redirect(url_for("bid", bid_id=bid_id))

    @app.get("/bids/<int:bid_id>/export.<kind>")
    def export(bid_id, kind):
        record, items = need(store.bid(bid_id)), store.items(bid_id)
        if kind == "xlsx":
            data = files.matrix_xlsx(record, items, {e["id"]: e["title"] for e in store.entries()})
            return send_file(data, as_attachment=True, download_name=f"bid-{bid_id}-compliance-matrix.xlsx")
        if kind == "docx":
            return send_file(files.response_docx(record, items), as_attachment=True,
                             download_name=f"bid-{bid_id}-response.docx")
        abort(404)

    # Library

    @app.get("/library")
    def library():
        return render_template("library.html", entries=store.entries())

    @app.route("/library/new", methods=["GET", "POST"])
    @app.route("/library/<entry_id>", methods=["GET", "POST"])
    def edit_entry(entry_id=None):
        entry = need(store.entry(entry_id)) if entry_id else {"title": "", "body": "", "questions": []}
        if request.method == "GET":
            return render_template("entry.html", entry=entry)
        if request.form.get("action") == "delete" and entry_id:
            store.delete_entry(entry_id)
            flash("Entry deleted.")
            return redirect(url_for("library"))
        questions = [q.strip() for q in field("questions", 20000).splitlines() if q.strip()]
        if not field("title") or not field("body", 10000):
            flash("An entry needs a title and an answer.", "error")
            return render_template("entry.html", entry={**entry, "title": field("title"), "questions": questions,
                                                        "body": field("body", 10000)}), 400
        store.save_entry(field("title"), field("body", 10000), questions, entry_id)
        flash("Entry saved and marked as reviewed today.")
        return redirect(url_for("library"))

    return app

