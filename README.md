# Offline syllabus assistant

Model: Qwen3.5-2B (`qwen3.5:2b` in Ollama; about 2.3B parameters, Apache 2.0). No paid API, no cloud model.
Document: PICT Pune, T.Y. B.Tech AI & Data Science syllabus, AY 2026-27, 87 pages
https://pict.edu/time_table_syllabus/AIDS/TY_BTech_AI-DS_26-27.pdf

## Run (internet needed only for this setup)
1. Install Ollama from https://ollama.com
2. `ollama pull qwen3.5:2b` and `ollama pull nomic-embed-text`
3. `pip install -r requirements.txt`
4. `python assistant.py` then open http://127.0.0.1:8000 (the PDF downloads on first run)
5. Turn Wi-Fi off and ask again. It still works.

## Measure
See report.md for results. Change tested: prompt only, with hybrid retrieval in both runs.
An earlier keyword (BM25) run is in results_keyword_oldprompt.csv; right page retrieved was 18/20 with BM25 and 20/20 with hybrid.
`python evaluate.py` re-runs the current version (the "after" run).

## Design
PDF text per page -> 900-character chunks (150 overlap) -> BM25 + local embeddings -> top 4 passages -> model answers and cites one.
The page number is the PDF file page (printed header + 1).
## Limits
- Results in report.md were measured on an 8 GB RAM Windows laptop.
- A cited page shows where the model looked, not proof that the answer is right.
- Scanned pages and complex tables may extract badly.
- The 5 "not in document" questions were checked against roughly the first 56 pages. Search pages 57-87 yourself.
- The page is local only, with no login: a prototype, not a multi-user product.
