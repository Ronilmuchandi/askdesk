import hashlib
import json
import os

import psycopg

HARD_WORDS = ("compare", "difference", "why", "explain", "summar", "all ", "versus", " vs ")


# pick which model to try first
def route(question, models):
    text = question.lower()
    hard = len(text.split()) > 25 or any(word in text for word in HARD_WORDS)
    first = models[1] if hard else models[0]
    return [first] + [m for m in models if m != first]


# same rules + same allowed documents + same question = same key
def cache_key(rules, context, question):
    clean = " ".join(question.lower().split()).rstrip("?.! ")
    return hashlib.sha256(json.dumps([rules, sorted(context.split("\n")), clean]).encode()).hexdigest()


def connect():
    db = psycopg.connect(os.environ["DB_URL"])
    db.execute("CREATE TABLE IF NOT EXISTS cache (key text PRIMARY KEY, answer text, at timestamptz DEFAULT now())")
    return db


# saved answers last one day
def get_cached(key):
    try:
        with connect() as db:
            row = db.execute("SELECT answer FROM cache WHERE key = %s AND at > now() - interval '1 day'",
                             (key,)).fetchone()
        return row[0] if row else None
    except psycopg.Error as e:
        print("cache read failed:", e)


def save_cached(key, answer):
    try:
        with connect() as db:
            db.execute("INSERT INTO cache (key, answer) VALUES (%s, %s) "
                       "ON CONFLICT (key) DO UPDATE SET answer = EXCLUDED.answer, at = now()", (key, answer))
    except psycopg.Error as e:
        print("cache save failed:", e)
