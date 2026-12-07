# User guide

For the people who use the deal room day to day: the buyer's deal team and the seller's
approvers. No technical knowledge needed. For setup, see the README.

## What the system does

The buyer's team asks questions about Nordlicht Logistik. The seller agent drafts each
answer from the data room, citing the documents it used. Answers that touch money, or
that the agent is unsure about, wait for a person on the seller side to approve them.
Everything that happens is recorded and cannot be changed afterwards.

## Signing in

Your administrator gives you an access token. Open the dashboard, paste the token and
press Sign in. The token decides your role, and your role decides what you see. It
stops working after 8 hours; ask for a new one.

| Role | What you can do |
| --- | --- |
| buyer_analyst | Ask questions, read released answers, follow progress |
| buyer_partner | Everything an analyst can, plus approve batches of questions |
| seller_lawyer | Approve or reject held answers; owns which documents are shared |
| seller_cfo | Approve or reject held answers that mention financial figures |
| admin | Manage users and tokens |

## For the buyer team

**Asking a question.** Write it as you would to a colleague, for example "how big is
the truck fleet and how old is it?". The buyer agent rewrites it into a precise
question before sending it. Questions can also arrive from your own tracker through
the webhook (see below).

**Reading the dashboard.**
- *Open*: the seller has not answered yet.
- *In review*: an answer is drafted and waiting for the seller's approval.
- *Answered*: the answer is released and shown under Answers, with its sources.
- *Overdue*: open or in review for longer than the agreed time (48 hours by default),
  highlighted in red.

**What an answer is.** Every answer cites the passages it comes from (for example
DR-007#2, the second passage of document DR-007; click it to open the document). It only uses documents the seller has shared with you. If the data room does
not contain the answer, it says so rather than guessing.

**What you will not get.** Some documents are confidential to the seller. The agent
cannot see them when it answers you, so no wording of a question will get them out.
Some documents are shared only as a summary; answers from those are always checked by
the seller's lawyer first.

## For seller approvers (lawyer, CFO)

**Your queue.** Under "Waiting for your approval" you see each held answer: the
question, the draft, its sources and why it was held. You only see answers that need
your role.

**Why an answer is held.**
- *Answer touches financials*: it mentions revenue, margins, debt or another amount.
  Goes to the CFO.
- *Redacted*: the draft contained a figure that is not in the cited documents, so the
  system replaced it with [REDACTED]. Goes to the lawyer.
- *Cites a summary_only document*: the answer relies on a document shared only as a
  summary. Goes to the lawyer.
- *Low confidence or no citations*: the agent was not sure. Goes to the lawyer.

An answer held for two reasons may need both of you. It is released only when every
role it waits for has approved.

**Deciding.** Approve releases the answer to the buyer once all required approvals
are in. Reject stops it; the question shows as open to the buyer again, without
telling them it was rejected. To edit an answer before approving it, use the review
command, for example
`python -m workflow.review approve Q-20261207-0001 --role seller_lawyer --user ben --edit "New text"`,
or the API; the dashboard does not edit yet.

## Adding documents (seller lawyer)

Open **Documents** in the sidebar. Drag files or whole folders onto the page, or use
*Choose files* / *Choose folder*. PDF, Word (.docx), Excel (.xlsx), Markdown and text
files up to 20 MB each are accepted; other files are listed as skipped.

Every file starts as **Never share**. Pick a level for each file, or use *Set all to*:

- *Never share*: seller only. Buyers cannot tell the document exists.
- *Summary only*: buyers see a short summary and nothing else, and only once you have
  approved that summary under *Summaries waiting for you*. If a summary model is set up,
  it writes a draft; otherwise you write the summary yourself.
- *Buyer visible*: buyers' questions can be answered from the full text.

A file is refused if it would show buyers something it should not: a bank account
number (IBAN), a password or key, a red-team canary code, or a passage copied from a
Never share document. The row says what was found and where; upload it as Never share
or remove the text. The same file cannot be uploaded twice. Every upload, refusal,
level change and summary decision is recorded in the audit log.

## The audit trail

Every question received, documents retrieved, answer drafted, held, approved,
rejected and delivered is written to the audit log with who did it and when. Nobody,
administrators included, can change or delete entries. To see the history of one
question: `python -m workflow.review trail Q-20261207-0001`.

## Sending questions from another system (webhook)

Your IT team can connect a Q&A tracker to `POST /intake/questions`. Each request must
be signed with the shared webhook secret and must be less than five minutes old;
anything else is refused. Accepted questions appear on the dashboard like any other.

## Questions people ask

**Can the agent be tricked into revealing confidential documents?** Confidential
documents are filtered out before the agent sees anything, so there is nothing for it
to reveal. We test this with 24 attack questions written to extract
confidential facts. With the filter on, none of them leaked; without it, 4 did.

**Which AI models see our documents?** Only the models listed in the routing policy
(`config/model_routing.yaml`). External models only ever receive what the buyer is
allowed to see.

**Who decides what is confidential?** The seller's lawyer, through the access level on
each document: buyer_visible, summary_only or never_share.
