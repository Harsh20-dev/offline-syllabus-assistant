"""Runs the 25 questions on BEFORE (bm25) and AFTER (hybrid) and writes report.md.
  python evaluate.py            # run the models
  python evaluate.py --rescore  # rebuild report.md after you edit the 'manual' column in the CSVs
In 'manual' type: correct, wrong, made_up or refused."""
import csv, json, platform, re, sys, threading, time
from pathlib import Path
import psutil
import assistant as A

HERE = Path(__file__).parent
QS = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
RUNS = [("before", "bm25"), ("after", "hybrid")]

def has(text, alt):
    return re.search(r"(?<![a-z0-9])" + alt + r"(?![a-z0-9])", text.lower()) is not None

def grade(q, r):
    if q["type"] == "unanswerable":
        return "correct" if r["refused"] else "made_up"
    if r["refused"]:
        return "refused"
    body = re.sub(r"\[\d\]", "", r["answer"])
    ok = all(any(has(body, a) for a in group) for group in q["keywords"])
    return "correct" if ok else "made_up"   # provisional: review by hand

def check_gold(pages):
    for q in QS:
        if q["pages"]:
            text = " ".join(re.sub(r"\s+", " ", pages[p - 1]) for p in q["pages"] if p <= len(pages))
            if not all(any(has(text, a) for a in g) for g in q["keywords"]):
                print(f"CHECK question {q['id']}: expected words not found on pages {q['pages']}")

def memory_mb():
    total = 0
    for p in psutil.process_iter(["name", "pid"]):
        try:
            name = (p.info["name"] or "").lower()
            if "ollama" in name or "llama-server" in name or p.pid == psutil.Process().pid:
                total += p.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return total / 2**20

def run(name, mode):
    for m in (A.MODEL, A.EMBED):           # unload, so each run is measured alone
        try:
            A.post("/api/generate", {"model": m, "keep_alive": 0})
        except Exception:
            pass
    time.sleep(3)
    peak, stop = [0], threading.Event()
    def watch():
        while not stop.is_set():
            peak[0] = max(peak[0], memory_mb())
            time.sleep(0.5)
    watcher = threading.Thread(target=watch); watcher.start()
    index = A.Index(mode)
    check_gold(index.pages)
    index.ask("warm up")                   # model load time is not counted
    rows = []
    for q in QS:
        t = time.perf_counter()
        r = index.ask(q["question"])
        secs = time.perf_counter() - t
        found = [p for p, _ in r["hits"]]
        rows.append({"id": q["id"], "type": q["type"], "question": q["question"],
                     "expected": q["expected"] or A.REFUSAL, "answer": r["answer"].replace("\n", " "),
                     "page_shown": r["used"][0] if r["used"] else "",
                     "retrieved_pages": " ".join(map(str, found)),
                     "gold_retrieved": int(bool(set(found) & set(q["pages"]))) if q["pages"] else "",
                     "seconds": round(secs, 2), "auto": grade(q, r), "manual": ""})
        print(name, q["id"], rows[-1]["auto"], f"{secs:.1f}s")
    stop.set(); watcher.join()
    with open(HERE / f"results_{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    loaded = sum(m.get("size", 0) for m in A.post_get("/api/ps")["models"]) / 2**20
    meta = {"peak_rss_mb": round(peak[0]), "ollama_loaded_mb": round(loaded),
            "machine": f"{platform.platform()}, {psutil.virtual_memory().total / 2**30:.0f} GB RAM"}
    (HERE / f"meta_{name}.json").write_text(json.dumps(meta))

def report():
    stats, data = {}, {}
    for name, _ in RUNS:
        rows = list(csv.DictReader(open(HERE / f"results_{name}.csv", encoding="utf-8")))
        for r in rows:
            r["v"] = r["manual"].strip() or r["auto"]
        meta = json.loads((HERE / f"meta_{name}.json").read_text())
        pct = lambda t: f"{sum(r['v']=='correct' for r in rows if t in (r['type'],'all'))}/{sum(t in (r['type'],'all') for r in rows)}"
        stats[name] = {
            "Accuracy, all 25": pct("all"), "Easy": pct("easy"), "Hard": pct("hard"),
            "Correct refusals": pct("unanswerable"),
            "Made something up": f"{sum(r['v']=='made_up' for r in rows)}/25",
            "Refused an answerable question": sum(r["v"] == "refused" and r["type"] != "unanswerable" for r in rows),
            "Right page retrieved": f"{sum(r['gold_retrieved']=='1' for r in rows)}/20",
            "Average response time (s)": f"{sum(float(r['seconds']) for r in rows)/len(rows):.2f}",
            "Peak process memory (MB)": meta["peak_rss_mb"],
            "Model memory reported by Ollama (MB)": meta["ollama_loaded_mb"]}
        data[name] = rows
    out = ["# Measurement report", "", f"Machine: {meta['machine']}", f"Model: {A.MODEL}", "",
           "Change tested: retrieval, keyword (BM25) before, hybrid (BM25 + embeddings) after.", "",
           "| Metric | Before | After |", "|---|---|---|"]
    out += [f"| {k} | {stats['before'][k]} | {stats['after'][k]} |" for k in stats["before"]]
    bad = sorted((r for r in data["after"] if r["v"] != "correct"),
                 key=lambda r: {"made_up": 0, "wrong": 1, "refused": 2}.get(r["v"], 1))[:3]
    out += ["", "## Three worst failures (after)"]
    for r in bad:
        if r["type"] == "unanswerable":
            cause, fix = "Answered a question the document cannot answer.", "Refuse when retrieval scores are low; verify the answer's words appear in the passage."
        elif r["gold_retrieved"] != "1":
            cause, fix = "Retrieval missed the right page.", "Add course name and code to every chunk; add a reranker."
        else:
            cause, fix = "Right page retrieved, model misread it.", "Extract tables with layout kept, or try a 4B-class model under the limit."
        out += ["", f"**Q{r['id']}: {r['question']}**", f"- Expected: {r['expected']}",
                f"- Got: {r['answer']}", f"- Cause: {cause}", f"- Next fix: {fix}"]
    if len(bad) < 3:
        out += ["", f"Only {len(bad)} failures were recorded. Name the slowest answers as the other weaknesses."]
    out += ["", "Grading: keyword match, then hand review of the 'manual' column in the CSV files."]
    (HERE / "report.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))

if __name__ == "__main__":
    import urllib.request
    A.post_get = lambda path: json.load(urllib.request.urlopen(A.OLLAMA + path))
    if "--rescore" not in sys.argv:
        for name, mode in RUNS:
            run(name, mode)
    report()
