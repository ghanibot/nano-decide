# nano-decide

**Human-in-the-loop decision queue for nano-eco.**

Agents run autonomously — but some decisions need human approval before proceeding. nano-decide is the bridge: agents flag decisions, humans approve or reject, agents continue.

## Install

```bash
pip install nano-decide
```

## Agent side

```python
from nano_decide import DecisionQueue

q = DecisionQueue()

# Blocking — agent waits for human (up to 1 hour, defaults to "reject")
choice = q.ask(
    agent_id="finance",
    question="Approve $50,000 Q3 marketing budget?",
    options=["approve", "reject", "reduce_to_25k"],
    default_choice="reject",
    context={"current_budget": "$120k", "Q2_spend": "$48k"},
    timeout_secs=3600,
)

if choice == "approve":
    release_budget(50000)
elif choice == "reduce_to_25k":
    release_budget(25000)
else:
    log("Budget rejected by human.")

# Non-blocking — agent fires and checks later
decision_id = q.flag(agent_id="ceo", question="Expand to EU market?",
                      options=["yes", "no", "wait_q4"])
# ... do other work ...
result = q.get_result(decision_id)  # None if still pending
```

## Human side (CLI)

```bash
# See what needs your attention
nano-decide pending

# Approve
nano-decide approve dec_abc123 approve --reason "Budget looks good"

# Reject
nano-decide reject dec_abc123 --reason "Too risky right now"

# History
nano-decide history --limit 20

# Stats
nano-decide stats
```

## nano-os Dashboard integration

Pending decisions appear in the **"Human Decisions Needed"** panel in the nano-os web dashboard. One click to approve or reject without touching the CLI.

## Timeout behavior

If no human responds within `timeout_secs`, the decision resolves to `default_choice` automatically. The org never gets stuck waiting.

| Status | Meaning |
|---|---|
| `pending` | Waiting for human |
| `decided` | Human approved with a choice |
| `rejected` | Human explicitly rejected |
| `timeout` | Expired → resolved to default_choice |
