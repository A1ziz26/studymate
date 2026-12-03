import shutil
import time
import threading
from contextlib import asynccontextmanager
from pathlib import Path


from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .db import get_conn, init_db
from .ingest import get_book, register_book, printed_to_pdf
from .llm import generate_study_notes, generate_wide_notes
from .retrieval import retrieve, retrieve_wide
from .ocr import image_to_text
import json
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from .figures import page_jpeg
from .study import router as study_router, create_session

from typing import Literal
from .backgrounds import router as bg_router, BG_DIR
from .questions import router as questions_router, Q_DIR
from .exams import router as exams_router
from .questions_beta import router as beta_router
from .drafts_beta import router as drafts_router, start_worker
from .vectorstore import get_collection
from .pagemap import detect, save_map

PDF_DIR = Path(__file__).resolve().parent.parent / "data" / "pdfs"


@asynccontextmanager
async def lifespan(app):
    init_db()
    start_worker()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Studymate", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/bg", StaticFiles(directory=BG_DIR), name="bg")
app.include_router(bg_router)
app.include_router(study_router)
app.mount("/qimg", StaticFiles(directory=Q_DIR), name="qimg")
app.include_router(questions_router)
app.include_router(exams_router)
app.include_router(beta_router)
app.include_router(drafts_router)


class PageRange(BaseModel):
    from_page: int = Field(ge=1)
    to_page: int = Field(ge=1)


class GenerateRequest(BaseModel):
    book_id: int
    explanation: str = Field(min_length=10)
    ranges: list[PageRange] = Field(min_length=1, max_length=10)
    mode: Literal["focus", "relax"] = "focus"

@app.post("/ocr")
def ocr(file: UploadFile = File(...)):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Please upload an image file")
    try:
        text = image_to_text(file.file.read())
    except Exception:
        raise HTTPException(400, "Could not read that image")
    if not text:
        raise HTTPException(422, "No text was found in the image")
    return {"text": text}

@app.get("/books")
def list_books():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, page_count, page_offset FROM books").fetchall()
    return [dict(r) for r in rows]

def save_document(book, explanation, notes, ranges):
    payload = {"notes": notes, "ranges": ranges,
               "explanation": explanation, "bookTitle": book["title"]}
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (book_id, title, payload) VALUES (?, ?, ?)",
            (book["id"], explanation[:80], json.dumps(payload)))
    return cur.lastrowid, payload

@app.delete("/books/{book_id}")
def delete_book(book_id: int):
    try:
        book = get_book(book_id)
    except ValueError:
        raise HTTPException(404, "Book not found")
    if _gen["busy"]:
        raise HTTPException(409, "A study document is being generated. Try again when it finishes.")
    get_collection().delete(where={"book_id": book_id})      # embeddings
    with get_conn() as conn:                                  # cascades to pages, map, documents
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    Path(book["pdf_path"]).unlink(missing_ok=True)            # the PDF copy
    return {"deleted": book_id}


@app.get("/documents")
def list_documents():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT d.id, d.title, d.created_at, b.title AS book_title "
            "FROM documents d JOIN books b ON b.id = d.book_id "
            "ORDER BY d.id DESC").fetchall()
    return [dict(r) for r in rows]


