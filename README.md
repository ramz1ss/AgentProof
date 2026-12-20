# AgentProof

**The agent says it downloaded the invoice. Where is the PDF?**

AgentProof checks files against rules you define, then puts the evidence next to the agent's answer in a local HTML report. Built by [RAMZISS](https://github.com/ramz1ss) for use with [NVIDIA NOCA](https://github.com/NVIDIA/NOCA). Independent community project. Apache 2.0.

## Try the failure case

Python 3.10+ and the standard library are enough for the demo.

```sh
python agentproof.py demo
```

Open `proof/report.html`. The simulated agent reports success. Three fields match the invoice, but the PDF is missing. Exit code 1 is intentional. Expand a row to see the rule and file digest. Use a fresh directory for each run, e.g. `--out proof-2`.

| Evidence | Expected | Result |
|---|---|---|
| Invoice ID | 1042 | Pass |
| Total in cents | 4900 | Pass |
| Currency | USD | Pass |
| PDF | Contains a PDF header | **Fail** |

## Check a NOCA task

1. Follow the [NOCA quickstart](https://github.com/NVIDIA/NOCA/blob/main/hosted_docs/docs/quickstart/index.mdx) to set up a native sandbox and linked target. Use a new task ID and an empty target output directory. Keep the rules on the host.
2. Run a task like the one below. Review any pending approvals in NOCA. Wait for completion.
3. Copy the resulting files from the target VM into an empty local `evidence/` directory using your trusted transfer method. Check that the copy is complete. AgentProof reads local files and never initiates a VM transfer.
4. Run the verifier from the host with the same sandbox and task ID.

```sh
noca task start demo --task-id invoice-1042 --query 'Create invoice.json with numeric id 1042, amount_cents 4900 and currency USD, and export a matching invoice.pdf. Save both in ~/invoice-1042/.'
# After completion and transfer
python agentproof.py noca --sandbox demo --task-id invoice-1042 --root evidence --rules examples/rules.json --out reports/1042
```

The adapter calls [NOCA task status, result and events](https://github.com/NVIDIA/NOCA/tree/main/examples/demos). It accepts a single top-level JSON state or status field, or a standalone line such as `State: completed` or `Status: succeeded`. Unknown formats stop verification. The adapter has been tested with simulated CLI responses. Live NOCA validation is pending.

## Write your own checks

Start with [rules.json](examples/rules.json). Each rule needs a relative path and a kind. All checks must pass.

| Kind | Extra fields | What it checks |
|---|---|---|
| file | None | Nonempty regular file |
| contains | text | Exact UTF-8 byte sequence |
| json | key, equals | Top-level JSON value with matching type |
| sha256 | digest | Lowercase SHA-256 matching a trusted reference |

Exit codes are 0 for verified, 1 for disputed completion and 2 for unavailable verification or invalid input. Outputs are report.html and report.json. The latter includes the latest 20 events requested from NOCA. Treat both as private because logs and answers may contain sensitive information.

## Scope and testing

Use a stable, read-only snapshot of the task's files, up to 16 MiB each. Checks prove only the supplied conditions. A PDF marker cannot establish the invoice amount or even that the PDF renders. Missing files may reflect a transfer problem. The verifier cannot establish who created the files. Review ambiguous outcomes before retrying tasks with side effects.

Run `python -m unittest -v` locally. GitHub Actions also runs Playwright layout checks against the simulated report. No live model or credentials are required by CI.

Made by **[RAMZISS](https://x.com/ramziss_)**.
