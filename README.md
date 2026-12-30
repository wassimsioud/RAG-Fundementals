# 📦 Delivery Assistant: RAG Fundamentals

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
git clone https://github.com/wassimsioud/RAG-Fundementals.git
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

## Usage

Start the web app:

```bash
streamlit run app.py
```

The sidebar lets you change the number of retrieved passages, show those passages with their scores, and clear the history. Each question is independent: the app does not use earlier questions as context.

You can also use the terminal:

```bash
python answer.py    # ask a question and get an answer with sources
python search.py    # see the retrieved passages only, without the LLM
```

## Project structure

| File | Purpose |
| --- | --- |
| `count_pages.py` | Checks how many pages and characters can be read from each PDF |
| `prepare.py` | Extracts, cleans and chunks the text |
| `build_index.py` | Embeds the chunks and rebuilds the ChromaDB index |
| `search.py` | Finds the chunks closest to a question |
| `answer.py` | Applies the score threshold, calls the LLM and collects the cited sources |
| `app.py` | Streamlit chat interface |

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
- Questions and retrieved passages are sent to Groq. Embedding and search run locally.
- This is a learning project, not legal advice.
