# Customer Support Assistant

Customer Support Assistant is an exam MVP that uses a local LLM and retrieval-augmented generation to draft grounded customer-support replies. Its fictional Markdown knowledge base contains exact product limits, refund conditions, security procedures, and troubleshooting steps that a base model cannot reliably know.

The support agent enters a ticket, reviews the retrieved evidence, and receives a draft with source citations. The application never sends a message or changes customer data.

## Why RAG is meaningful

A general model can write a polite support reply, but it cannot know the fictional product's specific rules, such as the 7-day annual-renewal refund window, 15-minute password-reset expiry, or 7-day workspace recovery period. RAG supplies those facts at answer time and exposes the retrieved evidence for human review.

The optional no-RAG comparison uses the same local model without product documentation. It helps demonstrate differences in project-specific accuracy, unsupported promises, and citations.

## Architecture

1. Markdown documents are split by headings and long sections are divided into overlapping chunks.
2. Ollama creates a local embedding for each chunk.
3. `scripts/build_index.py` normalises the embeddings and saves them with chunk metadata in `data/index.json`.
4. The app embeds a customer ticket and computes cosine similarity against the stored vectors.
5. Chunks must pass both an absolute similarity threshold and a maximum score gap from the best match. This reduces distracting evidence that is only weakly related.
6. The selected chunks, current date, timezone, and customer ticket are inserted into the 4T prompt.
7. A local Ollama chat model drafts the response and cites the supplied chunks.
8. A lightweight quality check flags claims that verification or another action was completed, and flags expiry conclusions based only on relative dates.
9. When a check fails, the same local model receives the failed draft and exact warning for one automatic correction pass. Any remaining warning stays visible for human review.

## Prerequisites

- Python 3.12
- [Ollama](https://ollama.com/download)
- Git, or a downloaded copy of this repository

The default setup uses `llama3.2:3b` for chat and `nomic-embed-text` for embeddings. Both run locally through Ollama.

## Setup guide

### 1. Get the project

Clone the repository and enter its directory:

```bash
git clone https://github.com/PaulSebastianKrus/LLM-Exam-Customer-Support-Assistant.git
cd LLM-Exam-Customer-Support-Assistant
```

If the project was downloaded as a ZIP file, extract it and open a terminal in the extracted directory instead.

### 2. Create the Python environment

On macOS or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The dependencies are listed in `requirements.txt`. Activate the virtual environment again whenever opening a new terminal.

### 3. Configure the application

The copied `.env` file contains a runnable local configuration:

```dotenv
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=llama3.2:3b
OLLAMA_EMBED_MODEL=nomic-embed-text
RAG_TOP_K=4
RAG_MIN_SCORE=0.30
RAG_MAX_SCORE_GAP=0.02
ENABLE_NO_RAG_COMPARISON=false
APP_TIMEZONE=Europe/Copenhagen
```

The three `RAG_` values control how many chunks are considered and how weak matches are removed. Keep the supplied values for the reproducible demonstration. Set `ENABLE_NO_RAG_COMPARISON=true` only when demonstrating the same ticket without retrieved documentation. Restart Streamlit after changing `.env`.

### 4. Install and start the local models

Make sure the Ollama application is running. If it is not running as a background application, start its server in a separate terminal:

```bash
ollama serve
```

Then pull the models named in `.env`:

```bash
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

### 5. Load the RAG material

The included source material is stored as Markdown files in `knowledge_base/`. With Ollama running and the Python environment active, create the local vector index:

```bash
python scripts/build_index.py
```

This embeds the documents and creates `data/index.json`. The generated index is intentionally excluded from Git because it can be reproduced locally. Rebuild it after changing a knowledge-base file or the embedding model. New RAG material should be added as a Markdown file with descriptive headings before rebuilding.

### 6. Start the application

```bash
python -m streamlit run app.py
```

Open the local URL printed in the terminal, normally `http://localhost:8501`.

### 7. Test the project

Run the automated tests from the project directory:

```bash
python -m pytest
```

These tests cover document chunking, retrieval ranking and filtering, prompt construction, safety warnings, and the numerical comparison. They do not require Ollama.

For a manual application test, start Ollama and Streamlit, then submit the demonstration ticket below. Confirm that retrieved evidence is shown, the answer cites the supplied product documentation, and the model does not promise a refund.

## Suggested demonstration ticket

Subject:

```text
Refund for yesterday's annual renewal
```

Message:

```text
Hi, my Team plan renewed yesterday for EUR 120. I meant to cancel it.
We have not used the workspace since the renewal. Can I receive a refund?
```

The grounded answer should retrieve the annual-renewal policy, mention the 7-day condition, avoid promising approval, and explain that Billing Operations must review the request.

For the exam comparison, set `ENABLE_NO_RAG_COMPARISON=true` in `.env` and restart Streamlit. The app will then show a second response generated without the product documentation.

## Lemonade sales prediction: linear regression vs local LLM + RAG

The separate regression-versus-RAG exercise predicts daily lemonade orders from daily high temperature. It uses a seeded synthetic dataset, fits scikit-learn linear regression on reference rows, and gives a local Ollama model only the held-out temperature plus the top three retrieved reference examples. Test targets are used only after prediction to calculate mean absolute error.

With Ollama running, the models installed, and the Python environment active, run:

```bash
python scripts/compare_regression_rag.py
```

The script prints the measured results and saves the full table, retrieved evidence, raw local-model responses, and discussion to `reports/regression_vs_local_llm_rag.md`. Each run may produce different LLM predictions.

## 4T prompt strategy

The prompt in `src/prompts.py` explicitly defines:

- **Traits:** careful, evidence-bound, privacy-conscious, and honest about uncertainty
- **Task:** draft a reply using retrieved product evidence and add an internal note
- **Tone:** calm, empathetic, concise, and accessible
- **Target:** customers and the support agents who review drafts

The prompt also prohibits invented policies, unsupported promises, secret collection, and claims that an action has already been completed.

Relative dates such as “Monday” are treated as ambiguous when they affect eligibility. The assistant must request an exact calendar date before claiming that a refund or recovery period has expired. Ticket details are treated as customer-provided rather than verified facts.

## Project structure

```text
app.py                    Streamlit interface and application flow
requirements.txt          Python dependencies
.env.example              Local configuration example
knowledge_base/           Fictional product source material
scripts/build_index.py    Local embedding and index creation
scripts/compare_regression_rag.py  Numerical comparison runner
src/config.py             Environment configuration
src/documents.py          Markdown chunking
src/ollama_client.py      Local Ollama API client
src/rag.py                Vector index and cosine search
src/prompts.py            4T prompt
src/quality.py            Deterministic human-review warnings
src/prediction_experiment.py  Regression and LLM + RAG experiment
tests/                    Unit tests
PROJECT_SCOPE.md          Problem, users, value, scope, and demo cases
```

## Current limitation

Cosine similarity measures semantic closeness, not whether a passage fully answers a ticket. The thresholds reduce weak matches but cannot guarantee relevance. The local LLM can also misapply correctly retrieved facts, especially when dates are ambiguous. The prompt and deterministic warnings reduce this risk, while the support agent remains responsible for inspecting the evidence and reviewing every draft.
