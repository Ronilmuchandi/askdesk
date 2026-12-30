# AskDesk: An Agentic AI Workflow Assistant

A workplace assistant that answers HR and IT questions from company documents.
Built for a made-up company, Nova Corp. All data is fake.

**Status: in progress.** RAG chat and agent actions work today. Login and roles are next.

## About this project
Employees waste time searching policy files, and a plain chatbot makes up answers.
AskDesk answers from company documents and keeps restricted files away from the model.
This is a personal project, at prototype stage.

## What I'm practicing
- Grounding an AI model in real documents (RAG)
- Controlling who can see what data
- Handling model failures with backups
- Next: MCP, login, safety and deployment

## Prototype vs production
| Area | Prototype today | To scale in production |
|---|---|---|
| Documents | 3 small files, loaded by hand | Automatic updates when files change |
| Database | Postgres in local Docker | Managed database with backups and indexes |
| Access | Only public files are searched | Company login with roles |
| Quality | 10-question test, run by hand | Automated evaluation on every change |
| Reliability | Backup models | Rate limits, retries and alerts |
| Cost | Free tier | Caching and model routing |
| Actions | Saved in a local table | Real HR and ticket systems |
| Actions | Saved in a local table | Real HR and ticket systems |
| App | Terminal chat | API and web app in containers |

## How it works

```mermaid
flowchart LR
    A[Question] --> B[Embed question]
    B --> C[(pgvector search)]
    C --> D[Gemini answers from matches]
    D --> E[Answer with source]
```

## Features
- Applies leave and raises IT tickets (mock), after you confirm
- Applies leave and raises IT tickets (mock), after you confirm
- Answers from company documents and names the source file
- Restricted files are filtered out before the model sees them
- Remembers the chat during a session
- Switches to a backup model if one fails

## Tech
Python, LangGraph, Gemini API, PostgreSQL with pgvector, Docker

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
python agent.py
```

## Roadmap
- [x] LLM API with backup models
- [x] System prompt
- [x] RAG with pgvector
- [x] Evaluation test set (10/10, run: python eval.py)
- [x] Agent actions with LangGraph
- [ ] Tools through MCP
- [ ] Login and role-based access
- [ ] Guardrails and injection classifier
- [ ] Caching and model routing
- [ ] Tracing and monitoring
- [ ] API, web screen, CI/CD and cloud deployment
