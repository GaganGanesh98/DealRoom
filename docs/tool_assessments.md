# Tool assessments

Same one-page template every time, so verdicts can be compared. The case task for
both: answering buyer due-diligence questions from a confidential data room, as in this
project. Facts checked on 7 December 2026 against the vendors' own pages (linked).
"Today's time cost" is left open until the practitioner interviews give a baseline.

---

## 1. OpenRouter (hosted model router) vs LiteLLM (our router, run by us)

| Question | Answer |
| --- | --- |
| Which real case task does it help? | Trying many models quickly when choosing the drafting model for Q&A answers. One API key reaches hundreds of models, so a model comparison needs no new provider accounts. Today's time cost of the task: to be measured. |
| Does it beat what we already have? | Not run side by side yet. On paper: LiteLLM already gives one interface to many providers, runs inside our code, and enforces our routing policy before any call. OpenRouter adds breadth and one bill, but it is a second company in the data path. Test plan: run `python -m evals.compare_models` with the same two models direct and via OpenRouter (LiteLLM supports `openrouter/` model names), 10 golden questions each, compare quality, latency and cost. |
| Is it allowed with client data? | Not on the Standard plan. OpenRouter does not store prompts by default and training use is opt-in, but some endpoints keep data for abuse checks unless you select "ZDR only" ([data collection](https://openrouter.ai/docs/guides/privacy/data-collection)). EU in-region routing (`eu.openrouter.ai`) is only on Business and Enterprise ([pricing](https://openrouter.ai/pricing)). Each underlying provider has its own terms, so the review is per provider, not once. |
| What does it cost at team scale? | Model list price plus a 5.5% fee on credit purchases (Standard) or 8% (Business); BYOK is free up to $25,000 of list-price use a month, then 5% ([pricing](https://openrouter.ai/pricing)). For a team spending €2,000 a month on models: about €110 to €160 a month in fees. LiteLLM is open source and costs only the server it runs on. |
| How hard is adoption? | Easy technically: an API key, and LiteLLM can call it, so no code change. The work is the data review: Business plan for EU routing, ZDR setting, and checking each provider it may route to. SSO only on Enterprise. |
| Verdict | **Pilot for model scouting on synthetic data only.** Keep LiteLLM as the router for anything touching client data. What would change it: a Business or Enterprise contract with EU routing and ZDR enforced at organisation level, plus a provider allow-list that matches our routing policy. |

---

## 2. Langfuse Cloud (EU) vs self-hosted Langfuse, for tracing agent runs

| Question | Answer |
| --- | --- |
| Which real case task does it help? | Debugging and costing the agents: why an answer was held, which documents were retrieved, how long and how many tokens each step took. Today's time cost: without traces, finding why one answer went wrong means rerunning it with print statements. |
| Does it beat what we already have? | Yes for debugging. This project already uses it (PR 12): one trace per question with retrieval, drafting and risk check as steps, and the trace id stored on every audit row. It does not replace the audit log: traces can be deleted and Hobby keeps them 30 days, so the append-only Postgres table stays the record. |
| Is it allowed with client data? | Cloud: EU region in AWS eu-west-1 (Ireland), GDPR DPA available, SOC 2 Type II and ISO 27001 audited ([security](https://langfuse.com/security)). The page does not say whether customer data is used for training; ask before client use. Self-hosted: MIT licence, data never leaves our infrastructure. Either way this project sends document ids, never document text, so traces hold far less than the data room. |
| What does it cost at team scale? | Cloud: Hobby free (50k units a month, 30-day retention), Core $29 (100k units, 90 days), Pro $199 (3 years, SSO as a $300 add-on), overage $8 per 100k units ([pricing](https://langfuse.com/pricing)). One question here is about 4 to 5 units (trace plus steps). 10 live deals × 300 questions a month ≈ 15,000 units: fits Hobby, but Core for 90-day retention. Self-hosted: server and database costs, plus someone to run upgrades. |
| How hard is adoption? | Low: two environment variables and it is on (`seller_agent/tracing.py`); off without them. Self-hosting is a Docker Compose or Helm deployment with Postgres, ClickHouse and Redis to look after. |
| Verdict | **Pilot on Langfuse Cloud EU (Core) with synthetic data now; decide cloud vs self-hosted before the first client deal.** What would change it: a written answer on training use and sub-processors (cloud), or an infra team willing to own the self-hosted stack. |

---

## Log

| Date | Tool | Verdict |
| --- | --- | --- |
| 2026-12-07 | OpenRouter | Pilot for model scouting, synthetic data only |
| 2026-12-07 | Langfuse Cloud EU | Pilot with synthetic data; decide hosting before client use |
