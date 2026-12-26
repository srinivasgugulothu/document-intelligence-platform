import { useEffect, useState } from "react";
import * as api from "./api.js";

function Highlight({ text, query }) {
  const terms = query.split(/\W+/).filter((t) => t.length > 2);
  if (!terms.length) return text;
  const parts = text.split(new RegExp(`\\b(${terms.join("|")})\\b`, "gi"));
  return parts.map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part));
}

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [history, setHistory] = useState([]);
  const [query, setQuery] = useState("");
  const [response, setResponse] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const refresh = async () => {
    const [docs, past] = await Promise.all([api.listDocuments(), api.listHistory()]);
    setDocuments(docs);
    setHistory(past);
  };

  // Runs one action at a time, then reloads the sidebar.
  const run = async (label, action) => {
    setBusy(label);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e.message);
    }
    await refresh().catch((e) => setError(e.message));
    setBusy("");
  };

  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, []);

  const upload = (event) => {
    const files = [...event.target.files];
    event.target.value = "";
    run("Processing PDF…", async () => {
      const failed = [];
      for (const file of files) {
        await api.uploadDocument(file).catch((e) => failed.push(`${file.name}: ${e.message}`));
      }
      if (failed.length) throw new Error(failed.join(" "));
    });
  };

  const search = (text) => {
    if (!text.trim()) return;
    setQuery(text);
    run("Searching…", async () => setResponse(await api.searchDocuments(text)));
  };

  const remove = (id) =>
    run("Deleting…", async () => {
      await api.deleteDocument(id);
      setResponse(null);
    });

  return (
    <div className="layout">
      <aside>
        <h1>Document Intelligence</h1>
        <label className={`upload ${busy ? "disabled" : ""}`}>
          Upload PDFs
          <input type="file" accept="application/pdf" multiple disabled={!!busy} onChange={upload} />
        </label>

        <h2>Documents ({documents.length})</h2>
        <ul>
          {documents.map((d) => (
            <li key={d.id}>
              <div>
                <strong>{d.filename}</strong>
                <small>{d.page_count} pages · {d.word_count.toLocaleString()} words</small>
              </div>
              <button className="link" disabled={!!busy} aria-label={`Delete ${d.filename}`} onClick={() => remove(d.id)}>
                Delete
              </button>
            </li>
          ))}
        </ul>

        <h2>Recent searches</h2>
        <ul>
          {history.map((h) => (
            <li key={h.id}>
              <button className="link past" disabled={!!busy} onClick={() => search(h.query)}>{h.query}</button>
              <small>{h.result_count} found</small>
            </li>
          ))}
        </ul>
        {history.length > 0 && (
          <button className="link" disabled={!!busy} onClick={() => run("Clearing…", api.clearHistory)}>Clear history</button>
        )}
      </aside>

      <main>
        <form onSubmit={(e) => { e.preventDefault(); search(query); }}>
          <input value={query} maxLength={300} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search across your documents" aria-label="Search query" />
          <button disabled={!!busy || !query.trim()}>Search</button>
        </form>

        <p className="status" role="status">{busy}</p>
        {error && <p className="error" role="alert">{error}</p>}

        {!response && !busy && (
          <p className="empty">{documents.length ? "Type a query to find matching passages." : "Upload a PDF to get started."}</p>
        )}
        {response && !response.results.length && <p className="empty">No passages match “{response.query}”.</p>}
        {response?.results.map((r, i) => (
          <article key={r.passage_id}>
            <header>
              <span>{i + 1}. {r.filename}, page {r.page_number}</span>
              <span className="score" title="Cosine similarity">{r.score.toFixed(3)}</span>
            </header>
            <p><Highlight text={r.text} query={response.query} /></p>
          </article>
        ))}
      </main>
    </div>
  );
}
