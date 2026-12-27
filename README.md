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
`python evaluate.py` writes report.md (accuracy, time, memory, made-up rate, before/after, three worst failures).
Then open results_before.csv and results_after.csv, read every answer, and put correct / wrong / made_up / refused
in the `manual` column where the automatic grade is wrong. Run `python evaluate.py --rescore`.

## Design
PDF text per page -> 900-character chunks (150 overlap) -> top 4 passages -> model answers and cites one.
Before: BM25 keyword search. After: BM25 + local embeddings, merged by reciprocal rank fusion. Nothing else changes.
The page number is the PDF page, which matches the "Page N of 87" header.

## Limits
- No results ship with this package: they must come from your laptop.
- Tested here only with a stand-in model and dummy PDF, to check that the code runs.
- A cited page shows where the model looked, not proof that the answer is right.
- Scanned pages and complex tables may extract badly.
- The 5 "not in document" questions were checked against roughly the first 56 pages. Search pages 57-87 yourself.
- The page is local only, with no login: a prototype, not a multi-user product.
