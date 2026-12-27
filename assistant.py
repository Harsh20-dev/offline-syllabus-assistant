"""Offline syllabus Q&A with page citations. Model and search run on this laptop.
  python assistant.py            # web page at http://127.0.0.1:8000
  python assistant.py "question" # terminal
"""
import json, math, re, sys, html, urllib.request, urllib.parse
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from pypdf import PdfReader

HERE = Path(__file__).parent
PDF = HERE / "syllabus.pdf"
PDF_URL = "https://pict.edu/time_table_syllabus/AIDS/TY_BTech_AI-DS_26-27.pdf"
OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen3.5:2b"            # open weights, about 2.3B parameters in total
EMBED = "nomic-embed-text"      # small local embedding model (hybrid mode only)
CHUNK, OVERLAP, TOP_K = 900, 150, 4
REFUSAL = "NOT IN DOCUMENT"

def post(path, body):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)

def get_pdf():
    if not PDF.exists():
        print("Downloading the syllabus once...")
        req = urllib.request.Request(PDF_URL, headers={"User-Agent": "Mozilla/5.0"})
        try:
            data = urllib.request.urlopen(req, timeout=120).read()
        except Exception as e:
            sys.exit(f"Download failed ({e}). Save the PDF from {PDF_URL} as {PDF}")
        PDF.write_bytes(data)
    return [p.extract_text() or "" for p in PdfReader(PDF).pages]

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

class Index:
    def __init__(self, mode="bm25"):
        self.mode = mode
        self.pages = get_pdf()
        self.chunks = []
        for n, text in enumerate(self.pages, 1):
            text = re.sub(r"\s+", " ", text).strip()
            for start in range(0, max(len(text) - OVERLAP, 1), CHUNK - OVERLAP):
                if text[start:start + CHUNK]:
                    self.chunks.append((n, text[start:start + CHUNK]))
        self.tf = [Counter(tokens(t)) for _, t in self.chunks]
        self.df = Counter(w for c in self.tf for w in c)
        self.avg = sum(sum(c.values()) for c in self.tf) / len(self.tf)
        if mode == "hybrid":
            print("Embedding the document (once per run)...")
            self.vecs = []
            for i in range(0, len(self.chunks), 16):
                batch = ["search_document: " + t for _, t in self.chunks[i:i + 16]]
                self.vecs += post("/api/embed", {"model": EMBED, "input": batch})["embeddings"]

    def bm25(self, q):
        n, scores = len(self.chunks), []
        for c in self.tf:
            length, s = sum(c.values()), 0.0
            for w in set(tokens(q)):
                if w in c:
                    idf = math.log(1 + (n - self.df[w] + .5) / (self.df[w] + .5))
                    s += idf * c[w] * 2.5 / (c[w] + 1.5 * (.25 + .75 * length / self.avg))
            scores.append(s)
        return sorted(range(n), key=lambda i: -scores[i])

    def search(self, q):
        ranked = self.bm25(q)
        if self.mode == "hybrid":
            v = post("/api/embed", {"model": EMBED, "input": ["search_query: " + q]})["embeddings"][0]
            cos = lambda a: sum(x * y for x, y in zip(a, v)) / (math.hypot(*a) * math.hypot(*v) or 1)
            sims = [cos(a) for a in self.vecs]
            dense = sorted(range(len(sims)), key=lambda i: -sims[i])
            rrf = Counter()                       # reciprocal rank fusion
            for lst in (ranked, dense):
                for r, i in enumerate(lst):
                    rrf[i] += 1 / (60 + r)
            ranked = [i for i, _ in rrf.most_common()]
        return [self.chunks[i] for i in ranked[:TOP_K]]

    def ask(self, q):
        hits = self.search(q)
        context = "\n\n".join(f"[{i}] (page {p}) {t}" for i, (p, t) in enumerate(hits, 1))
        system = ("Answer only from the numbered passages. Be brief. End with the number of the "
                  f"passage you used, like [2]. If the passages do not contain the answer, reply "
                  f"exactly: {REFUSAL}")
        out = post("/api/chat", {
            "model": MODEL, "stream": False, "think": False, "keep_alive": "30m",
            "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": 200},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": f"{context}\n\nQuestion: {q}"}]})
        answer = out["message"]["content"].strip()
        refused = REFUSAL in answer.upper()
        cited = [int(x) for x in re.findall(r"\[(\d)\]", answer) if 0 < int(x) <= len(hits)]
        used = None if refused else hits[cited[-1] - 1 if cited else 0]
        return {"answer": answer, "refused": refused, "used": used,
                "cited_by_model": bool(cited), "hits": hits}

def show(index, q):
    r = index.ask(q)
    print("\n" + r["answer"])
    if r["used"]:
        label = "Source" if r["cited_by_model"] else "Top search result (model cited nothing)"
        print(f"\n{label}: page {r['used'][0]}\n{r['used'][1]}")

def serve(index):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q", [""])[0]
            body = ""
            if q:
                r = index.ask(q)
                body = f"<h2>{html.escape(r['answer'])}</h2>"
                if r["used"]:
                    page, text = r["used"]
                    label = "Source" if r["cited_by_model"] else "Top search result (model cited nothing)"
                    body += f"<h3>{label}: page {page}</h3><blockquote>{html.escape(text)}</blockquote>"
                else:
                    body += "<p>No source shown because the answer was not found.</p>"
            page = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    "<title>Offline syllabus assistant</title><body style='font:18px system-ui;max-width:760px;"
                    "margin:40px auto;padding:0 16px'><h1>Offline syllabus assistant</h1>"
                    f"<p>{MODEL} running on this laptop. Nothing is sent to a cloud.</p>"
                    f"<form><input name=q value='{html.escape(q, quote=True)}' style='width:75%;font:inherit' "
                    f"autofocus> <button style='font:inherit'>Ask</button></form>{body}")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page.encode())
    print("Open http://127.0.0.1:8000")
    HTTPServer(("127.0.0.1", 8000), H).serve_forever()

if __name__ == "__main__":
    index = Index("hybrid")
    show(index, " ".join(sys.argv[1:])) if len(sys.argv) > 1 else serve(index)
