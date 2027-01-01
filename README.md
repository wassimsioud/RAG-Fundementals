# 📦 Delivery Assistant: from RAG to Agentic RAG

This repository contains two versions of the same assistant:

1. **Classic RAG** (`app.py`): answers from PDF documents only. Described first.
2. **Agentic RAG** (`agent_app.py`): an orchestrator and three specialised agents that combine the documents, an SQL database and web search. See [Agentic RAG](#agentic-rag).

## Classic RAG

A small Retrieval-Augmented Generation (RAG) app that answers questions about parcel delivery using only a set of PDF documents. Answers cite the source file and page. When the documents don't cover a question, the app says so instead of guessing.

Each step of the pipeline lives in its own short script, with no RAG framework hiding the details.

## How it works

```text
Indexing (once)
  PDFs -> extract and clean text -> split into chunks -> embed -> store in ChromaDB

Answering (each question)
  question -> embed -> find the top-k chunks -> check the best score -> LLM -> answer + sources
```

1. **Prepare:** text is extracted page by page and split into chunks of up to 1,000 characters, with up to 150 characters of overlap. Each chunk keeps its file name and page number.
2. **Index:** chunks are embedded locally with `intfloat/multilingual-e5-small` and stored in ChromaDB using cosine distance.
3. **Retrieve:** the question is embedded with the same model, and the closest chunks are returned (5 by default).
4. **Answer:** the chunks and the question go to `openai/gpt-oss-120b` on Groq, which is told to use only those passages and cite them.

Two checks limit made-up answers:

- If the best similarity score is below `0.78`, the LLM is not called at all.
- If the LLM finds that the passages don't answer the question, the app reports that there is not enough information.

## Setup

You need Python (developed with 3.13) and a [Groq API key](https://console.groq.com/keys).

```bash
git clone -b agentic-rag https://github.com/wassimsioud/RAG-Fundementals.git
cd RAG-Fundementals
python -m venv .venv
```

Activate the environment:

```bash
.venv\Scripts\activate         # Windows
source .venv/bin/activate      # macOS / Linux
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your key:

```text
GROQ_API_KEY=your_groq_api_key_here
```

Build the index. The first run downloads the embedding model:

```bash
python build_index.py
```

The SQL database is already in the repository. To create it again (same data every time):

```bash
python database/create_db.py
```

## Usage

Start one of the web apps:

```bash
streamlit run agent_app.py    # Agentic RAG
streamlit run app.py          # classic RAG
```

In the classic app, the sidebar lets you change the number of retrieved passages, show those passages with their scores, and clear the history. Each question is independent there; the agentic app remembers the conversation.

You can also use the terminal:

```bash
python -m agentic.graph    # talk to the agents and see their steps
python answer.py    # ask a question and get an answer with sources
python search.py    # see the retrieved passages only, without the LLM
```

## Agentic RAG

```mermaid
flowchart TD
    U([User]) --> G[Guard]
    G -->|blocked| F[Finish]
    G --> O[Orchestrator]
    O <--> D[Documents agent] --> DT[(PDF index)]
    O <--> S[SQL agent] --> ST[(SQLite, read-only)]
    O <-->|tasks and reports with sources| W[Web agent] --> WT[(Web search)]
    O <-->|answer / correction| R[Reflection]
    R -->|accepted| F
    F --> A([Answer, sources, trace])
```

- **Orchestrator:** the LLM chooses which agents to use, gives them tasks (in parallel when possible), and can delegate again when one result depends on another.
- **Specialised agents:** each one is a small LangGraph loop. It calls its tool, reads the results, and tries a different query or corrects its SQL if they are not good enough.
- **Reflection:** a second model compares the answer with the evidence. It can ask for one correction, and the user sees a warning if a doubt remains.
- **Memory:** the last 4 questions of the conversation are given to the orchestrator. Memory is lost when the app stops.
- **Guardrails:** prompt-injection detection, question length limit, refusal of off-topic requests, read-only SQL (read-only file, allowed operations only, 3 s timeout, 30 rows), and removal of sources that don't exist.
- **Limits:** 3 delegations per question, 3 searches per agent, 1 correction.
- **Trace:** every action, observation, source, token count and duration is recorded and shown in the app.

| Role | Model on Groq |
| --- | --- |
| Orchestrator | `openai/gpt-oss-120b` (same as the classic RAG) |
| Documents agent, reflection | `openai/gpt-oss-20b` |
| SQL and Web agents | `qwen/qwen3.8-27b` |
| Injection detection | `meta-llama/llama-prompt-guard-2-86m` |

The models can be changed with environment variables: see `agentic/llm.py`.

### Database

`database/deliveries.db` holds fictional data in three related tables:

```mermaid
erDiagram
    customers ||--o{ shipments : sends
    shipments ||--o| claims : has
```

### Tests and evaluation

```bash
python -m pytest              # offline tests: no quota used
python -m evaluation.run      # asks the evaluation questions (uses Groq quota)
python -m evaluation.report   # builds the tables and charts in results/
```

`evaluation.run` saves each finished question. If the Groq limit stops it, run it again later to continue. The results are in [results/summary.md](results/summary.md) and the analysis, in French, is in [rapport.md](rapport.md) ([PDF](rapport.pdf)).

## Project structure

| File | Purpose |
| --- | --- |
| `count_pages.py` | Checks how many pages and characters can be read from each PDF |
| `prepare.py` | Extracts, cleans and chunks the text |
| `build_index.py` | Embeds the chunks and rebuilds the ChromaDB index |
| `search.py` | Finds the chunks closest to a question |
| `answer.py` | Applies the score threshold, calls the LLM and collects the cited sources |
| `app.py` | Streamlit chat interface of the classic RAG |
| `agentic/tools.py` | The three tools: documents, SQL and web |
| `agentic/agents.py` | The three specialised agents |
| `agentic/graph.py` | Orchestrator, guardrails, reflection and memory |
| `agentic/llm.py` | LLM calls, retries and token counts |
| `agent_app.py` | Streamlit chat interface of the Agentic RAG |
| `database/` | SQL schema, data script and database |
| `tests/` | Offline tests |
| `evaluation/` | Questions, runner and charts |
| `results/` | Results of the evaluation |

## Documents

The `data/` folder contains 4 PDFs (40 pages, 155 chunks):

| File | Content |
| --- | --- |
| `dhl_terms.pdf` | DHL Express Terms and Conditions of Carriage |
| `eu_parcel_regulation.pdf` | Regulation (EU) 2018/644 on cross-border parcel delivery services |
| `ftc_business_guide.pdf` | FTC business guide to the Mail, Internet, or Telephone Order Merchandise Rule |
| `ftc_prompt_delivery.pdf` | FTC business alert on prompt delivery rules |

These documents belong to their respective publishers. To use your own, replace the PDFs in `data/` and run `python build_index.py` again. You may also need to adjust `MIN_SCORE` in `answer.py`.

## Limitations

- Scanned PDFs without a text layer are not supported, because there is no OCR.
- Chunks never span two pages, so an answer split across a page break may be harder to find.
- Questions and retrieved passages are sent to Groq. Embedding and document search run locally. The Web agent also sends its queries to a search engine.
- Web answers rely on search result excerpts, not on full pages.
- Groq's free limits can slow down the agentic version, which makes several LLM calls per question.
- This is a learning project, not legal advice.
