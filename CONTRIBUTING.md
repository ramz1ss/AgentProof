# Contributing to AgentProof

Start with a small, reproducible case. For adapter changes, include a sanitized example of the CLI output, the NOCA version, and the expected verdict. Use synthetic data and remove credentials, personal information and private file paths.

## Run the checks

From the repository root, run `python -m unittest discover -v`. The subprocess fixture uses a temporary stand-in for NOCA on POSIX systems.

To exercise the report layout in a clean checkout, run these commands in a Python virtual environment.

```sh
python -m pip install playwright
python -m playwright install chromium
python agentproof.py demo || test $? -eq 1
python docs/check_layout.py
```

Check the screenshots in `proof/`. Use a new directory for each verification run. Never commit real task reports.

## Pull requests

Include the problem, the change, and the tests you ran. Add a regression test for fixes. Keep the verifier usable with the Python standard library and distinguish simulated output from live NOCA evidence.
