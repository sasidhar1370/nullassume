# BriefReady — Team NullAssume

**Zero-Assumption Project Brief Compiler** turns an informal client request into a source-backed project brief, a visible list of open decisions, and clear questions to take back to the client.

**Live demo:** [nullassume.vercel.app](https://nullassume.vercel.app/)

## Test It in 60 Seconds

1. Open [nullassume.vercel.app](https://nullassume.vercel.app/).
2. Click **Neighborhood Bakery** to load a sample brief.
3. Click **Compile**, check the visible Mode Badge (`Gemini Verified` or `Offline Rule Fallback`), then edit a question or checklist item and copy the client-ready result.

## The problem

Early client messages often combine vague goals (“make it modern”), loose timing (“ASAP”), and incomplete scope. Those gaps can turn into scope creep, missed expectations, and avoidable rework. A raw LLM summary can make the brief look complete while quietly inventing a deadline, technology choice, or budget. BriefReady keeps evidence and uncertainty visible: confirmed statements retain a verbatim source quote, and unresolved decisions remain questions instead of being filled in by guesswork.

## How it works

1. A FastAPI endpoint accepts the brief and sends it to the Google GenAI Interactions API when credentials are configured. Production failover order is `gemini-3.5-flash-lite` primary -> `gemini-4-hydrogen` -> `gemini-3.8-flash`. If the provider is unavailable, deterministic Python rules compile an offline brief immediately.
2. The six-stage deterministic verification gate checks every extraction:
   - **Verbatim quote span verification:** confirms exact contiguous evidence and records Python Unicode codepoint offsets.
   - **Vagueness checks:** downgrades subjective wording and sweeps the original message for vague terms the extractor omitted.
   - **Contradiction guard:** identifies conflicting numeric budgets and currency alternatives.
   - **Claim-scope guard:** flags technical scope claims that are missing from the source quote.
   - **Dependency rule engine:** surfaces missing universal decisions and context-specific gaps.
   - **Provenance locking:** distinguishes `Client Confirmed`, `To be confirmed`, and `User Edited` information.
3. The compiler produces the brief sections, deliverables checklist, prioritized client questions, and verification statistics from verified evidence.

## Security and reliability

- The extraction instructions treat the client message as source material and prohibit invented requirements; the deterministic quote and scope checks act as a verification boundary against unsupported or prompt-injected claims.
- Browser-rendered user content is inserted with `textContent`, avoiding unsafe HTML interpretation.
- Evidence highlighting converts Python codepoint offsets to JavaScript codepoint slices, keeping emoji and other supplementary Unicode characters aligned.
- Drafts persist locally in `localStorage`; API keys remain server-side and are never returned by the health endpoint.
- Provider timeouts, key rotation, model failover, and the offline rules path keep analysis available when Gemini is slow or unavailable.
- Privacy: Inputs are not stored in a database; free-tier Gemini API requests may be subject to Google’s standard free-tier review terms, so use Offline Fallback for confidential text.

## Run locally

From the repository root:

```bash
git clone https://github.com/sasidhar1370/nullassume.git
cd nullassume
python -m venv .venv
```

Activate the environment (`.venv\\Scripts\\Activate.ps1` in PowerShell, or `source .venv/bin/activate` on macOS/Linux), then install and configure:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add a Gemini key if you want live model extraction. Leaving the key blank uses offline rule fallback.

```bash
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; `/` serves the local app and `/api/health`, `/api/samples`, and `/api/analyze` serve the backend endpoints.

Run the automated suite with:

```bash
python -m pytest -v
```

## Environment variables

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEYS` | Comma-separated keys for rotation. Keep secrets in local environment or deployment settings. | Empty |
| `GEMINI_API_KEY` | Optional single Gemini key. | Empty |
| `GEMINI_MODEL` | Primary Gemini model. | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODELS` | Comma-separated models attempted after the primary. | `gemini-4-hydrogen,gemini-3.8-flash` |
| `GEMINI_TIMEOUT_SECONDS` | Per-attempt provider timeout inside the frontend’s 50-second whole-request fetch budget. | `14` seconds |

Never commit `.env` or paste API keys into issues, logs, or source files. The repository’s `.gitignore` excludes local environment files.

## Built-in verification examples

The sample set includes a vague consulting website request, a bakery with online ordering and an incomplete launch target, and a college event portal with named pages, an admin dashboard, and an explicit budget. These examples exercise vague-term detection, dependency questions, literal extraction, and evidence spans. You can also send a custom request to `POST /api/analyze` with `force_fallback: true` to inspect the offline rules path.

## Round 2 roadmap

1. Client Reply Diff Loop & Printable Sign-Off Summary (v1 -> v2 Verification)
2. Client-Ready Exports (PDF, Notion/Jira-compatible Markdown/CSV), Follow-Up Tone Presets & Client-Side PII Masking
3. Domain Presets & Granular Scope-Readiness Scoring
