import os
from dotenv import load_dotenv
from google import genai
from google.genai import errors
import psycopg

from monitor import trace
from optimize import cache_key, get_cached, route, save_cached

# load key and rules
load_dotenv()
client = genai.Client(http_options={"timeout": 30000})
RULES = open("prompts/system.txt").read()
MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]

history = []
session = {"user": "demo_user", "role": "intern"}
ACCESS = {"intern": ["all"], "manager": ["all"], "hr": ["all", "hr"], "ceo": ["all", "hr"]}


# find matching policy lines (public only for now)
def search(question):
    result = client.models.embed_content(
        model="gemini-embedding-2",
        contents=f"task: search result | query: {question}",
        config={"output_dimensionality": 768},
    )
    vector = str(result.embeddings[0].values)
    with psycopg.connect(os.environ["DB_URL"]) as db:
        rows = db.execute(
            "SELECT source, content FROM policies WHERE access = ANY(%s) AND removed_at IS NULL AND starts_on <= CURRENT_DATE ORDER BY embedding <=> %s::vector LIMIT 5",
            (ACCESS[session["role"]], vector),
        ).fetchall()
    trace["sources"] = "; ".join(source for source, _ in rows)
    return "\n".join(f"[{source}] {content}" for source, content in rows)


def ask(question, followup=True):
    # only follow-ups need the earlier chat
    previous = history[-2]["parts"][0]["text"] if followup and history else ""
    context = search(f"{previous} {question}".strip())
    prompt = {"role": "user", "parts": [{"text": f"CONTEXT:\n{context}\n\nQUESTION: {question}"}]}

    # reuse a saved answer for a standalone question
    key = None if followup else cache_key(RULES, context, question)
    saved = get_cached(key) if key else None
    if saved:
        trace.update(model="cache", tokens=0)
        history.append({"role": "user", "parts": [{"text": question}]})
        history.append({"role": "model", "parts": [{"text": saved}]})
        return saved

    for model in route(question, MODELS):
        try:
            response = client.models.generate_content(
                model=model,
                contents=history + [prompt] if followup else [prompt],
                config={"system_instruction": RULES},
            )
            trace["model"] = model
            trace["tokens"] = getattr(getattr(response, "usage_metadata", None), "total_token_count", None)
            history.append({"role": "user", "parts": [{"text": question}]})
            history.append({"role": "model", "parts": [{"text": response.text}]})
            if key and response.text:
                save_cached(key, response.text)
            return response.text
        except errors.APIError as e:
            trace["failed"] = trace.get("failed", 0) + 1
            print(f"{model} failed ({e.code}), trying next one")
    return "All models are busy. Try again in a bit."


# execute model
if __name__ == "__main__":
    while True:
        q = input("You: ")
        if q == "exit":
            break
        print("AskDesk:", ask(q))
