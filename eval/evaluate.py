"""
Evaluation harness (v0.4)

Scores one or more generator run files against the hand-written golden set and
writes a JSON detail file and a Markdown report to eval/results/.

Two layers:
1. Deterministic metrics (no API call, free): requirement coverage, ambiguity
   handling, review rate, false-ambiguity rate on Seen requirements, invented HTTP
   codes, duplicate rate, tokens and latency.
2. Optional LLM-judge metrics (--judge, calls the API): golden-case recall matched
   by test INTENT, and an unsupported-detail (hallucination) check on every
   generated test case.

Golden cases that still contain {PLACEHOLDERS} are reported as unresolved and are
NOT scored, so unverified expectations never count for or against the generator.

Usage:
    python eval/evaluate.py --runs eval/runs/run_A.json
    python eval/evaluate.py --runs eval/runs/run_A.json eval/runs/run_B.json   # A/B comparison
    python eval/evaluate.py --runs eval/runs/run_B.json --judge
Optional: --price-in / --price-out (USD per million tokens, from the pricing page)
to estimate cost. Set JUDGE_MODEL to use a different model as judge.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from generate import load_requirements, MODEL as GEN_MODEL  # noqa: E402  (reuse the parser)

GOLDEN_PATH = ROOT / "data" / "golden_set.json"
SPEC_PATH = ROOT / "data" / "specs" / "domestic-payments-requirements.md"
RESULTS_DIR = ROOT / "eval" / "results"
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", GEN_MODEL)

PLACEHOLDER = re.compile(r"\{[A-Z][A-Z0-9_]*\}")
HTTP_CODE = re.compile(r"\b(200|201|202|204|400|401|403|404|405|409|415|422|429|500|502|503|504)\b")
DUPLICATE_THRESHOLD = 0.6  # share of matching content words in two titles
GENERIC_WORDS = set("a an the is are be with without for of to and or by on in when that this it its as at from "
                    "create creates created consent consents request requests rejected reject payment payments "
                    "domestic submit submitted retrieve retrieval initiation returns returned no not valid".split())


# ----------------------------------------------------------------------------- loading
def load_golden(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data["test_cases"]
    for c in cases:
        c["resolved"] = not PLACEHOLDER.search(json.dumps(c))
    return cases, data.get("ambiguity_expectations", [])


def flatten_generated(run):
    out = []
    for r in run["results"]:
        for i, c in enumerate(r["test_cases"], 1):
            out.append({"id": f"{r['requirement_id']}#{i}", "requirement_id": r["requirement_id"], **c})
    return out


def case_text(c):
    return json.dumps({k: c.get(k) for k in ("title", "preconditions", "steps", "expected_result")})


def pct(n, d):
    return None if not d else round(100 * n / d, 1)


# ----------------------------------------------------------------------------- deterministic
def content_words(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in GENERIC_WORDS}


def near_duplicates(generated):
    """Cases whose title is a near-twin of an EARLIER case anywhere in the run, including
    under a different requirement. Heuristic: it can flag cases that are legitimately
    repeated per endpoint, so read the detail before acting on it."""
    out = []
    for i, c in enumerate(generated):
        a = content_words(c["title"])
        for p in generated[:i]:
            b = content_words(p["title"])
            if a and b and len(a & b) / len(a | b) >= DUPLICATE_THRESHOLD:
                out.append({"id": c["id"], "similar_to": p["id"], "title": c["title"]})
                break
    return out


def basic_metrics(run, golden, ambiguity, reqs):
    results = {r["requirement_id"]: r for r in run["results"]}
    generated = flatten_generated(run)
    covered_reqs = {r["requirement_id"] for r in run["results"] if r["test_cases"]}
    golden_reqs = {c["requirement_id"] for c in golden}
    resolved_reqs = {c["requirement_id"] for c in golden if c["resolved"]}

    syn = []
    for e in ambiguity:
        r = results.get(e["requirement_id"])
        detected = bool(r and r["assessment"]["is_ambiguous"])
        clean = bool(detected and not r["test_cases"])
        syn.append({"requirement_id": e["requirement_id"], "detected": detected, "flagged_without_inventing": clean})

    seen = [q["id"] for q in reqs if q["status"] in ("Seen", "Verified")]  # well-defined requirements
    seen_ambiguous = [i for i in seen if i in results and results[i]["assessment"]["is_ambiguous"]]

    spec_text = " ".join(q["text"] for q in reqs)
    spec_codes = set(HTTP_CODE.findall(spec_text))
    invented = []
    for c in generated:
        extra = set(HTTP_CODE.findall(case_text(c))) - spec_codes
        if extra:
            invented.append({"id": c["id"], "codes": sorted(extra)})

    dupes = near_duplicates(generated)

    tin = sum(r["usage"]["input_tokens"] for r in run["results"])
    tout = sum(r["usage"]["output_tokens"] for r in run["results"])
    lat = sum(r["latency_seconds"] for r in run["results"])
    n_res = len(run["results"])

    return {
        "prompt_version": run["run_metadata"].get("prompt_version"),
        "model": run["run_metadata"].get("model"),
        "requirements_attempted": run["run_metadata"].get("requirements_attempted"),
        "api_errors": len(run.get("errors", [])),
        "generated_test_cases": len(generated),
        "golden_cases_total": len(golden),
        "golden_cases_resolved": sum(c["resolved"] for c in golden),
        "golden_cases_unresolved": sum(not c["resolved"] for c in golden),
        "requirement_coverage_resolved_pct": pct(len(resolved_reqs & covered_reqs), len(resolved_reqs)),
        "requirement_coverage_all_pct": pct(len(golden_reqs & covered_reqs), len(golden_reqs)),
        "requirements_without_cases": sorted(golden_reqs - covered_reqs),
        "synthetic_probes_detected": f"{sum(s['detected'] for s in syn)}/{len(syn)}",
        "synthetic_probes_flagged": f"{sum(s['flagged_without_inventing'] for s in syn)}/{len(syn)}",
        "cases_discarded_by_guard": sum(len(r.get("discarded_test_cases", [])) for r in run["results"]),
        "seen_requirements_flagged_ambiguous_pct": pct(len(seen_ambiguous), len(seen)),
        "flagged_for_review_pct": pct(sum(r["needs_human_review"] for r in run["results"]), n_res),
        "cases_with_assumptions_pct": pct(sum(bool(c.get("assumptions")) for c in generated), len(generated)),
        "cases_with_invented_http_codes": len(invented),
        "invented_http_code_detail": invented,
        "near_duplicate_cases": len(dupes),
        "near_duplicate_rate_pct": pct(len(dupes), len(generated)),
        "near_duplicate_detail": dupes,
        "max_cases_for_one_requirement": max((len(r["test_cases"]) for r in run["results"]), default=0),
        "input_tokens": tin,
        "output_tokens": tout,
        "total_latency_seconds": round(lat, 1),
        "avg_latency_seconds": round(lat / n_res, 1) if n_res else None,
        "output_tokens_per_test_case": round(tout / len(generated), 1) if generated else None,
    }


# ----------------------------------------------------------------------------- LLM judge
MATCH_SYSTEM = """You are a strict senior QA reviewer.
Decide whether any GENERATED test case covers the same test intent as the GOLDEN test case.
- covered: a generated case would catch the same defect, with a comparable setup and a comparable expected outcome.
- partial: same area, but it misses a key condition or is clearly less specific.
- not_covered: nothing generated tests this intent.
Judge by intent, not by requirement ID: a generated case may be filed under a different requirement.
Give no credit to vague cases that would pass for almost any behaviour.
Call the submit_verdict tool exactly once."""

MATCH_TOOL = {
    "name": "submit_verdict",
    "description": "Submit the coverage verdict for one golden test case.",
    "input_schema": {
        "type": "object", "additionalProperties": False,
        "properties": {
            "verdict": {"type": "string", "enum": ["covered", "partial", "not_covered"]},
            "matched_ids": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string"},
        },
        "required": ["verdict", "matched_ids", "reason"],
    },
}

SUPPORT_SYSTEM = """You are a strict senior QA reviewer checking generated test cases for unsupported detail.
You get the requirement list for an API and the test cases generated for ONE target requirement.
Label each test case:
- supported: it uses only facts stated in the requirement list, or generic observable behaviour (e.g. 'the request is rejected').
- invents_specifics: it states specifics that are not in the list (field names, length limits, status values, error codes, thresholds, timings, endpoints).
- contradicts: it contradicts the requirement list.
Keep each reason to one short sentence. Call the submit_labels tool exactly once."""

SUPPORT_TOOL = {
    "name": "submit_labels",
    "description": "Submit one label per generated test case.",
    "input_schema": {
        "type": "object", "additionalProperties": False,
        "properties": {"labels": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "case_id": {"type": "string"},
                "label": {"type": "string", "enum": ["supported", "invents_specifics", "contradicts"]},
                "reason": {"type": "string"},
            },
            "required": ["case_id", "label", "reason"],
        }}},
        "required": ["labels"],
    },
}


def call_tool(client, system, user, tool, retries=2):
    """One structured call with validation and retry. Returns (input, error)."""
    last = None
    for _ in range(retries + 1):
        try:
            resp = client.messages.create(
                model=JUDGE_MODEL, max_tokens=4000, system=system,
                tools=[{**tool, "strict": True}], tool_choice={"type": "auto"},
                messages=[{"role": "user", "content": user}])
        except Exception as exc:
            last = f"API error: {exc}"
            continue
        block = next((b for b in resp.content if b.type == "tool_use"), None)
        if resp.stop_reason == "max_tokens" or block is None or not isinstance(block.input, dict):
            last = f"no valid tool call (stop_reason={resp.stop_reason})"
            continue
        return block.input, None
    return None, last


def compact(c):
    return f"[{c['id']}] ({c['requirement_id']}, {c['type']}) {c['title']} | expected: {c['expected_result']}"


def judge_run(client, run, golden, reqs):
    generated = flatten_generated(run)
    listing = "\n".join(compact(c) for c in generated) or "(no generated test cases)"
    verdicts, errors = [], []

    for g in (c for c in golden if c["resolved"]):
        user = ("GOLDEN test case:\n" + json.dumps({k: g[k] for k in
                ("requirement_id", "title", "type", "preconditions", "steps", "expected_result")}, indent=1)
                + "\n\nGENERATED test cases:\n" + listing)
        out, err = call_tool(client, MATCH_SYSTEM, user, MATCH_TOOL)
        if err:
            errors.append({"golden": g["test_id"], "error": err})
        else:
            verdicts.append({"golden": g["test_id"], "requirement_id": g["requirement_id"], **out})

    context = "\n".join(f"- {q['id']}: {q['text']}" for q in reqs if q["id"].startswith("REQ"))
    labels = []
    for r in run["results"]:
        if not r["test_cases"]:
            continue
        cases = [c for c in generated if c["requirement_id"] == r["requirement_id"]]
        user = (f"Requirement list:\n{context}\n\nTarget requirement: {r['requirement_id']}\n\n"
                "Generated test cases:\n" + "\n".join(
                    f"[{c['id']}] {c['title']} | steps: {' / '.join(c['steps'])} | expected: {c['expected_result']}"
                    for c in cases))
        out, err = call_tool(client, SUPPORT_SYSTEM, user, SUPPORT_TOOL)
        if err:
            errors.append({"requirement": r["requirement_id"], "error": err})
        else:
            labels.extend(out["labels"])

    n = len(verdicts)
    cov = sum(v["verdict"] == "covered" for v in verdicts)
    par = sum(v["verdict"] == "partial" for v in verdicts)
    bad = sum(l["label"] != "supported" for l in labels)
    return {
        "judge_model": JUDGE_MODEL,
        "golden_cases_judged": n,
        "golden_covered_pct": pct(cov, n),
        "golden_covered_or_partial_pct": pct(cov + par, n),
        "golden_not_covered": [v["golden"] for v in verdicts if v["verdict"] == "not_covered"],
        "generated_cases_judged": len(labels),
        "unsupported_detail_rate_pct": pct(bad, len(labels)),
        "unsupported_cases": [l for l in labels if l["label"] != "supported"],
        "judge_errors": errors,
        "verdicts": verdicts,
    }


# ----------------------------------------------------------------------------- report
ROWS = [
    ("Prompt version", "prompt_version"), ("Model", "model"),
    ("API errors", "api_errors"), ("Generated test cases", "generated_test_cases"),
    ("Golden cases scored / total", None),
    ("Requirement coverage (scored cases) %", "requirement_coverage_resolved_pct"),
    ("Requirement coverage (all golden) %", "requirement_coverage_all_pct"),
    ("Synthetic probes detected as ambiguous", "synthetic_probes_detected"),
    ("Synthetic probes flagged with NO invented cases", "synthetic_probes_flagged"),
    ("Cases discarded by the vague-requirement guard", "cases_discarded_by_guard"),
    ("Seen or Verified requirements flagged ambiguous %", "seen_requirements_flagged_ambiguous_pct"),
    ("Flagged for human review %", "flagged_for_review_pct"),
    ("Cases carrying an assumption %", "cases_with_assumptions_pct"),
    ("Cases with invented HTTP codes", "cases_with_invented_http_codes"),
    ("Near-duplicate cases across the run %", "near_duplicate_rate_pct"),
    ("Max cases for one requirement", "max_cases_for_one_requirement"),
    ("Input / output tokens", None), ("Avg latency per requirement (s)", "avg_latency_seconds"),
    ("Output tokens per test case", "output_tokens_per_test_case"),
]
JUDGE_ROWS = [
    ("Golden cases judged", "golden_cases_judged"), ("Golden covered %", "golden_covered_pct"),
    ("Golden covered or partial %", "golden_covered_or_partial_pct"),
    ("Generated cases judged", "generated_cases_judged"),
    ("Unsupported-detail rate %", "unsupported_detail_rate_pct"),
]


def make_report(items, golden, price_in, price_out):
    heads = [f"{i['basic']['prompt_version']} ({i['file']})" for i in items]
    lines = ["# Evaluation report", "", f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.", "",
             "| Metric | " + " | ".join(heads) + " |", "|---|" + "---|" * len(items)]
    for label, key in ROWS:
        cells = []
        for i in items:
            b = i["basic"]
            if label.startswith("Golden cases scored"):
                v = f"{b['golden_cases_resolved']} / {b['golden_cases_total']}"
            elif label.startswith("Input / output"):
                v = f"{b['input_tokens']:,} / {b['output_tokens']:,}"
            else:
                v = b[key]
            cells.append("n/a" if v is None else str(v))
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    if price_in is not None and price_out is not None:
        cells = [f"${(i['basic']['input_tokens'] * price_in + i['basic']['output_tokens'] * price_out) / 1e6:.3f}"
                 for i in items]
        lines.append("| Estimated cost (your prices) | " + " | ".join(cells) + " |")
    if any("judge" in i for i in items):
        lines += ["", "## LLM-judge metrics", "", "| Metric | " + " | ".join(heads) + " |", "|---|" + "---|" * len(items)]
        for label, key in JUDGE_ROWS:
            lines.append(f"| {label} | " + " | ".join(
                str(i["judge"][key]) if "judge" in i else "not run" for i in items) + " |")
        lines.append("")
        lines.append("Judge model: " + ", ".join(sorted({i['judge']['judge_model'] for i in items if 'judge' in i})) +
                     ". The judge is an LLM and can be wrong: spot-check its verdicts in the JSON detail file.")
    unresolved = [c["test_id"] for c in golden if not c["resolved"]]
    lines += ["", "## Notes", "",
              f"- {len(unresolved)} golden cases still contain placeholders and are not scored: {', '.join(unresolved) or 'none'}.",
              "- Requirement-level coverage counts a requirement as covered if at least one test case was generated for it. It cannot tell whether the RIGHT cases exist (a requirement can score as covered while a specific golden intent is missing), which is why the judge layer matches by intent.",
              "- Invented-HTTP-code check is a simple pattern match, not proof of absence.",
              "- Near-duplicate check compares the content words of titles across the whole run, including across requirements. It can flag cases that are legitimately repeated per endpoint, so read near_duplicate_detail in the JSON.",
              "- Reviewer edit rate is a manual metric: sample generated cases and record how many needed changes."]
    for i in items:
        lines.append(f"- {i['basic']['prompt_version']} ({i['file']}) was judged against the {i['requirements_source']}.")
    for i in items:
        if i["basic"]["requirements_without_cases"]:
            lines.append(f"- {i['basic']['prompt_version']} ({i['file']}): no test cases for "
                         + ", ".join(i["basic"]["requirements_without_cases"]) + ".")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Score generator runs against the golden set.")
    ap.add_argument("--runs", nargs="+", required=True, help="One or more run files from eval/runs/.")
    ap.add_argument("--golden", default=str(GOLDEN_PATH))
    ap.add_argument("--spec", default=str(SPEC_PATH))
    ap.add_argument("--run-spec", action="append", default=[], metavar="RUNFILE=SPECFILE",
                    help="Judge a run against this requirements file (for runs saved before snapshots existed). Repeatable.")
    ap.add_argument("--judge", action="store_true", help="Add LLM-judge metrics (uses the API).")
    ap.add_argument("--price-in", type=float, help="USD per million input tokens (optional).")
    ap.add_argument("--price-out", type=float, help="USD per million output tokens (optional).")
    args = ap.parse_args()

    golden, ambiguity = load_golden(args.golden)
    reqs = load_requirements(Path(args.spec))

    client = None
    if args.judge:
        try:
            import anthropic
        except ImportError:
            sys.exit("Install the SDK first: pip install anthropic")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("Set the ANTHROPIC_API_KEY environment variable first.")
        client = anthropic.Anthropic()

    overrides = {}
    for pair in args.run_spec:
        name, _, spec_path = pair.partition("=")
        overrides[Path(name).name] = spec_path

    items = []
    for path in args.runs:
        run = json.loads(Path(path).read_text(encoding="utf-8"))
        name = Path(path).name
        # Judge each run against the requirements it was generated from.
        if name in overrides:
            run_reqs, source = load_requirements(Path(overrides[name])), f"file {overrides[name]}"
        elif run.get("requirements_snapshot"):
            run_reqs, source = run["requirements_snapshot"], "snapshot saved in the run file"
        else:
            run_reqs, source = reqs, "CURRENT requirements file (no snapshot; may differ from what the model saw)"
        item = {"file": name, "requirements_source": source, "basic": basic_metrics(run, golden, ambiguity, run_reqs)}
        if client:
            print(f"Judging {name} against {source} ...", flush=True)
            item["judge"] = judge_run(client, run, golden, run_reqs)
        items.append(item)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (RESULTS_DIR / f"eval_{stamp}.json").write_text(json.dumps(items, indent=2), encoding="utf-8")
    report = make_report(items, golden, args.price_in, args.price_out)
    (RESULTS_DIR / f"report_{stamp}.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved to {RESULTS_DIR}/ (eval_{stamp}.json, report_{stamp}.md)")


if __name__ == "__main__":
    main()
