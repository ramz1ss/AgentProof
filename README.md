<div align="center">

<img src="docs/banner.webp" width="100%" alt="AgentProof — Verify what AI agents actually did. By RAMZISS.">

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-202127)](https://www.python.org/)
[![Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-99142D)](LICENSE)
[![Standard library](https://img.shields.io/badge/Runtime-Standard_library-202127)](agentproof.py)
[![Test workflow](https://img.shields.io/badge/GitHub_Actions-View_tests-99142D)](https://github.com/ramz1ss/AgentProof/actions/workflows/test.yml)

[Quick start](#quick-start) · [NOCA setup](docs/noca.md) · [Rules](#write-your-own-checks) · [Example report](docs/example.json) · [Contributing](CONTRIBUTING.md)

</div>

**The agent says it downloaded the invoice. Where is the PDF?**

AgentProof compares an AI agent’s completion claim with files you collect from its workspace. You define the checks. AgentProof records each result, the file digest when available, and the agent’s answer in HTML and JSON.

This independent project includes an adapter for [NVIDIA NOCA](https://github.com/NVIDIA/NOCA). The adapter has been tested with simulated CLI responses. Live validation is still pending.

## Quick start

Run the demo with Python 3.10 or later. It needs no model, API key, or package installation.

```sh
git clone https://github.com/ramz1ss/AgentProof.git
cd AgentProof
python agentproof.py demo
```

Open **`proof/report.html`** in your browser. The demo deliberately exits with code **1** because the simulated agent claims it downloaded a file that is missing. To run again, choose a fresh directory with `--out proof-2`.

## Example report

> **Completion disputed** · 3 of 4 checks passed<br>
> Simulated agent · “Invoice 1042 was saved and the PDF downloaded.”

| Evidence | Expected | Observed | Verdict |
|---|---|---|---|
| Invoice ID | 1042 | 1042 | ✅ Pass |
| Amount in cents | 4900 | 4900 | ✅ Pass |
| Currency | USD | USD | ✅ Pass |
| PDF export | Contains `%PDF-` | Missing file | ❌ Fail |

[Inspect the JSON](docs/example.json) · [Download the HTML report](https://github.com/ramz1ss/AgentProof/raw/main/docs/example.html) · [View the rules](examples/rules.json)

## Verify a NOCA task

After the task finishes, copy the outputs from the target VM into a fresh local folder. See the [NOCA setup guide](docs/noca.md) for a complete example and the expected status format.

```sh
python agentproof.py noca --sandbox demo --task-id invoice-1042 --root evidence --rules examples/rules.json --out reports/1042
```

| Exit code | Meaning | Recommended action |
|---|---|---|
| `0` | Every rule passed | Continue if the rules cover the intended outcome. |
| `1` | At least one check failed | Review the files and transfer before retrying the task. |
| `2` | Verification unavailable | Check task state, arguments, CLI access and output directory. |

## Write your own checks

Start with [rules.json](examples/rules.json). Each rule needs a relative path and a kind. All checks must pass.

| Kind | Extra fields | What it checks |
|---|---|---|
| file | None | Nonempty regular file |
| contains | text | Exact UTF-8 byte sequence |
| json | key, equals | Top-level JSON value with matching type |
| sha256 | digest | Lowercase SHA-256 matching a trusted reference |

Outputs are report.html and report.json. The latter includes the latest 20 events requested from NOCA. Treat both as private because logs and answers may contain sensitive information.

## What a pass means

Use a stable, read-only snapshot of the task's files, up to 16 MiB each. Checks prove only the supplied conditions. A PDF marker cannot establish the invoice amount or even that the PDF renders. Missing files may reflect a transfer problem. The verifier cannot establish who created the files. Review ambiguous outcomes before retrying tasks with side effects.

## Development

Run `python -m unittest -v` locally. GitHub Actions also runs Playwright layout checks against the simulated report. No live model or credentials are required by CI.

---

Made by **[RAMZISS](https://x.com/ramziss_)**.
