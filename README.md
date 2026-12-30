# AskDesk: An Agentic AI Workflow Assistant

A workplace assistant that answers HR and IT questions from company documents.
Built for a made-up company, Nova Corp. All data is fake.

**Status: in progress.** RAG chat works today. Agent actions are next.

## How it works

```mermaid
flowchart LR
    A[Question] --> B[Embed question]
    B --> C[(pgvector search)]
    C --> D[Gemini answers from matches]
    D --> E[Answer with source]
```

## Features
- Answers from company documents and names the source file
- Restricted files are filtered out before the model sees them
- Remembers the chat during a session
- Switches to a backup model if one fails

## Tech
Python, Gemini API, PostgreSQL with pgvector, Docker

## Run it
Needs Python 3.11, Docker and a Gemini API key.

```bash
git clone https://github.com/Ronilmuchandi/askdesk.git
cd askdesk
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your key
docker run -d --name askdesk-db -e POSTGRES_PASSWORD=devpass -e POSTGRES_DB=askdesk -p 127.0.0.1:5433:5432 pgvector/pgvector:pg17
sleep 10
docker exec askdesk-db psql -U postgres -d askdesk -c "CREATE EXTENSION IF NOT EXISTS vector;"
python ingest.py
python app.py
```

## Roadmap
- [x] LLM API with backup models
- [x] System prompt
- [x] RAG with pgvector
- [ ] Evaluation test set
- [ ] Agent tools (LangGraph and MCP)
- [ ] Login and role-based access
- [ ] Guardrails and injection classifier
- [ ] Caching and model routing
- [ ] Tracing and monitoring
- [ ] API, web screen, CI/CD and cloud deployment
