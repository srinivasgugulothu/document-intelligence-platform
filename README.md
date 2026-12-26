# Document Intelligence Platform

Upload PDFs and search them. Results are passages ranked by relevance, each with its file name and page number.

**Stack:** Python, FastAPI, React, SQLite, scikit-learn, pypdf

## Run it

On Windows, double-click `run.bat`. It installs the Python packages, builds the interface if needed, and opens http://localhost:8000. Building the interface needs Node.js.

Or start the two parts yourself:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

Interactive API docs are at http://localhost:8000/docs.

## How it works

1. **Upload:** FastAPI checks that the file is a PDF under 20 MB. A SHA-256 hash blocks duplicates.
2. **Extract and clean:** pypdf reads each page. Cleaning normalises Unicode, re-joins hyphenated words and collapses whitespace.
3. **Split:** each page becomes 120-word passages that overlap by 30 words.
4. **Index:** `TfidfVectorizer` turns every passage into a vector of single words and word pairs, ignoring English stop words.
5. **Search:** the query is vectorised the same way, and passages are ranked by cosine similarity.

The index lives in memory. It is rebuilt from the database at startup and after each upload or delete, because IDF depends on the whole collection.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/documents` | Upload and index a PDF |
| GET | `/api/documents` | List documents |
| DELETE | `/api/documents/{id}` | Delete a document and its passages |
| GET | `/api/search?q=...&limit=10` | Ranked passages |
| GET | `/api/history` | Recent searches |
| DELETE | `/api/history` | Clear search history |

## Database

Defined in `backend/app/schema.sql`:

- `documents`: file name, hash, size, page and word counts, upload time
- `passages`: text and page number, linked to a document
- `search_history`: query, result count, top score, time

## Tests

```bash
cd backend
pytest
```

## Limitations

- Scanned PDFs are rejected because there is no OCR.
- TF-IDF matches words, not meaning, so "car" will not find "automobile".
- Rebuilding the full index suits small collections, not very large ones.
