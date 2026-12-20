"""Independent checks for completed NOCA tasks."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def strict_json(raw):
    def reject(value):
        raise ValueError(f"Invalid JSON number: {value}")

    return json.loads(raw, object_pairs_hook=unique_keys, parse_constant=reject)


def state(raw):
    try:
        data = strict_json(raw)
    except ValueError:
        if raw.lstrip().startswith(("{", "[")):
            return "unknown"
        matches = re.findall(r"(?im)^\s*(?:task )?(?:state|status)\s*[:=]\s*([\w-]+)\s*$", raw)
    else:
        matches = [data[k] for k in ("state", "status") if k in data] if isinstance(data, dict) else []
    if len(matches) != 1 or not isinstance(matches[0], str):
        return "unknown"
    return matches[0].lower()


def collect(target, task):
    for value in (target, task):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
            raise ValueError("Invalid sandbox or task ID")

    def read(action, *extra):
        cmd = ["noca", "task", action, target, "--task-id", task, *extra]
        return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60).stdout

    status = state(read("status"))
    if status not in ("completed", "succeeded"):
        raise ValueError(f"Task state is {status}. Check noca task status before verifying.")
    answer = read("result").strip()
    if answer in ("", "null", "{}", "[]", '""'):
        raise ValueError("Empty NOCA result")
    return dict(source="NOCA / " + target, task=task, status=status,
                result=answer, events=read("events", "--limit", "20"))


def check(root, rule):
    if not isinstance(rule, dict) or not isinstance(rule.get("path"), str):
        raise ValueError("Each rule needs a path")
    path = Path(rule["path"])
    if not path.parts or path.anchor or ".." in path.parts:
        raise ValueError("Expected a relative file path")
    kind = rule.get("kind")
    fields = {"file": set(), "contains": {"text"}, "json": {"key", "equals"},
              "sha256": {"digest"}}
    if kind not in fields or set(rule) != fields[kind] | {"kind", "path"}:
        raise ValueError(f"Invalid rule for {path}")
    for field in fields[kind] - {"equals"}:
        if not isinstance(rule[field], str) or not rule[field].strip():
            raise ValueError(f"Invalid {field}")
    if kind == "sha256" and not re.fullmatch("[0-9a-f]{64}", rule["digest"]):
        raise ValueError("Expected a lowercase 64-digit SHA-256 digest")
    item = root / path
    if not item.resolve().is_relative_to(root):
        raise ValueError("File outside evidence directory")
    row = dict(rule=rule, passed=False, detail="Missing file")
    if not item.is_file():
        return row
    with item.open("rb") as stream:
        data = stream.read(16 * 1024**2 + 1)
    if len(data) > 16 * 1024**2:
        raise ValueError("File exceeds 16 MiB")
    row["sha256"] = hashlib.sha256(data).hexdigest()
    if not data:
        row["detail"] = "Empty file"
        return row
    if kind == "file":
        ok = True
    elif kind == "contains":
        ok = rule["text"].encode() in data
    elif kind == "sha256":
        ok = row["sha256"] == rule["digest"]
    else:
        try:
            obj = strict_json(data)
        except (UnicodeError, ValueError):
            row["detail"] = "Invalid JSON"
            return row
        key = rule["key"]
        ok = (isinstance(obj, dict) and key in obj and
              json.dumps(obj[key], sort_keys=True) == json.dumps(rule["equals"], sort_keys=True))
    row.update(passed=ok, detail=f"{len(data):,} bytes · matched" if ok else "Value mismatch")
    return row


def verify(run, root, rules):
    if not root.is_dir() or not isinstance(rules, list) or not rules:
        raise ValueError("Provide an evidence directory and a nonempty rule list")
    rows = [check(root.resolve(), rule) for rule in rules]
    return dict(run=run, checks=rows, verified=all(r["passed"] for r in rows),
                checked_at=datetime.now(timezone.utc).isoformat())


def render(report):
    run = report["run"]
    rows = report["checks"]
    total = sum(r["passed"] for r in rows)
    title = "Verified" if report["verified"] else "Completion disputed"
    cards = ""
    for row in rows:
        rule = row["rule"]
        label = "PASS" if row["passed"] else "FAIL"
        cards += f"""<article><strong class="{label}">{label}</strong>
        <details><summary>{escape(rule['path'])} <small>{escape(rule.get('key',rule['kind']))}</small></summary>
        <pre>{escape(json.dumps(rule, indent=2))}</pre>
        <code>{row.get('sha256','No digest available')}</code></details>
        <span>{escape(row['detail'])}</span></article>"""
    return f"""<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1">
    <title>AgentProof | {title}</title><style>
    body{{background:#f6f5f3;color:#19191d;font:16px/1.55 system-ui;margin:5vh auto;padding:0 5%;max-width:900px;overflow-wrap:anywhere}}
    header,article,footer{{display:flex;align-items:baseline;gap:18px;justify-content:space-between}}
    header{{font-weight:850;font-size:22px}} b,.FAIL{{color:#aa1031}}
    small,footer,strong{{font: bold 12px monospace;letter-spacing:1px}}
    section{{background:#19191d;color:white;padding:4%;border-radius:18px;margin:22px 0;border-left:7px solid #b91b3d}}
    h1{{font-size:clamp(27px,5vw,48px);letter-spacing:-.045em;margin:10px 0}}
    article{{background:white;padding:20px;border-bottom:1px solid #ddd}}
    details{{flex:1;min-width:0}} summary{{cursor:pointer;font-weight:650}}
    span,small{{opacity:.77}} pre{{white-space:pre-wrap}}footer{{margin-top:42px}}
    @media(max-width:600px){{article,header{{display:block}}article span{{font-size:14px}}}}
    </style><header><div>Agent<b>Proof</b></div><small>{escape(run['source'])} / {escape(run['task'])}</small></header>
    <section><small>REPORTED STATE &nbsp; / &nbsp; {escape(run['status'].upper())}</small>
    <h1>{title}</h1>{total} of {len(rows)} checks passed</section>
    <details open><summary>Agent result</summary><pre>{escape(run['result'])}</pre></details>
    <h3>Evidence</h3>{cards}<p></p><details><summary>Recent task events</summary>
    <pre>{escape(run['events'])}</pre></details><footer>RAMZISS / AGENTPROOF <time>{report['checked_at']}</time></footer></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["demo", "noca"])
    parser.add_argument("--sandbox")
    parser.add_argument("--task-id")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--rules", type=Path)
    parser.add_argument("--out", type=Path, default=Path("proof"))
    args = parser.parse_args(argv)
    try:
        if args.mode == "demo":
            if any((args.root, args.rules, args.sandbox, args.task_id)):
                parser.error("demo accepts only --out")
            base = Path(__file__).resolve().parent / "examples"
            run = dict(source="SIMULATION", task="invoice-1042", status="completed",
                       result="Invoice 1042 was saved and the PDF downloaded.",
                       events="01  Saved invoice.json\n02  Requested PDF export\n03  Reported completion")
            root, rules = base / "output", base / "rules.json"
        else:
            if not all([args.sandbox, args.task_id, args.root, args.rules]):
                parser.error("noca requires --sandbox --task-id --root --rules")
            root, rules = args.root, args.rules
            run = collect(args.sandbox, args.task_id)
        report = verify(run, root, strict_json(rules.read_text(encoding="utf8")))
        args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
        (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        (args.out / "report.html").write_text(render(report), encoding="utf8")
        for row in report["checks"]:
            print("PASS" if row["passed"] else "FAIL", row["rule"]["path"], row["detail"])
        print(args.out / "report.html")
        return 0 if report["verified"] else 1
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Verification unavailable: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
