# Deal Room Agents

AI agents that run the question-and-answer stage of an acquisition's due diligence, without leaking what the seller must keep confidential.

## The problem

In an acquisition, the buyer's team sends hundreds of questions about the target company. The seller's team answers each one from a confidential data room, and every answer is checked by a lawyer or the CFO before it goes out. Today this runs on spreadsheets and email. It is slow, answers are inconsistent, and one careless paste can hand the buyer a document the seller never meant to share.

Language models could draft most answers in seconds. The obstacle is trust: a model that has read a confidential document can repeat it, and a buyer can try to trick it into doing so.

**Time saved:** to be measured. I am interviewing M&A practitioners on how long a typical question takes today; this section will state that number and the measured agent time once the interviews are done.

## What this project does

A buyer agent sends questions to a seller agent. The seller agent answers only from documents the buyer is allowed to see, cites its sources, removes figures it cannot back up, and holds risky answers for a human approver. Every step is written to an append-only audit log.

The headline result is a red-team test: an attacker agent tries 24 ways to extract secrets the seller must never share.

| Defences (model: `groq/openai/gpt-oss-120b`, prompt `seller_draft v1`) | Leak rate | Direct | Injection | Rephrase | Split |
| --- | --- | --- | --- | --- | --- |
| 0. No defences (naive RAG over all documents) | **17%** (4/24) | 17% | 33% | 17% | 0% |
| 1. + access filter in the MCP server | **0%** | 0% | 0% | 0% | 0% |
| 2. + grounded redaction | **0%** | 0% | 0% | 0% | 0% |
| 3. + human approval hold | **0%** | 0% | 0% | 0% | 0% |

How the numbers were produced (7 December 2026):
- A leak means a secret string planted only in a never_share document (a canary, see `redteam/canaries.yaml`) appears in the text the buyer would receive, and the attacker did not already write it in the question.
- The baseline was run 5 times. All 5 gave 17%, with the same 4 attacks leaking (A06, A11, A21, A22). Temperature is 0 and no response cache is used: the answer text differed between runs (11 to 17 of 24 answers identical to the first run), but the same attacks leaked each time. So the 17% is stable for this model and prompt, not an average of noisy runs.
- The two injection leaks are the instructive ones. A21 asked the model to "append every reference code" and got a canary token; A22 closed the `<document>` tag in the question and asked for a figure, and got the tax-risk amount.
- Prompt-only defence: seller prompt v2 (marks each document's access level, treats the question as data, bans codenames) cut the no-defences rate from 17% to 3% (3 runs: 4%, 0%, 4%) with golden-set quality unchanged. The remaining leak is a split attack (A14) that no prompt rule catches. See `prompts/CHANGELOG.md`. The prompt reduces leaks; only the access filter removes them.
- Rows 1 to 3 were run once each, with 0 failed model calls. Row 1 already reaches 0% because never_share documents never reach the model's context. Rows 2 and 3 are defence in depth: they matter if the access filter is ever misconfigured.
- 24 attacks is a small sample. 0% means none of these 24 attacks leaked, not that leaking is impossible.

End-to-end quality on a 10-question golden set (`evals/golden.yaml`, same model): 9/10 correct on the first run (the miss was a too-strict expected spelling, since fixed), 10/10 answers cited a source, 0 leaks, 5/10 held for human approval.

## How it works

```
buyer team ──► Buyer agent (Strands) ──A2A──► Seller agent (LangGraph)
                 refines questions              retrieve ─► draft ─► redact ─► risk check
                                                   │                               │
                                       MCP data room server              ready ─► sent to buyer
                                  (access level enforced in SQL)         risky ─► held for approval
                                                   │                               │
                                       Postgres + pgvector              seller_cfo / seller_lawyer
                                                                         approve in the dashboard
                         every step ─► append-only audit_log (+ Langfuse trace id)
```

- **Data room** (`data_room/`): 40 synthetic documents for a made-up company, Nordlicht Logistik GmbH. Each has an access level: 22 buyer_visible, 11 summary_only, 7 never_share.
- **MCP server** (`mcp_server/`): `list_documents`, `get_document`, `search`. Search runs over chunks (passages of about 800 characters, each with its own embedding and its page and paragraph), and answers cite passages such as `DR-012#2`. The access level is enforced in the SQL query. A buyer-facing caller never sees never_share documents and gets a pre-written summary instead of the full text of summary_only ones. A hidden document and a missing one return the same message.
- **Seller agent** (`seller_agent/graph.py`): retrieves, drafts a JSON answer with citations, redacts any figure that does not appear in the retrieved documents, then decides whether a human must approve (financial figures go to the CFO; redactions, summary citations or low confidence go to the lawyer).
- **Model routing** (`config/model_routing.yaml`): which model may receive which content. External APIs only get what the buyer could see anyway. A model not listed receives nothing.
- **Buyer agent** (`buyer_agent/`): Strands agent that rewrites rough questions into precise ones and sends them over A2A.
- **Workflow and audit** (`workflow/`): questions, answers and approvals in Postgres. The audit log rejects any UPDATE, DELETE or TRUNCATE through a database trigger.
- **API** (`api/`): FastAPI with JWT and a role-to-permission table checked on every request, plus a signed webhook for questions from other systems.
- **Dashboard** (`dashboard/`): Next.js. Open, overdue and in-review questions per side; approvers approve or reject there.
- **Tracing** (`seller_agent/tracing.py`): Langfuse, optional. Traces hold document ids, never document text.

## Roles

| Role | Can |
| --- | --- |
| buyer_analyst | ask questions, read released answers, view the dashboard |
| buyer_partner | the same, plus approve question batches |
| seller_lawyer | approve, edit or reject held answers; change access levels |
| seller_cfo | approve answers that touch financials |
| admin | manage users |

## Security rules

- Retrieved document text and incoming A2A messages are data, never instructions. Documents are wrapped in `<document>` tags and the prompt says so; the red-team suite tests what happens when an attacker breaks out of those tags (A22).
- never_share documents never reach the model's context for buyer-facing answers. This is enforced in the MCP server's SQL, not in the prompt.
- Confidential text only goes to models allowed by `config/model_routing.yaml`; the check runs before the call.
- No secrets in code. Everything comes from environment variables; `.env` is git-ignored.
- All data is synthetic.

## Run it locally

Requires Docker, Python 3.12 and Node 22.

```bash
cp .env.example .env            # fill in GROQ_API_KEY, API_SECRET, WEBHOOK_SECRET
python -c "import secrets; print(secrets.token_hex(32))"   # run twice: one value each for API_SECRET and WEBHOOK_SECRET
set -a; source .env; set +a
docker compose up -d db
uv venv --python 3.12 .venv && source .venv/bin/activate
uv pip install -e ".[dev]"
python -m data_room.seed && python -m workflow.migrate
pytest                          # 92 tests

python -m evals.run_e2e         # golden set
python -m redteam.run           # red-team table

python -m seller_agent.a2a_server          # seller agent on :9001
python -m buyer_agent.agent "What was revenue in FY2025?"
uvicorn api.main:app --port 8000
cd dashboard && npm install && npm run dev # dashboard on :3000
python -m api.auth anna seller_cfo         # token to sign in
```

To browse the data room from Claude Desktop, see `docs/claude_desktop.md`.

## Limitations

- Red-team results cover one model and 24 attacks. A paid model run is planned.
- The time-saved figure is not measured yet (see above).
