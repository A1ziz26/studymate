# Studymate

A local-first study assistant for medical and science students who need to retain large volumes of material, such as textbooks and research papers. Paste an explanation (or a screenshot of one), pick a textbook and page ranges, and Studymate finds the relevant pages and writes page-cited study notes. An exam system built on your own question bank helps you practise recall.

Everything runs on your own computer. There are no cloud APIs and no accounts. It is built for a single user.

> **Status:** ongoing personal project. Tested so far on a medical surgery textbook (Bailey & Love, 28th edition).

<!-- Add screenshots here, for example: -->
![Study page](docs/Studypage1.png)
![Exam page](docs/examspage.png)
![Question Bank page](docs/Questionbank1.png)
![QE page](docs/QEpage.png)
![Profile Page](docs/Profile.png)


## Features

### Study from textbooks
- Upload a PDF textbook and set a page offset so page numbers match the printed book.
- Paste an explanation or a screenshot (text is read with OCR), choose one or more page ranges, and get study notes with page citations.
- Each range is labelled **Found** or **Weak match**, based on a reranker score.
- Matched pages are shown as printed, together with figures from those pages.
- Download the notes as Markdown, or save as PDF from the browser.
- Every generated document is saved and can be reopened or deleted from History.

### Timer, rating and modes
- Server-side study timer sized from the word count of the notes, with extensions.
- A study rating that responds to how efficiently you finish sessions.
- **Focus** mode counts toward your rating. **Relax** mode keeps the timer but not the rating, and shows your own background images.

### Question bank
- Add questions as typed text with options A to E, a correct answer and a difficulty from 1 to 10.
- **Beta:** a local vision model reads a question screenshot into the question, options and correct answer. You review and edit before saving.
- **Beta:** bulk upload. Screenshots are read one at a time in a background queue and appear as editable drafts.
- Optional figure per question, cropped by hand.

### Exams
- **Daily:** 30 questions, opens at 6:30 PM, can be started until 10:00 PM, 30 minutes.
- **Bi-weekly (Sundays):** 150 questions, 120 minutes.
- **Monthly (first Sunday):** 180 questions, 180 minutes. Monthly takes priority when both fall on the same Sunday.
- Daily exams pick a share of questions from the last 7 days and the rest from older ones, spread across age buckets. That share starts at 70% and moves between 10% and 70% depending on your results. The difficulty mix is fixed and does not depend on your level.
- Sunday exams use the difficulty mix only.
- Timers run on the server, so reloading the page does not reset them. Answers stay hidden until you submit.

## How the study pipeline works

```
PDF ──> page text ──> chunks (per page) ──> embeddings ──> ChromaDB
                                                              │
explanation ──> embedding search (top 8) ──> cross-encoder rerank
                                                              │
                          neighbouring chunks added for context
                                                              │
                  local LLM (Ollama) writes cited notes ──> React UI
```

- **Lazy indexing:** only the pages you ask about are embedded, once, then cached.
- **Reranker:** embedding similarity alone could not separate a correct chapter from off-topic text in testing, so a cross-encoder rescoring step decides the Found / Weak match label.
- **The LLM only organises retrieved text.** It is instructed not to add facts, and the original pages are always shown next to the notes so you can verify them.

## Tech stack

| Part | Tools |
|---|---|
| Backend | Python, FastAPI, SQLite |
| Retrieval | PyMuPDF, ChromaDB, sentence-transformers (`BAAI/bge-small-en-v1.5`, `BAAI/bge-reranker-base`) |
| Local LLM and vision | Ollama with `qwen3.5:4b` |
| OCR | EasyOCR |
| Frontend | React, Vite, React Router, react-markdown |

## Requirements

- Python 3.12 recommended (very new Python versions may not have wheels for PyTorch and ChromaDB yet)
- Node.js 18 or newer
- [Ollama](https://ollama.com) with the model pulled:
  ```
  ollama pull qwen3.5:4b
  ```
- Internet on first run, to download the embedding model, the reranker and the OCR models. After that it works offline.
- Enough RAM for a 4B model and PyTorch. A CPU is enough, but generation is slow.

## Setup

### Backend

```
cd Backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --reload-dir app
```

The API runs on `http://127.0.0.1:8000`. Interactive docs are at `/docs`.

### Frontend

```
cd frontend\studymate
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` to the backend, so the frontend calls the API at `/api`.

## First use

1. Open **Study**, upload a PDF and set the **page offset**: the PDF page number minus the page number printed in the book. For example, if printed page 1 is PDF page 22, the offset is 21.
2. Paste an explanation, choose the textbook and add one or more page ranges (as printed in the book).
3. Click **Generate study material**. The first run embeds the pages in your range and takes longer.

## Project structure

```
Studymate/
├── Backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app and routes
│   │   ├── db.py              # SQLite schema
│   │   ├── ingest.py          # books and page ranges
│   │   ├── chunking.py        # per-page chunks
│   │   ├── vectorstore.py     # embeddings, ChromaDB, reranker
│   │   ├── retrieval.py       # search, labels, context expansion
│   │   ├── llm.py             # study notes with Ollama
│   │   ├── study.py           # timer, rating, modes
│   │   ├── exam_schedule.py   # which exam on which day
│   │   ├── exam_select.py     # question selection algorithm
│   │   ├── exams.py           # exam storage and endpoints
│   │   ├── questions*.py      # question bank (standard and beta)
│   │   ├── qparse*.py         # screenshot reading (OCR and vision)
│   │   └── drafts_beta.py     # bulk upload queue
│   ├── data/                  # created at runtime, not in the repo
│   └── requirements.txt
└── frontend/studymate/
    └── src/                   # pages, components and API client
```

## Data and privacy

Everything is stored locally in `Backend/data/`, which is excluded from the repo: the SQLite database, ChromaDB vectors, uploaded PDFs, question images and backgrounds. Textbooks are copyrighted, so use your own copies and do not commit them.

There is no login. If you expose the dev server through a tunnel, anyone with the link can reach the app.

## Roadmap

- Train a custom detector to find figures in question screenshots (manual cropping works in the meantime)
- Edit saved questions
- Cleanup of missing "fi" and "fl" ligatures in extracted PDF text
- Recall check after each study session
- Tests on research papers as well as textbooks

## Notes

The study rating measures reading efficiency, not memory. The exam system supports recall practice, but its effect on retention has not been measured.
