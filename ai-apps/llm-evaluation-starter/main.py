"""Compare prompt variants on the same replayable dataset."""

import argparse
import json
import time
from pathlib import Path


def check(case, text):
    if not isinstance(text, str) or not text.strip():
        return ["empty"]
    failures = []
    if "equals" in case and text.strip() != case["equals"]:
        failures.append("equals")
    if any(word not in text for word in case.get("contains", [])):
        failures.append("contains")
    if any(word in text for word in case.get("excludes", [])):
        failures.append("excludes")
    return failures


def evaluate(cases, prompts, generate):
    if not cases or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Expected nonempty dataset with unique case IDs")
    for case in cases:
        if not any(case.get(k) for k in ("equals", "contains", "excludes")):
            raise ValueError("Each case requires an assertion")
    results = {}
    for name, prompt in prompts.items():
        rows = []
        for case in cases:
            start = time.perf_counter()
            try:
                text, tokens = generate(name, prompt, case)
                errors = check(case, text)
            except Exception as exc:
                errors, text, tokens = [type(exc).__name__], None, 0
            rows.append(
                dict(
                    id=case["id"],
                    text=text,
                    failures=errors,
                    tokens=tokens,
                    elapsed_ms=round((time.perf_counter() - start) * 1000, 2),
                )
            )
        results[name] = {
            "pass_rate": sum(not r["failures"] for r in rows) / len(rows),
            "tokens": sum(r["tokens"] for r in rows),
            "rows": rows,
        }
    return results


def regressions(results, baseline, candidate):
    before = {r["id"] for r in results[baseline]["rows"] if not r["failures"]}
    return [r["id"] for r in results[candidate]["rows"] if r["id"] in before and r["failures"]]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--min-pass", type=float, default=1.0)
    p.add_argument("--baseline", default="baseline")
    p.add_argument("--candidate", default="candidate")
    p.add_argument("--output", type=Path, default=Path("output/report.json"))
    args = p.parse_args()
    cases = [json.loads(x) for x in Path("cases.jsonl").read_text(encoding="utf8").splitlines()]
    prompts = json.loads(Path("prompts.json").read_text(encoding="utf8"))
    if not 0 <= args.min_pass <= 1 or not {args.baseline, args.candidate} <= prompts.keys():
        p.error("Check threshold and prompt names")
    if args.live:
        from chat import complete

        def generate(name, prompt, case):
            reply, tokens = complete(
                [{"role": "system", "content": prompt}, {"role": "user", "content": case["input"]}]
            )
            return reply["content"], tokens
    else:
        replay = json.loads(Path("replay.json").read_text(encoding="utf8"))

        def generate(name, prompt, case):
            return replay[name][case["id"]], 0

    results = evaluate(cases, prompts, generate)
    losses = regressions(results, args.baseline, args.candidate)
    mode = "live" if args.live else "replay"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            dict(mode=mode, results=results, regressions=losses, prompts=prompts),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )
    for name, summary in results.items():
        print(mode, name, "pass", summary["pass_rate"], "tokens", summary["tokens"])
    print("regressions", losses)
    return int(bool(losses) or results[args.candidate]["pass_rate"] < args.min_pass)


if __name__ == "__main__":
    raise SystemExit(main())
