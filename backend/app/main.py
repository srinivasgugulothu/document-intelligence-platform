"""REST API for the Document Intelligence Platform."""
import hashlib
import sqlite3
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import connect, init_db
from .extraction import extract_pages, split_passages
from .search import SearchIndex

MAX_BYTES = 20 * 1024 * 1024
FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "dist"

index = SearchIndex()
write_lock = threading.Lock()  # keeps the database and the index in step


def rebuild_index() -> None:
    with connect() as conn:
        rows = conn.execute("SELECT id, text FROM passages ORDER BY id").fetchall()
    index.build([(r["id"], r["text"]) for r in rows])


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    rebuild_index()
    yield


app = FastAPI(title="Document Intelligence Platform", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/documents", status_code=201)
def upload_document(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "PDF is larger than 20 MB.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(415, "Only PDF files are supported.")
    try:
        pages = extract_pages(data)
    except Exception as exc:  # pypdf raises many types on damaged files
        raise HTTPException(422, "This PDF is damaged or password protected.") from exc

    passages = [(n, p) for n, text in enumerate(pages, 1) for p in split_passages(text)]
    if not passages:
        raise HTTPException(422, "No text found. Scanned PDFs need OCR first.")

    with write_lock:
        try:
            with connect() as conn:
                doc_id = conn.execute(
                    "INSERT INTO documents (filename, content_hash, size_bytes,"
                    " page_count, word_count) VALUES (?, ?, ?, ?, ?)",
                    (file.filename or "document.pdf", hashlib.sha256(data).hexdigest(),
                     len(data), len(pages), sum(len(t.split()) for t in pages)),
                ).lastrowid
                conn.executemany(
                    "INSERT INTO passages (document_id, page_number, text)"
                    " VALUES (?, ?, ?)",
                    [(doc_id, n, p) for n, p in passages],
                )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "This document is already uploaded.") from exc
        rebuild_index()

    with connect() as conn:
        return dict(conn.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())


@app.get("/api/documents")
def list_documents():
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM documents ORDER BY id DESC")]


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int):
    with write_lock:
        with connect() as conn:
            deleted = conn.execute(
                "DELETE FROM documents WHERE id = ?", (doc_id,)).rowcount
        if not deleted:
            raise HTTPException(404, "Document not found.")
        rebuild_index()


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=300),
           limit: int = Query(10, ge=1, le=50)):
    query = q.strip()
    if not query:
        raise HTTPException(422, "Enter a search query.")
    hits = index.search(query, limit)
    results = []
    with connect() as conn:
        for passage_id, score in hits:
            row = conn.execute(
                "SELECT p.id AS passage_id, p.document_id, d.filename, p.page_number,"
                " p.text FROM passages p JOIN documents d ON d.id = p.document_id"
                " WHERE p.id = ?", (passage_id,)).fetchone()
            if row:
                results.append({**dict(row), "score": round(score, 4)})
        conn.execute(
            "INSERT INTO search_history (query, result_count, top_score)"
            " VALUES (?, ?, ?)",
            (query, len(results), results[0]["score"] if results else None))
    return {"query": query, "results": results}


@app.get("/api/history")
def history(limit: int = Query(20, ge=1, le=100)):
    with connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,))]


@app.delete("/api/history", status_code=204)
def clear_history():
    with connect() as conn:
        conn.execute("DELETE FROM search_history")


if FRONTEND.is_dir():  # after `npm run build`, one server runs everything
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
