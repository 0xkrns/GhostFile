# GhostFile

**Share the answer, not the file.**

GhostFile is a hackathon prototype that turns a confidential CSV into a temporary, policy-controlled answer service. Recipients can receive approved aggregate insights, but cannot download raw data or ask questions that disclose individuals.

## Run locally

```powershell
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000. The demo starts without cloud credentials, but sponsor features activate automatically when their `.env` variables are present.

## Demo flow

1. In **Owner Policy**, keep the minimum privacy cohort at `5` and apply the policy.
2. In **Privacy Rehearsal**, show that the single-person Executive department is risky.
3. Ask `What is the average salary by department?` to show an allowed aggregate.
4. Ask `What is the average salary in Executive?` to show small-group suppression.
5. Ask `Who earns the most?` to show identity protection.
6. Show the **GhostSeal Audit Trail** with hash-chained decision receipts.

## Project files

| File or folder | Purpose |
| --- | --- |
| `app.py` | HTTP server, deterministic privacy enforcement, sponsor calls, and audit log. |
| `templates/index.html` | GhostFile owner and recipient demo interface. |
| `static/app.js` | Calls GhostFile APIs and renders policy, review, answer, and audit states. |
| `static/style.css` | Responsive presentation styling. |
| `data/employees.csv` | Synthetic payroll data; never use real sensitive information in the demo. |
| `data/audit.jsonl` | Runtime audit receipts; ignored by Git. |
| `common.py` | Shared Qwen, Daytona, and Nosana client helpers from the starter kit. |
| `GHOSTFILE_ALOOK_TEAM.md` | Ready-to-paste Alook roles, prompts, endpoint map, and demo hand-off. |
| `04_alook.md` | Starter-kit instructions for Alook. |
| `.env.example` | Sponsor-key template; copy it to `.env` and never commit `.env`. |

## API endpoints

| Endpoint | Method | What it does |
| --- | --- | --- |
| `/` | `GET` | Serves the GhostFile demo UI. |
| `/api/overview` | `GET` | Returns the current policy, detected risks, and sponsor status. |
| `/api/policy` | `POST` | Updates the minimum privacy cohort and optionally asks Qwen to explain it. |
| `/api/query` | `POST` | Runs GhostGuard review, deterministic enforcement, and approved-query execution. |
| `/api/audit` | `GET` | Returns recent SHA-256 hash-chained decision receipts. |

## Sponsor integration

### Daytona — isolated execution

For an approved aggregate query, GhostFile creates a sandbox, runs the approved aggregate payload, and deletes the sandbox.

```env
DAYTONA_API_KEY=your-daytona-key
```

### Qwen Cloud — policy copilot

When the owner applies a policy, Qwen can produce a concise explanation.

```env
QWEN_API_KEY=your-qwen-key
QWEN_MODEL=qwen-plus
```

### Nosana — GhostGuard reviewer

Nosana runs an independent model that reviews every recipient question for privacy risk. GhostFile still uses deterministic rules as the final access-control authority.

```env
NOSANA_API_KEY=nos_your-key
NOSANA_BASE_URL=https://inference.nosana.com/v1
NOSANA_MODEL=qwen/qwen3.8-27b
```

### Alook — agent collaboration

After starting Alook, create the `#ghostfile-control-room` channel and add the Policy Agent, GhostGuard Agent, Reviewer Agent, and Demo Agent from `GHOSTFILE_ALOOK_TEAM.md`.

```powershell
npx @alook/app onboard
```

## Privacy model

GhostFile does not allow an LLM to authorize access. A model may propose or review a policy, but the deterministic application code enforces aggregate-only results, blocked direct identifiers and raw exports, a minimum group-size threshold, blocked individual requests, and an append-only hash-chained audit trail.

## Important note

This is a demo prototype, not a production data-security system. Use only synthetic data for the hackathon. A production version would require authentication, authorization, encrypted storage, a durable database, comprehensive query parsing, rate limiting, and independent security review.
