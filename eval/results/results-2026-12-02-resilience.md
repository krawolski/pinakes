# Pinakes evaluation, 2026-12-02T12:50:53+00:00

- Pinakes 0.1.0, commit 8509f7d
- Providers: openalex (verified 2026-12-02), crossref (verified 2026-12-02), inspire (verified 2026-12-02), semantic_scholar (verified 2026-12-02), arxiv (verified 2026-12-02), doaj (verified 2026-12-02)
- Sample limit per class: none

## Resilience test (simulated latency, recorded responses)

| Exhausted provider | Success with failover | Success without | ms/call with | ms/call without |
|---|---|---|---|---|
| none | 100.0 % | 100.0 % | 80.1 | 67.2 |
| openalex | 100.0 % | 0.0 % | 71.2 | 1.5 |
| crossref | 100.0 % | 0.0 % | 78.4 | 1.3 |
| doaj | 100.0 % | 0.0 % | 67.8 | 1.3 |
