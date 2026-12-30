# wafer-test-analytics

**[Live demo](https://gerardrecinto.github.io/wafer-test-analytics/)**

[![ci](https://github.com/gerardrecinto/wafer-test-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/gerardrecinto/wafer-test-analytics/actions/workflows/ci.yml)

Yield, fail Pareto and parameter drift over wafer sort data, plus plain-language questions that map to fixed read-only queries. All data is synthetic: 8 lots, 6 wafers each, generated from a fixed seed. Nothing comes from a real fab.

## Run it

Python 3.11 or newer.

```bash
git clone https://github.com/gerardrecinto/wafer-test-analytics
cd wafer-test-analytics
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m wafertest serve
```

Open http://127.0.0.1:8000. API docs are at `/docs`. Port taken: `python -m wafertest serve 8001`.

```bash
curl "http://127.0.0.1:8000/api/drift?param=iddq"
curl -X POST http://127.0.0.1:8000/api/ask -H "Content-Type: application/json" \
  -d '{"question": "pareto for lot 3 wafer 4"}'
```

## What to look for

Three things are planted in the data: IDDQ creeps up from lot L05, wafer L03 W04 has an edge ring of speed fails, and tester T2 reads Vth 4 mV high.

## How a question is answered

```mermaid
flowchart LR
  Q[question] --> P{model configured?}
  P -- yes --> M[model picks intent and values] --> V[allowlist]
  P -- no --> R[regex rules] --> V
  M -. rejected .-> R
  V --> S[fixed SQL, bound values] --> D[(SQLite, read-only)]
```

The rules refuse what they can't answer: unknown lots, two lots at once, time ranges, comparisons and negations. Every answer says how it was read and who parsed it.

## Optional model

Off by default. Point it at any OpenAI-style chat completions endpoint:

```bash
WAFER_LLM_URL=http://127.0.0.1:11434/v1/chat/completions WAFER_LLM_MODEL=your-model python -m wafertest serve
```

`WAFER_LLM_KEY` adds a bearer token. The model gets the question and the allowed values, never die data. A reply that is not exactly an allowed intent with allowed values is dropped, and the rules run instead. The tests use a fake endpoint: no real model has been run against this.

## Tests

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
```

Covers injection attempts, writes on the read-only connection, bad model replies, Python and browser engine parity (needs node), and the page at 320, 390 and 1280 px with reduced motion.

After changing the generator, run `python -m wafertest export` to refresh the demo snapshot.

## Trade-offs

| chose | over | costs | flip when |
|---|---|---|---|
| intent plus allowlisted values | text to SQL | only four question shapes | users need ad hoc joins, behind a read replica with row limits |
| regex rules as the default | a model by default | brittle wording | real questions miss the rules often enough to log and count |
| SQLite | PostgreSQL | one writer, one host | data arrives continuously or outgrows one disk |
| JavaScript copy of the queries for Pages | Python in the browser (Pyodide) | two engines, held together by a parity test | the query set grows past what the test can cover |
| no chart library | a chart library | bars only: no control charts or wafer map | those views are needed |
| drift as mean shift in baseline die sigma | SPC rules on wafer means | one 0.5 sigma threshold, no run rules or false alarm rate | it would gate real lots |

## Limits

No auth, rate limit or TLS: it binds to 127.0.0.1. The first 3 lots are assumed to be a good baseline. The model adapter is synchronous with a 20 s timeout. A model can pick the wrong allowed values, so check the "read as" line.

MIT
