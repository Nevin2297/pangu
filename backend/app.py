import json
import os
import secrets
import sqlite3
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, g, jsonify, request

from splitter import get_balances, settle

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    group_id TEXT NOT NULL REFERENCES groups(id),
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY,
    group_id TEXT NOT NULL REFERENCES groups(id),
    kind TEXT NOT NULL,
    description TEXT NOT NULL,
    amount INTEGER NOT NULL,
    paid_by INTEGER NOT NULL REFERENCES members(id),
    split_between TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

MAX_MEMBERS = 30
MAX_PAISE = 10_000_000 * 100


def create_app(database=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    database = database or os.environ.get("DATABASE_PATH", "pangu.db")

    with sqlite3.connect(database) as connection:
        connection.executescript(SCHEMA)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(database)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection:
            connection.close()

    @app.errorhandler(400)
    @app.errorhandler(404)
    def show_error(error):
        return jsonify(error=error.description), error.code

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "Send the details as JSON.")
        return data

    def clean_text(value, label, limit):
        text = value.strip() if isinstance(value, str) else ""
        if not text:
            abort(400, f"Enter {label}.")
        if len(text) > limit:
            abort(400, f"Keep {label} under {limit} characters.")
        return text

    def clean_amount(value):
        try:
            paise = Decimal(str(value).strip()) * 100
        except InvalidOperation:
            abort(400, "Enter the amount as a number, like 250 or 99.50.")
        if not paise.is_finite() or paise <= 0:
            abort(400, "The amount must be more than zero.")
        if paise > MAX_PAISE:
            abort(400, "That amount is too large.")
        if paise != paise.to_integral_value():
            abort(400, "Use at most two decimal places.")
        return int(paise)

    def clean_names(names, existing=()):
        if not isinstance(names, list):
            abort(400, "Enter the names as a list.")
        names = [clean_text(n, "a name", 30) for n in names]
        everyone = [n.casefold() for n in [*existing, *names]]
        if len(set(everyone)) != len(everyone):
            abort(400, "Two people can't have the same name.")
        if len(everyone) > MAX_MEMBERS:
            abort(400, f"A group can have up to {MAX_MEMBERS} people.")
        return names

    def load_group(group_id):
        group = db().execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
        if not group:
            abort(404, "This group doesn't exist. Check the link.")
        members = db().execute(
            "SELECT id, name FROM members WHERE group_id = ? ORDER BY id", (group_id,)
        ).fetchall()
        return group, [dict(m) for m in members]

    def add_entry(group_id, kind, description, amount, paid_by, split_between):
        db().execute(
            "INSERT INTO expenses (group_id, kind, description, amount, paid_by, split_between)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (group_id, kind, description, amount, paid_by, json.dumps(split_between)),
        )
        db().commit()

    def group_response(group_id, status=200):
        group, members = load_group(group_id)
        rows = db().execute(
            "SELECT * FROM expenses WHERE group_id = ? ORDER BY id DESC", (group_id,)
        ).fetchall()
        expenses = [
            {
                "id": r["id"],
                "kind": r["kind"],
                "description": r["description"],
                "amount": r["amount"],
                "paid_by": r["paid_by"],
                "split_between": json.loads(r["split_between"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
        balances = get_balances([m["id"] for m in members], expenses)
        for member in members:
            member["balance"] = balances[member["id"]]
        return (
            jsonify(
                id=group["id"],
                name=group["name"],
                members=members,
                expenses=expenses,
                settlements=settle(balances),
                total=sum(e["amount"] for e in expenses if e["kind"] == "expense"),
            ),
            status,
        )

    @app.get("/api/health")
    def health():
        db().execute("SELECT 1")
        return jsonify(status="ok")

    @app.post("/api/groups")
    def create_group():
        data = body()
        name = clean_text(data.get("name"), "a group name", 50)
        names = clean_names(data.get("members"))
        if len(names) < 2:
            abort(400, "Add at least two people.")
        # The link is the only key to a group, so the id must be impossible to guess.
        group_id = secrets.token_urlsafe(12)
        db().execute("INSERT INTO groups (id, name) VALUES (?, ?)", (group_id, name))
        db().executemany(
            "INSERT INTO members (group_id, name) VALUES (?, ?)", [(group_id, n) for n in names]
        )
        db().commit()
        return group_response(group_id, 201)

    @app.get("/api/groups/<group_id>")
    def get_group(group_id):
        return group_response(group_id)

    @app.post("/api/groups/<group_id>/members")
    def add_member(group_id):
        _, members = load_group(group_id)
        names = clean_names([body().get("name")], [m["name"] for m in members])
        db().execute("INSERT INTO members (group_id, name) VALUES (?, ?)", (group_id, names[0]))
        db().commit()
        return group_response(group_id, 201)

    @app.post("/api/groups/<group_id>/expenses")
    def add_expense(group_id):
        _, members = load_group(group_id)
        ids = [m["id"] for m in members]
        data = body()
        description = clean_text(data.get("description"), "what it was for", 80)
        amount = clean_amount(data.get("amount"))
        chosen = data.get("split_between")
        if data.get("paid_by") not in ids:
            abort(400, "Choose who paid.")
        if not isinstance(chosen, list) or not chosen or any(m not in ids for m in chosen):
            abort(400, "Choose who shares this expense.")
        split_between = [i for i in ids if i in chosen]
        add_entry(group_id, "expense", description, amount, data["paid_by"], split_between)
        return group_response(group_id, 201)

    @app.post("/api/groups/<group_id>/payments")
    def add_payment(group_id):
        """Paying someone back is an expense that only the receiver shares."""
        _, members = load_group(group_id)
        ids = [m["id"] for m in members]
        data = body()
        sender, receiver = data.get("from"), data.get("to")
        if sender not in ids or receiver not in ids or sender == receiver:
            abort(400, "Choose two different people.")
        add_entry(group_id, "payment", "Payment", clean_amount(data.get("amount")), sender, [receiver])
        return group_response(group_id, 201)

    @app.delete("/api/groups/<group_id>/expenses/<int:expense_id>")
    def delete_expense(group_id, expense_id):
        deleted = db().execute(
            "DELETE FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)
        )
        db().commit()
        if not deleted.rowcount:
            abort(404, "That entry was already deleted.")
        return group_response(group_id)

    return app
