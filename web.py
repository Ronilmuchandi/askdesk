import threading
import time
import uuid
from datetime import date

import streamlit as st
from langgraph.types import Command

from agent import agent
from app import history, session
from auth import login
from employees import fetch
from guard import is_attack, redact
from monitor import log, page as monitoring_page, trace
from policies import EDITORS, add_rule, connect, remove_rule

st.set_page_config(page_title="AskDesk", page_icon="💬")
state = st.session_state


@st.cache_resource
def get_lock():
    return threading.Lock()


# sign in screen
def sign_in():
    st.title("AskDesk")
    st.caption("Workplace assistant for Nova Corp (demo, all data is fake)")
    with st.form("login"):
        name = st.text_input("Username").strip().lower()
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            role = login(name, password)
            if role:
                state.update(user=name, role=role, messages=[], history=[], pending=None)
                st.rerun()
            st.error("Wrong username or password.")


# run the agent for this user only
def call_agent(payload, question, config):
    with get_lock():  # chat memory is shared in code, so one user at a time
        history[:] = state.history
        session.update(user=state.user, role=state.role)
        trace.clear()
        start = time.time()
        try:
            result = agent.invoke(payload, config)
            state.history = list(history)
        except Exception as e:
            print("agent error:", e)
            result = {"reply": "Something went wrong. Please try again."}
        finally:
            history.clear()
            session.update(user="demo_user", role="intern")
    if "__interrupt__" in result:
        prompt = result["__interrupt__"][0].value.replace(" (yes/no)", "")
        state.pending = {"prompt": prompt, "config": config, "question": question}
    else:
        state.pending = None
        reply = redact(result["reply"])
        state.messages.append(("assistant", reply))
        log(state.user, state.role, redact(question), reply,
            result.get("action", "unknown"), time.time() - start)


def send(question):
    state.messages.append(("user", question))
    if is_attack(question):
        reply = "I can't help with that request."
        state.messages.append(("assistant", reply))
        trace.clear()
        log(state.user, state.role, redact(question), reply, "guard", 0)
    else:
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        call_agent({"question": question}, question, config)


def show(text):
    return text.replace("$", "\\$").replace("\n", "  \n")


def chat_page():
    st.subheader("Chat")
    clicked = None
    if not state.messages:
        st.caption("Try one of these, or type your own.")
        examples = ["How many vacation days do I get?", "What is my leave balance?", "My laptop screen is broken"]
        for column, example in zip(st.columns(3), examples):
            if column.button(example, width="stretch"):
                clicked = example
    for who, text in state.messages:
        st.chat_message(who).markdown(show(text))

    # confirm before any action
    pending = state.pending
    if pending:
        with st.container(border=True):
            st.write(pending["prompt"])
            yes, no, _ = st.columns([1, 1, 4])
            answer = "yes" if yes.button("Confirm", type="primary") else "no" if no.button("Cancel") else None
        if answer:
            with st.spinner("Working..."):
                call_agent(Command(resume=answer), pending["question"], pending["config"])
            st.rerun()

    question = st.chat_input("Ask about leave, IT or company policies", disabled=bool(pending)) or clicked
    if question:
        with st.spinner("Thinking..."):
            send(question)
        st.rerun()


def people_page():
    st.subheader("People")
    st.caption("You only see the records your role allows.")
    rows = fetch(state.user, state.role, "all")
    search = st.text_input("Search by name").strip().lower()
    st.dataframe([r for r in rows if search in r["name"].lower()], hide_index=True, width="stretch")


def policy_page():
    st.subheader("Policy journal")
    with st.form("add", clear_on_submit=True):
        content = st.text_area("New rule").strip()
        start = st.date_input("Starts on", date.today())
        private = st.checkbox("Only HR and CEO can see this")
        if st.form_submit_button("Add rule", type="primary") and content:
            add_rule(state.user, state.role, content, "hr" if private else "all", start)
            st.success("Rule added.")

    old = st.toggle("Show removed rules")
    where = "" if old else "WHERE removed_at IS NULL"
    with connect() as db:
        rules = db.execute(f"SELECT id, content, access, created_by, created_at, removed_by "
                           f"FROM policies {where} ORDER BY id DESC").fetchall()
    for rule_id, content, access, by, at, removed_by in rules:
        with st.container(border=True):
            text, button = st.columns([5, 1])
            text.markdown(show(content))
            note = f"#{rule_id} · added by {by} on {at:%b %d, %Y}"
            note += " · private" if access == "hr" else ""
            note += f" · removed by {removed_by}" if removed_by else ""
            text.caption(note)
            if not removed_by and button.button("Remove", key=f"remove{rule_id}"):
                remove_rule(state.user, state.role, rule_id)
                st.rerun()


# execute app
if "user" not in state:
    sign_in()
else:
    pages = {"Chat": chat_page, "People": people_page}
    if state.role in EDITORS:
        pages["Policies"] = policy_page
        pages["Monitoring"] = monitoring_page
    with st.sidebar:
        st.title("AskDesk")
        st.caption(f"{state.user.title()} · {state.role}")
        st.caption("Chats are logged for quality checks.")
        page = st.radio("Menu", list(pages), label_visibility="collapsed")
        if st.button("Sign out"):
            state.clear()
            st.rerun()
    pages[page]()
