# AskDesk: An Agentic AI Workflow Assistant

A workplace assistant that answers HR and IT questions from company documents.
Built for a made-up company, Nova Corp.

**Status: in progress.** RAG chat, agent actions and role-based access work today.

## About this project
Employees waste time searching policy files, and a plain chatbot makes up answers.
AskDesk answers from company documents and keeps restricted files away from the model.
This is a personal project, at prototype stage.

## What I'm practicing
- Grounding an AI model in real documents (RAG)
- Controlling who can see what data
- Handling model failures with backups
- Next: MCP, caching, monitoring and deployment

## Prototype vs production
| Area | Prototype today | To scale in production |
|---|---|---|
| Documents | 3 small files, loaded by hand | Automatic updates when files change |
| Database | Postgres in local Docker | Managed database with backups and indexes |
| Access | Demo accounts with roles | Company single sign-on (OAuth) |
| Quality | 23 tests, run by hand | Automated evaluation on every change |
| Reliability | Backup models | Rate limits, retries and alerts |
| Cost | Free tier | Caching and model routing |
| Actions | Saved in a local table | Real HR and ticket systems |
| App | Local web screen (Streamlit) | API and web app in containers |

## How it works

```mermaid
flowchart LR
    A[Question] --> B[Embed question]
    B --> C[(pgvector search)]
    C --> D[Gemini answers from matches]
    D --> E[Answer with source]
```

## Prompt injection guard
Fine-tuned multilingual DistilBERT on the public deepset/prompt-injections dataset.
Tested on 116 examples it did not train on:

| Model | Attack precision | Attack recall | Accuracy |
|---|---|---|---|
| Baseline (TF-IDF + logistic regression) | 0.958 | 0.767 | 0.862 |
| Fine-tuned DistilBERT | 1.000 | 0.967 | 0.983 |

It missed 2 of 60 attacks in this single run (results can vary), so role filtering still protects the data.

## Employee records (all fake)
30 made-up employees in `data/employees.csv`. Load them with `python employees.py`.

| Who | Can see |
|---|---|
| Employee | Own record |
| Manager | Own record and direct reports |
| HR and CEO | Everyone |

The database returns only allowed rows, and code writes the reply, so salaries and ratings are not sent to the AI model.

## Features
- Applies leave and raises IT tickets (mock), after you confirm
- Answers from company documents and names the source file
- Login with roles: only HR and CEO can see salary bands
- Blocks trick prompts and hides emails, phone numbers and SSNs in answers
- Restricted files are filtered out before the model sees them
- Remembers the chat during a session
- Switches to a backup model if one fails

## Tech
Python, PyTorch, Transformers, LangGraph, Gemini API, PostgreSQL with pgvector, Docker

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
python auth.py   # create demo users
python employees.py
python train_guard.py   # trains the guard model
streamlit run web.py   # or python agent.py for terminal
```

## Run with Docker
Train the guard first (`python train_guard.py`), then:

    docker compose build
    docker compose run --rm app python auth.py
    docker compose run --rm app python employees.py
    docker compose run --rm app python ingest.py
    docker compose up

## Roadmap
- [x] LLM API with backup models
- [x] System prompt
- [x] RAG with pgvector
- [x] Evaluation test set (23/23, run: python eval.py)
- [x] Agent actions with LangGraph
- [ ] Tools through MCP
- [x] Login and role-based access (demo accounts)
- [x] Guardrails and injection classifier
- [ ] Caching and model routing
- [ ] Tracing and monitoring
- [x] Web screen (Streamlit)
- [x] Docker image and CI/CD with GitHub Actions
- [ ] API and cloud deployment
