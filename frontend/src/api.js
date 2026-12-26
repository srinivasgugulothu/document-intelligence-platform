async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  if (res.status === 204) return null;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : "Request failed. Is the API running?");
  }
  return body;
}

export const listDocuments = () => request("/documents");
export const deleteDocument = (id) => request(`/documents/${id}`, { method: "DELETE" });
export const searchDocuments = (q) => request(`/search?q=${encodeURIComponent(q)}`);
export const listHistory = () => request("/history?limit=10");
export const clearHistory = () => request("/history", { method: "DELETE" });
export function uploadDocument(file) {
  const body = new FormData();
  body.append("file", file);
  return request("/documents", { method: "POST", body });
}
