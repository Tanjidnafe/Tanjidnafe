"""The web pages. Runs on this computer only."""

import secrets
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.exceptions import SecurityError

from . import importer, insights
from .charts import sales_chart
from .measure import measure
from .store import Store, daily_sales
from .words import WEEKDAYS, Words

ROOT = Path(__file__).resolve().parent.parent


def days_between(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def judge(campaign, lines, campaigns):
    """The full result of one campaign: the promoted sales, the other items, and the money."""
    start, end = date.fromisoformat(campaign["start"]), date.fromisoformat(campaign["end"])
    others = [c for c in campaigns if c["id"] != campaign["id"]]
    other_days = {day for c in others for day in days_between(c["start"], c["end"])}
    sales = daily_sales(lines, item=campaign["item"] or None)
    result = measure(sales, start, end, other_days)
    rest = measure(daily_sales(lines, without=campaign["item"]), start, end, other_days) if campaign["item"] else None
    overlap = [c["name"] for c in others if c["start"] <= campaign["end"] and c["end"] >= campaign["start"]]
    margin = campaign["margin"] / 100
    return {"result": result, "rest": rest, "sales": sales, "start": start, "end": end, "overlap": overlap,
            "profit": result.extra * margin, "net": result.extra * margin - campaign["cost"],
            "net_low": result.extra_low * margin - campaign["cost"], "net_high": result.extra_high * margin - campaign["cost"]}


def create_app(database=None, sample_folder=ROOT / "data"):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=30 * 1024 * 1024,
                      SESSION_COOKIE_SAMESITE="Strict", TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    store = Store(database or ROOT / "instance" / "campaignproof.db")
    app.extensions["store"] = store
    uploads = {}  # files waiting for the column check: {code: (client id, column names, rows)}
    english = Words("en")
    app.jinja_env.globals.update(w=english, WEEKDAYS=WEEKDAYS["en"], FIELDS=importer.FIELDS)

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
            return "Open this app at http://127.0.0.1:5001", 400
        text = {404: "This page does not exist.", 413: "The file is too large. The limit is 30 MB."}
        return render_template("error.html", message=text.get(error.code, error.description)), error.code

    def need(row):
        return row or abort(404)

    def field(name):
        return request.form.get(name, "").strip()[:200]

    def number(name, label, low, high):
        value = importer.to_number(field(name))
        if value is None or not low <= value <= high:
            raise ValueError(f"{label} must be a number from {low:g} to {high:,.0f}.")
        return value

    # Clients

    @app.get("/")
    def home():
        return render_template("home.html", clients=store.clients())

    @app.post("/sample")
    def sample():
        header, rows = importer.read_table("sample.csv", (Path(sample_folder) / "sample_orders.csv").read_bytes())
        lines, _ = importer.read_lines(rows, importer.guess_columns(header), store.salt)
        client_id = store.save_client("Sample Restaurant (invented)", "Your agency name", 35, is_sample=True)
        store.add_lines(client_id, lines)
        store.add_campaign(client_id, "Boosted Facebook post", "2026-10-01", "2026-10-07", "", 1500, 35)
        store.add_campaign(client_id, "Kacchi week video", "2026-11-20", "2026-11-29", "Kacchi Biryani", 2000, 35)
        return redirect(url_for("client", client_id=client_id))

    @app.route("/clients/new", methods=["GET", "POST"])
    @app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
    def edit_client(client_id=None):
        record = need(store.client(client_id)) if client_id else {"name": "", "prepared_by": "", "margin": ""}
        if request.method == "GET":
            return render_template("client_form.html", client=record)
        if field("action") == "delete" and client_id:
            store.delete_client(client_id)
            flash("Client deleted, with all orders and campaigns.")
            return redirect(url_for("home"))
        try:
            if not field("name"):
                raise ValueError("Give the client a name.")
            margin = number("margin", "Gross margin", 1, 100)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("client_form.html", client={**record, **request.form}), 400
        return redirect(url_for("client", client_id=store.save_client(field("name"), field("prepared_by"), margin, client_id)))

    @app.get("/clients/<int:client_id>")
    def client(client_id):
        record, lines, campaigns = need(store.client(client_id)), store.lines(client_id), store.campaigns(client_id)
        facts = insights.overview(lines)
        return render_template(
            "client.html", client=record, facts=facts, items=store.items(client_id),
            campaigns=[(c, judge(c, lines, campaigns)) for c in campaigns],
            chart=sales_chart(daily_sales(lines), english) if lines else None,
            ideas=[english.idea(*idea) for idea in insights.ideas(facts)] if facts else [])

    # Orders: first upload, then check the columns, then save

    @app.post("/clients/<int:client_id>/upload")
    def upload(client_id):
        need(store.client(client_id))
        file = request.files.get("file")
        try:
            if not file or not file.filename:
                raise importer.ImportProblem("Choose a file first.")
            header, rows = importer.read_table(file.filename, file.read())
        except importer.ImportProblem as error:
            flash(str(error), "error")
            return redirect(url_for("client", client_id=client_id))
        while len(uploads) >= 3:
            uploads.pop(next(iter(uploads)))
        code = secrets.token_hex(8)
        uploads[code] = (client_id, header, rows)
        return redirect(url_for("columns", code=code))

    @app.route("/columns/<code>", methods=["GET", "POST"])
    def columns(code):
        if code not in uploads:
            abort(404)
        client_id, header, rows = uploads[code]
        chosen = importer.guess_columns(header)
        if request.method == "POST":
            chosen = {f: int(field(f)) for f in importer.FIELDS if field(f).isdigit() and int(field(f)) < len(header)}
            try:
                lines, report = importer.read_lines(rows, chosen, store.salt)
                if not lines:
                    reason = report["bad"][0][1] if report["bad"] else "all orders are cancelled"
                    raise importer.ImportProblem(f"No row could be used. First problem: {reason}.")
            except importer.ImportProblem as error:
                flash(str(error), "error")
            else:
                new, known = store.add_lines(client_id, lines)
                del uploads[code]
                message = f"{new:,} order lines added."
                if known:
                    message += f" {known:,} lines were already here and were skipped."
                if report["cancelled"]:
                    message += f" {report['cancelled']:,} cancelled or returned lines were left out."
                if report["date_format"]:
                    message += f" Dates were read as {report['date_format']} for 31 December 2026."
                flash(message)
                if report["bad"]:
                    row, reason = report["bad"][0]
                    flash(f"{len(report['bad']):,} rows could not be used. The first is data row {row}: {reason}.", "error")
                return redirect(url_for("client", client_id=client_id))
        return render_template("columns.html", client=store.client(client_id), header=header, rows=rows[:5],
                               count=len(rows), chosen=chosen)

    # Campaigns

    @app.post("/clients/<int:client_id>/campaigns")
    def add_campaign(client_id):
        need(store.client(client_id))
        try:
            if not field("name"):
                raise ValueError("Give the campaign a name.")
            try:
                start, end = date.fromisoformat(field("start")), date.fromisoformat(field("end"))
            except ValueError as error:
                raise ValueError("Choose a start date and an end date.") from error
            if not 0 <= (end - start).days <= 59:
                raise ValueError("The end must be on or after the start, and a campaign can last up to 60 days.")
            item = field("item")
            if item and item not in store.items(client_id):
                raise ValueError("Choose an item from the list.")
            cost, margin = number("cost", "Cost", 0, 1e8), number("margin", "Gross margin", 1, 100)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("client", client_id=client_id) + "#new-campaign")
        campaign_id = store.add_campaign(client_id, field("name"), start.isoformat(), end.isoformat(), item, cost, margin)
        return redirect(url_for("report", campaign_id=campaign_id))

    @app.get("/campaigns/<int:campaign_id>")
    def report(campaign_id):
        campaign = need(store.campaign(campaign_id))
        lines = store.lines(campaign["client_id"])
        words = Words(request.args.get("lang", "en"))
        judged = judge(campaign, lines, store.campaigns(campaign["client_id"]))
        result = judged["result"]
        shown = result.verdict not in ("empty", "short")
        chart = (sales_chart(judged["sales"], words, judged["start"], judged["end"], result.expected_by_day)
                 if result.verdict != "empty" else None)
        facts = insights.overview(lines)
        return render_template("report.html", client=store.client(campaign["client_id"]), campaign=campaign, r=result,
                               j=judged, t=words, shown=shown, chart=chart,
                               ideas=[words.idea(*idea) for idea in insights.ideas(facts)] if facts else [])

    @app.post("/campaigns/<int:campaign_id>/delete")
    def delete_campaign(campaign_id):
        campaign = need(store.campaign(campaign_id))
        store.delete_campaign(campaign_id)
        flash("Campaign deleted.")
        return redirect(url_for("client", client_id=campaign["client_id"]))

    return app
