import os

import psycopg

# filled in while one question is being handled
trace = {}
COLUMNS = ["at", "username", "role", "question", "answer", "action", "status",
           "sources", "model", "failed_models", "seconds", "tokens"]


def connect():
    db = psycopg.connect(os.environ["DB_URL"])
    db.execute("""CREATE TABLE IF NOT EXISTS logs (
        id serial PRIMARY KEY, at timestamptz DEFAULT now(), username text, role text,
        question text, answer text, action text, status text, sources text,
        model text, failed_models int, seconds real, tokens int)""")
    return db


def status_of(reply):
    text = reply.lower().replace("’", "'")
    if "something went wrong" in text or "models are busy" in text:
        return "error"
    if "can't help with that" in text:
        return "blocked"
    if "don't have" in text:
        return "no answer"
    return "cancelled" if "cancelled" in text else "ok"


# save one question (a logging problem never breaks the chat)
def log(user, role, question, reply, action, seconds):
    status = status_of(reply)
    if action == "records":
        reply = "(employee record, not stored)"
    try:
        with connect() as db:
            db.execute(
                f"INSERT INTO logs ({','.join(COLUMNS[1:])}) VALUES ({','.join(['%s'] * 11)})",
                (user, role, question, reply, action, status, trace.get("sources"),
                 trace.get("model"), trace.get("failed", 0), seconds, trace.get("tokens")))
    except psycopg.Error as e:
        print("could not save log:", e)


# dashboard page
def page():
    import pandas as pd
    import streamlit as st

    st.subheader("Monitoring")
    with connect() as db:
        rows = db.execute(f"SELECT {','.join(COLUMNS)} FROM logs ORDER BY id DESC LIMIT 500").fetchall()
    if not rows:
        st.info("No questions logged yet.")
        return
    data = pd.DataFrame(rows, columns=COLUMNS)

    counts = data["status"].value_counts()
    cards = st.columns(6)
    cards[0].metric("Questions", len(data))
    cards[1].metric("No answer", int(counts.get("no answer", 0)))
    cards[2].metric("Blocked", int(counts.get("blocked", 0)))
    cards[3].metric("Errors", int(counts.get("error", 0)))
    cards[5].metric("From cache", int((data["model"] == "cache").sum()))
    cards[4].metric("Typical time", f"{data['seconds'].median():.1f}s")

    st.caption("Questions by type")
    counts_by_type = data["action"].value_counts().rename_axis("type").reset_index(name="questions")
    st.bar_chart(counts_by_type, x="type", y="questions", color="#3d5a80", horizontal=True, height=200)

    st.caption("Recent questions")
    status = st.selectbox("Show", ["all"] + sorted(data["status"].unique()))
    shown = data if status == "all" else data[data["status"] == status]
    st.dataframe(shown, hide_index=True, width="stretch")
    st.download_button("Download CSV", shown.to_csv(index=False), "askdesk_logs.csv", "text/csv")
