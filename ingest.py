import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
import psycopg

load_dotenv()
client = genai.Client()


def embed(text):
    result = client.models.embed_content(
        model="gemini-embedding-2",
        contents=text,
        config={"output_dimensionality": 768},
    )
    return str(result.embeddings[0].values)


with psycopg.connect(os.environ["DB_URL"]) as db:
    # fresh table
    db.execute("DROP TABLE IF EXISTS chunks")
    db.execute("""CREATE TABLE chunks (
        id serial PRIMARY KEY, source text, access text,
        content text, embedding vector(768))""")

    # split, embed and save
    for path in Path("docs").glob("*.md"):
        access = "hr" if path.stem == "salary_bands" else "all"
        title, *lines = path.read_text().strip().splitlines()
        for line in lines:
            text = f"{title.strip('# ')}: {line}"
            db.execute(
                "INSERT INTO chunks (source, access, content, embedding) VALUES (%s, %s, %s, %s::vector)",
                (path.name, access, text, embed(f"title: {path.stem} | text: {text}")),
            )

    # test search (public files only)
    q = embed("task: search result | query: how many vacation days do I get?")
    rows = db.execute(
        "SELECT source, content FROM chunks WHERE access = 'all' ORDER BY embedding <=> %s::vector LIMIT 3",
        (q,),
    ).fetchall()
    for row in rows:
        print(row)
