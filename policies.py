import os
from datetime import date
from getpass import getpass
from pathlib import Path

import psycopg

from app import client
from auth import login

EDITORS = ("hr", "ceo")


def embed(text):
    result = client.models.embed_content(
        model="gemini-embedding-2", contents=text,
        config={"output_dimensionality": 768})
    return str(result.embeddings[0].values)


def connect():
    return psycopg.connect(os.environ["DB_URL"])


# create the journal and load the starting rules once
def setup():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS policies (
            id serial PRIMARY KEY, source text, access text, content text,
            starts_on date DEFAULT CURRENT_DATE,
            created_by text, created_at timestamptz DEFAULT now(),
            removed_by text, removed_at timestamptz,
            embedding vector(768))""")
        if db.execute("SELECT count(*) FROM policies").fetchone()[0]:
            print("Journal already has rules.")
            return
        for path in Path("docs").glob("*.md"):
            access = "hr" if path.stem == "salary_bands" else "all"
            title, *lines = path.read_text().strip().splitlines()
            for line in lines:
                text = f"{title.strip('# ')}: {line}"
                db.execute(
                    "INSERT INTO policies (source, access, content, created_by, embedding) "
                    "VALUES (%s, %s, %s, 'system', %s::vector)",
                    (path.name, access, text, embed(f"title: {path.stem} | text: {text}")))
    print("Starting rules loaded.")


def check(role):
    if role not in EDITORS:
        raise PermissionError("Only HR and CEO can change rules.")


# add a new rule
def add_rule(user, role, content, access="all", starts_on=None):
    check(role)
    with connect() as db:
        rule_id = db.execute(
            "INSERT INTO policies (access, content, starts_on, created_by, embedding) "
            "VALUES (%s, %s, %s, %s, %s::vector) RETURNING id",
            (access, content, starts_on or date.today(), user,
             embed(f"title: policy | text: {content}"))).fetchone()[0]
        db.execute("UPDATE policies SET source = %s WHERE id = %s",
                   (f"policy #{rule_id}, added by {user} on {date.today()}", rule_id))
    return rule_id


# remove a rule (kept in history, never erased)
def remove_rule(user, role, rule_id):
    check(role)
    with connect() as db:
        row = db.execute(
            "UPDATE policies SET removed_by = %s, removed_at = now() "
            "WHERE id = %s AND removed_at IS NULL RETURNING id", (user, rule_id)).fetchone()
    return bool(row)


def show(history=False):
    where = "" if history else "WHERE removed_at IS NULL"
    with connect() as db:
        rows = db.execute(
            f"SELECT id, access, starts_on, created_by, created_at, removed_by, removed_at, content "
            f"FROM policies {where} ORDER BY id").fetchall()
    for rule_id, access, starts, by, at, removed_by, removed_at, content in rows:
        print(f"#{rule_id} [{access}] {content}")
        print(f"     added by {by} on {at:%Y-%m-%d %H:%M}, starts {starts}")
        if removed_at:
            print(f"     REMOVED by {removed_by} on {removed_at:%Y-%m-%d %H:%M}")


# find rules that may clash with a new one
def similar(content):
    with connect() as db:
        return db.execute(
            "SELECT id, content FROM policies WHERE removed_at IS NULL "
            "ORDER BY embedding <=> %s::vector LIMIT 3",
            (embed(f"task: search result | query: {content}"),)).fetchall()


# policy editor
def main():
    user = input("Username: ").strip().lower()
    role = login(user, getpass("Password: "))
    if role not in EDITORS:
        raise SystemExit("Only HR and CEO can open the policy editor.")
    while True:
        choice = input("\nadd / remove / list / history / exit: ").strip().lower()
        if choice == "exit":
            break
        if choice in ("list", "history"):
            show(history=choice == "history")
        elif choice == "add":
            content = input("New rule: ").strip()
            if not content:
                continue
            print("Closest existing rules:")
            for rule_id, old in similar(content):
                print(f"  #{rule_id} {old}")
            access = "hr" if input("Private to HR and CEO? (y/n): ").strip().lower() == "y" else "all"
            start = input("Start date YYYY-MM-DD (Enter = today): ").strip()
            try:
                starts_on = date.fromisoformat(start) if start else None
            except ValueError:
                print("Wrong date format, rule not saved.")
                continue
            print(f"Saved as #{add_rule(user, role, content, access, starts_on)}.")
            old_id = input("Number of an old rule this replaces (Enter = none): ").strip().lstrip("#")
            if old_id.isdigit():
                print("Removed." if remove_rule(user, role, int(old_id)) else "No such rule.")
        elif choice == "remove":
            rule_id = input("Rule number: ").strip().lstrip("#")
            ok = rule_id.isdigit() and remove_rule(user, role, int(rule_id))
            print("Removed." if ok else "No such rule.")


# open editor
if __name__ == "__main__":
    main()
