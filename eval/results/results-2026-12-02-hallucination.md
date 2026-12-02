# Pinakes evaluation, 2026-12-02T13:10:25+00:00

- Pinakes 0.1.0, commit ee159b2
- Providers: openalex (verified 2026-12-02), crossref (verified 2026-12-02), inspire (verified 2026-12-02), semantic_scholar (verified 2026-12-02), arxiv (verified 2026-12-02), doaj (verified 2026-12-02)
- Sample limit per class: none

## Hallucination test

| Providers | Recall (real FOUND) | Precision | Fabricated accepted | Real: FOUND / PARTIAL / NOT_FOUND / ERROR | Fabricated: FOUND / PARTIAL / NOT_FOUND / ERROR |
|---|---|---|---|---|---|
| crossref | 98.0 % | 100.0 % | 0  | 98 / 1 / 1 / 0 | 0 / 13 / 87 / 0 |
| all enabled | 98.0 % | 100.0 % | 0  | 98 / 1 / 1 / 0 | 0 / 13 / 87 / 0 |
