# Verify outputs from NVIDIA NOCA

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

[Return to AgentProof](../README.md)