@app.get("/documents/{doc_id:int}")
def get_document(doc_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT payload FROM documents WHERE id = ?",
                           (doc_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    return {"id": doc_id, **json.loads(row["payload"])}


@app.delete("/documents/{doc_id:int}")
def delete_document(doc_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return {"deleted": doc_id}


@app.post("/books")
def upload_book(file: UploadFile = File(...), title: str = Form(...),
                page_offset: int = Form(0)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file")
    dest = PDF_DIR / Path(file.filename).name
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    book_id = register_book(dest, title, page_offset)
    mapping, n = detect(str(dest))
    mapped = len(mapping) >= 0.3 * n          # only trust it if it found numbers on enough pages
    if mapped:
        save_map(book_id, mapping)
    return {"book_id": book_id, "title": title, "page_map": mapped,
            "numbered_pages": len(mapping), "pages": n}

@app.get("/pages/{book_id}/{printed_page}")
def page_preview(book_id: int, printed_page: int):
    try:
        book = get_book(book_id)
    except ValueError:
        raise HTTPException(404, "Book not found")
    pdf_page = printed_to_pdf(book, printed_page)
    if pdf_page is None:
        raise HTTPException(404, "Page not found")
    if not 1 <= pdf_page <= book["page_count"]:
        raise HTTPException(404, "Page not found")
    return Response(content=page_jpeg(book, pdf_page), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})


def attach_figures(book, results):
    """Add a page-preview link for every page in each returned section."""
    for r in results:
        for s in r["sections"]:
            s["pages"] = [{"page": p, "url": f"/pages/{book['id']}/{p}"}
                          for p in range(s["from_page"], s["to_page"] + 1)]

_gen = {"busy": False, "since": None}
_gen_lock = threading.Lock()


@app.get("/generate/status")
def generate_status():
    return {"busy": _gen["busy"], "since": _gen["since"]}


@app.post("/generate")
def generate(req: GenerateRequest):
    with _gen_lock:
        if _gen["busy"]:
            raise HTTPException(409, "A study document is already being generated. Please wait for it to finish.")
        _gen["busy"], _gen["since"] = True, time.time()
    try:
        return _generate_impl(req)
    finally:
        _gen["busy"] = False

def _generate_impl(req: GenerateRequest):
    try:
        book = get_book(req.book_id)
    except ValueError as e:
        raise HTTPException(404, str(e))

    results = []
    for r in req.ranges:
        if r.from_page > r.to_page:
            raise HTTPException(400, f"Range {r.from_page}-{r.to_page} is backwards")
        try:
            results.append(retrieve(book, r.from_page, r.to_page, req.explanation))
        except ValueError as e:
            raise HTTPException(400, str(e))

    found = [r for r in results if r["status"] == "Found"]
    if found:
        notes = generate_study_notes(req.explanation, found)
    else:
        notes = ("No relevant passages were found in the selected pages. "
                 "Check the page ranges or rephrase the explanation.")
    
    attach_figures(book, results)
    ranges = [
        {"from_page": r["range"][0], "to_page": r["range"][1],
         "status": r["status"], "score": r["top_score"],
         "sections": r["sections"]}
        for r in results
    ]
    doc_id, payload = save_document(book, req.explanation, notes, ranges)
    if found:
        create_session(doc_id, notes, req.mode)
    return {"id": doc_id, **payload}

class BookPick(BaseModel):
    book_id: int
    ranges: list[PageRange] = Field(min_length=1, max_length=10)


class WideRequest(BaseModel):
    explanation: str = Field(min_length=10)
    picks: list[BookPick] = Field(min_length=1, max_length=6)
    mode: Literal["focus", "relax"] = "focus"


def _generate_wide_impl(req: WideRequest):
    results, titles, first = [], [], None
    for pick in req.picks:
        try:
            book = get_book(pick.book_id)
        except ValueError as e:
            raise HTTPException(404, str(e))
        first = first or book
        titles.append(book["title"])
        book_results = []
        for r in pick.ranges:
            if r.from_page > r.to_page:
                raise HTTPException(400, f"Range {r.from_page}-{r.to_page} is backwards")
            try:
                res = retrieve_wide(book, r.from_page, r.to_page, req.explanation)
            except ValueError as e:
                raise HTTPException(400, f"{book['title']}: {e}")
            res["book_title"] = book["title"]
            book_results.append(res)
        attach_figures(book, book_results)
        results += book_results

    found = [r for r in results if r["status"] == "Found" and r["sections"]]
    if found:
        notes = generate_wide_notes(req.explanation, found)
    else:
        notes = ("No relevant passages were found in the selected pages. "
                 "Check the page ranges or rephrase the explanation.")

    ranges = [
        {"book_title": r["book_title"], "from_page": r["range"][0], "to_page": r["range"][1],
         "status": r["status"], "score": r["top_score"], "sections": r["sections"]}
        for r in results
    ]
    holder = {**first, "title": " + ".join(dict.fromkeys(titles))}
    doc_id, payload = save_document(holder, req.explanation, notes, ranges)
    if found:
        create_session(doc_id, notes, req.mode)
    return {"id": doc_id, **payload}


@app.post("/generate/wide")
def generate_wide(req: WideRequest):
    with _gen_lock:
        if _gen["busy"]:
            raise HTTPException(409, "A study document is already being generated. Please wait for it to finish.")
        _gen["busy"], _gen["since"] = True, time.time()
    try:
        return _generate_wide_impl(req)
    finally:
        _gen["busy"] = False

@app.get("/documents/page")
def documents_page(page: int = 1, size: int = 10):
    size = max(1, min(size, 50))
    page = max(1, page)
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        rows = conn.execute(
            "SELECT d.id, d.title, d.created_at, b.title AS book_title "
            "FROM documents d JOIN books b ON b.id = d.book_id "
            "ORDER BY d.id DESC LIMIT ? OFFSET ?",
            (size, (page - 1) * size)).fetchall()
    return {"items": [dict(r) for r in rows], "total": total, "page": page,
            "size": size, "pages": max(1, -(-total // size))}

