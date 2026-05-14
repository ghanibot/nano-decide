"""nano-decide CLI — human reviews and approves pending decisions."""
from __future__ import annotations
import argparse, json, sys


def cmd_pending(args):
    from nano_decide import DecisionQueue
    q = DecisionQueue()
    pending = q.pending()
    if not pending:
        print("No pending decisions.")
        return
    print(f"\n{'='*60}")
    print(f"  {len(pending)} DECISION(S) NEED YOUR ATTENTION")
    print(f"{'='*60}")
    for d in pending:
        import json as j
        options = j.loads(d["options"])
        ctx = j.loads(d["context"])
        print(f"\n  ID:      {d['id']}")
        print(f"  Agent:   {d['agent_id']}")
        print(f"  Question: {d['question']}")
        if ctx:
            print(f"  Context: {ctx}")
        print(f"  Options: {', '.join(options)}")
        print(f"  Default: {d['default_choice']} (on timeout)")
        print(f"  Created: {d['created_at']}")


def cmd_approve(args):
    from nano_decide import DecisionQueue
    q = DecisionQueue()
    q.approve(args.id, args.choice, args.reason or "")
    print(f"Approved: {args.id} → {args.choice}")


def cmd_reject(args):
    from nano_decide import DecisionQueue
    q = DecisionQueue()
    q.reject(args.id, args.reason or "")
    print(f"Rejected: {args.id}")


def cmd_history(args):
    from nano_decide import DecisionQueue
    q = DecisionQueue()
    records = q.history(limit=args.limit)
    for d in records:
        print(f"  [{d['status']:8}] {d['id']}  {d['agent_id']}: {d['question'][:60]}")
        if d["choice"]:
            print(f"             → {d['choice']}")


def cmd_stats(args):
    from nano_decide import DecisionQueue
    q = DecisionQueue()
    print(json.dumps(q.stats(), indent=2))


def main():
    p = argparse.ArgumentParser(prog="nano-decide")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("pending", help="List pending decisions").set_defaults(func=cmd_pending)

    pa = sub.add_parser("approve", help="Approve a decision")
    pa.add_argument("id")
    pa.add_argument("choice")
    pa.add_argument("--reason", default="")
    pa.set_defaults(func=cmd_approve)

    pr = sub.add_parser("reject", help="Reject a decision")
    pr.add_argument("id")
    pr.add_argument("--reason", default="")
    pr.set_defaults(func=cmd_reject)

    ph = sub.add_parser("history", help="Show decision history")
    ph.add_argument("--limit", type=int, default=20)
    ph.set_defaults(func=cmd_history)

    sub.add_parser("stats", help="Decision stats").set_defaults(func=cmd_stats)

    args = p.parse_args()
    if not args.cmd:
        p.print_help(); sys.exit(0)
    args.func(args)


if __name__ == "__main__":
    main()
