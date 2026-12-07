"""Command line for approvers until the dashboard exists.

python -m workflow.review list --role seller_cfo
python -m workflow.review approve Q-20261207-0001 --role seller_cfo --user anna
python -m workflow.review approve Q-20261207-0001 --role seller_lawyer --user ben --edit "New text"
python -m workflow.review reject Q-20261207-0001 --role seller_lawyer --user ben
python -m workflow.review trail Q-20261207-0001
"""

import argparse
import os

from workflow.store import WorkflowStore


def main() -> None:
    parser = argparse.ArgumentParser(prog="workflow.review")
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--role", required=True)
    for name in ("approve", "reject"):
        p = sub.add_parser(name)
        p.add_argument("question_id")
        p.add_argument("--role", required=True)
        p.add_argument("--user", required=True)
        if name == "approve":
            p.add_argument("--edit", help="replace the draft with this text")
    trail = sub.add_parser("trail")
    trail.add_argument("question_id")
    args = parser.parse_args()

    store = WorkflowStore(os.environ["DATABASE_URL"])
    if args.command == "list":
        for a in store.pending(args.role):
            print(f"{a.question_id}  {a.question}\n  draft: {a.draft}\n"
                  f"  sources: {', '.join(a.citations)}  reasons: {'; '.join(a.reasons)}\n")
    elif args.command == "trail":
        for actor, role, action, docs in store.audit_trail(args.question_id):
            print(f"{action:28} {actor} ({role}) {' '.join(docs)}")
    else:
        status = store.decide(args.question_id, args.user, args.role,
                              approve=args.command == "approve",
                              edited_answer=getattr(args, "edit", None))
        print(f"{args.question_id}: {status}")


if __name__ == "__main__":
    main()
