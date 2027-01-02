import json
import os
import uuid
from datetime import date, timedelta
from getpass import getpass
from typing import TypedDict

import psycopg
from google.genai import errors
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app import MODELS, ask, client, history, session
from auth import login
from employees import records
from guard import is_attack, redact

# action tables
with psycopg.connect(os.environ["DB_URL"]) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS leave_requests (
        id serial PRIMARY KEY, employee text, day date, UNIQUE (employee, day))""")
    db.execute("""CREATE TABLE IF NOT EXISTS tickets (
        id serial PRIMARY KEY, employee text, issue text)""")


class State(TypedDict, total=False):
    question: str
    action: str
    day: str
    days: int
    issue: str
    person: str
    field: str
    followup: bool
    reply: str


# pick what to do
def decide(state):
    prompt = f"""Today is {date.today():%A, %Y-%m-%d}.
Return JSON with keys action, day, days, issue, person, field, followup.
followup is false only if the question makes full sense without the recent chat, otherwise true.
action is "leave" only if the user asks to apply for or book time off, or gives a date after being asked for one,
"ticket" only if the user reports an IT problem or asks for an IT ticket,
"records" only if the user asks for the stored data of themselves, their team or a named person
(salary, rating, leave left, reporting manager, joining date, band). Company-wide rules are "answer".
person is "me", "team", or the person's first name. field is one of salary, rating, leave,
manager, joining, band, all.
otherwise "answer" (including questions about policy).
day is the first day off as YYYY-MM-DD, or "" if no date was given. days is the number of days off (1 if not said).
issue is a short description for a ticket.
Recent chat: {[h["parts"][0]["text"] for h in history[-4:]]}
User: {state["question"]}"""
    for model in MODELS:
        try:
            r = client.models.generate_content(
                model=model, contents=prompt,
                config={"response_mime_type": "application/json"})
            data = json.loads(r.text)
            if data.get("action") in ("answer", "leave", "ticket", "records"):
                return {"action": data["action"], "day": data.get("day") or "",
                        "issue": data.get("issue") or state["question"],
                        "days": data.get("days") or 1, "person": data.get("person") or "me", "field": data.get("field") or "all",
                        "followup": data.get("followup") is not False}
        except (errors.APIError, json.JSONDecodeError) as e:
            print(f"{model} failed, trying next one")
    return {"action": "answer"}


# answer from documents
def answer(state):
    return {"reply": ask(state["question"], state.get("followup", True))}


def remember(question, reply):
    history.append({"role": "user", "parts": [{"text": question}]})
    history.append({"role": "model", "parts": [{"text": reply}]})
    return {"reply": reply}


# apply leave (asks first)
def leave(state):
    try:
        day = date.fromisoformat(state["day"])
        count = int(state.get("days", 1))
    except ValueError:
        return remember(state["question"], "Which date do you want off?")
    if day < date.today():
        return remember(state["question"], "That date is in the past. Which date do you want?")
    if not 1 <= count <= 10:
        return remember(state["question"], "I can apply 1 to 10 days at a time.")

    # working days only
    days = []
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)

    names = ", ".join(f"{d:%a %b %d %Y}" for d in days)
    if interrupt(f"Apply leave for {names}? (yes/no)") != "yes":
        return remember(state["question"], "Okay, cancelled.")
    with psycopg.connect(os.environ["DB_URL"]) as db:
        saved = sum(bool(db.execute(
            "INSERT INTO leave_requests (employee, day) VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING RETURNING id", (session["user"], d)).fetchone()) for d in days)
    reply = f"Leave saved for {saved} day(s)." if saved else "You already have leave on those days."
    return remember(state["question"], reply)


# raise IT ticket (asks first)
def ticket(state):
    if interrupt(f"Raise an IT ticket: '{state['issue']}'? (yes/no)") != "yes":
        return remember(state["question"], "Okay, cancelled.")
    with psycopg.connect(os.environ["DB_URL"]) as db:
        row = db.execute(
            "INSERT INTO tickets (employee, issue) VALUES (%s, %s) RETURNING id",
            (session["user"], state["issue"])).fetchone()
    return remember(state["question"], f"IT ticket #{row[0]} created.")


# show employee data (not added to chat memory)
def show_records(state):
    remember(state["question"], "(showed an employee record)")
    return {"reply": records(session["user"], session["role"], state["person"], state["field"])}


# build the agent
graph = StateGraph(State)
graph.add_node("decide", decide)
graph.add_node("answer", answer)
graph.add_node("leave", leave)
graph.add_node("ticket", ticket)
graph.add_node("records", show_records)
graph.add_edge(START, "decide")
graph.add_conditional_edges("decide", lambda s: s["action"], ["answer", "leave", "ticket", "records"])
for node in ("answer", "leave", "ticket", "records"):
    graph.add_edge(node, END)
agent = graph.compile(checkpointer=InMemorySaver())


def run(question):
    if is_attack(question):
        return "I can't help with that request."
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = agent.invoke({"question": question}, config)
    if "__interrupt__" in result:
        choice = input(f"AskDesk: {result['__interrupt__'][0].value} ").strip().lower()
        result = agent.invoke(Command(resume="yes" if choice in ("y", "yes") else "no"), config)
    return redact(result["reply"])


# execute agent
if __name__ == "__main__":
    name = input("Username: ").strip().lower()
    role = login(name, getpass("Password: "))
    if not role:
        raise SystemExit("Wrong username or password.")
    session.update(user=name, role=role)
    print(f"Logged in as {name} ({role})")
    while True:
        q = input("You: ")
        if q == "exit":
            break
        print("AskDesk:", run(q))
