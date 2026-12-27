# Measurement report

Machine: Windows-11-10.0.26300-SP0, 8 GB RAM
Model: qwen3.5:2b

Change tested: prompt only (model must write the answer before the citation). Retrieval is hybrid in both runs.

| Metric | Before | After |
|---|---|---|
| Accuracy, all 25 | 5/25 | 17/25 |
| Easy | 0/10 | 7/10 |
| Hard | 0/10 | 5/10 |
| Correct refusals | 5/5 | 5/5 |
| Made something up | 0/25 | 5/25 |
| Refused an answerable question | 1 | 3 |
| Right page retrieved | 20/20 | 20/20 |
| Average response time (s) | 27.87 | 40.33 |
| Peak process memory (MB) | 2769 | 3059 |
| Model memory reported by Ollama (MB) | 2631 | 2631 |

## Three worst failures (after), reviewed by hand
1. Q1, Deep Learning credits: answered 5, correct is 3. A confident wrong number on an easy question. Likely cause: table layout is lost in text extraction. Next fix: table-aware extraction.
2. Q17, Program Elective-II in Computer Vision: answered 2645PE15, correct is 2646PE15 (Image Recognition Techniques). It used the Elective-I list. Next fix: add semester and table headings to every chunk.
3. Q18, Semester VI teaching hours: added up unrelated numbers and said 18, correct is 26. Next fix: parse the structure tables and answer totals from them.

## Notes
- Before: most answers were only a citation number. They are marked wrong, not made up.
- The prompt was fixed after seeing failures on these same 25 questions, so the after score may be optimistic.
- Grading: keyword match, then hand review.
