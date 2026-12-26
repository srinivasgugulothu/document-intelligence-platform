import io

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.extraction import clean_text, split_passages
from app.main import app

STEEL = "The blast furnace reduces iron ore with coke to produce molten pig iron."
PLANTS = "Photosynthesis lets green plants convert sunlight into chemical energy."


def make_pdf(*pages):
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    for text in pages:
        pdf.drawString(40, 750, text)
        pdf.showPage()
    pdf.save()
    return buf.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c


def upload(client, data, name="a.pdf"):
    return client.post("/api/documents", files={"file": (name, data, "application/pdf")})


def test_clean_text():
    assert clean_text("metal-\nlurgy  is\n\n fun") == "metallurgy is fun"


def test_passages_overlap_and_cover_everything():
    words = [str(i) for i in range(250)]
    parts = [p.split() for p in split_passages(" ".join(words))]
    assert parts[0][-30:] == parts[1][:30]
    assert set(words) == {w for p in parts for w in p}


def test_upload_and_ranked_search(client):
    res = upload(client, make_pdf(PLANTS, STEEL), "science.pdf")
    assert res.status_code == 201 and res.json()["page_count"] == 2
    upload(client, make_pdf("Iron railings were painted green."), "other.pdf")
    results = client.get("/api/search", params={"q": "blast furnace iron"}).json()["results"]
    assert (results[0]["filename"], results[0]["page_number"]) == ("science.pdf", 2)
    scores = [r["score"] for r in results]
    assert len(scores) == 2 and scores == sorted(scores, reverse=True)


def test_no_match_and_history(client):
    upload(client, make_pdf(STEEL))
    assert client.get("/api/search", params={"q": "zebra"}).json()["results"] == []
    client.get("/api/search", params={"q": "furnace"})
    rows = client.get("/api/history").json()
    assert [(r["query"], r["result_count"]) for r in rows] == [("furnace", 1), ("zebra", 0)]
    client.delete("/api/history")
    assert client.get("/api/history").json() == []


def test_rejects_bad_uploads(client):
    assert upload(client, b"hello").status_code == 415
    assert upload(client, b"%PDF-1.4 broken").status_code == 422
    assert upload(client, make_pdf("")).status_code == 422
    pdf = make_pdf(STEEL)
    assert upload(client, pdf).status_code == 201
    assert upload(client, pdf).status_code == 409


def test_delete_removes_from_search(client):
    doc = upload(client, make_pdf(STEEL)).json()
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.get("/api/search", params={"q": "furnace"}).json()["results"] == []
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 404


def test_index_survives_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        upload(c, make_pdf(STEEL))
    with TestClient(app) as c:
        assert len(c.get("/api/search", params={"q": "furnace"}).json()["results"]) == 1
