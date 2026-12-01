"""
Test-case generator (v0.3)

Reads requirements from data/specs/domestic-payments-requirements.md, asks Claude
to design test cases for each one, and writes a run file to eval/runs/.

Design choices (see docs/ for rationale):
- One API call per requirement, so every output is traceable to one requirement.
- Tool use with a strict JSON schema, so the output is always structured. Claude
  Sonnet 5.5 rejects a forced tool_choice (HTTP 400), so tool_choice is "auto", the
  prompt requires the tool call, and the code validates and retries if no tool call
  comes back.
- Nullable / optional fields, so the model can say "this is missing" instead of
  inventing a value.
- Rule-based human-review routing: ambiguous, low-confidence, or unverified
  requirements are flagged for a person rather than trusted.
- Every call is logged (model, tokens, latency) for the evaluation in v0.4.

Usage:
    python src/generate.py --dry-run          # no API call; checks parsing + prompt
    python src/generate.py                    # all requirements
    python src/generate.py --only REQ-001 SYN-001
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
SPEC_PATH = ROOT / "data" / "specs" / "domestic-payments-requirements.md"
RUNS_DIR = ROOT / "eval" / "runs"

# Override with the CLAUDE_MODEL environment variable to compare models in v0.5.
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
MAX_TOKENS = 8000  # headroom: the model may think before it calls the tool
# Strict tool use makes the tool input match the schema. Set STRICT_TOOLS=0 to turn it off.
STRICT = os.environ.get("STRICT_TOOLS", "1") != "0"
PROMPT_VERSION = "v1.1"

SYSTEM_PROMPT = """You are a senior QA test designer for banking APIs.

You receive ONE requirement at a time. Design test cases for it.

Rules:
1. Use only what the requirement states. Do NOT invent field names, length limits,
   status values, error codes, thresholds, or timings that are not in the requirement.
2. If the requirement is vague or missing information needed to write a testable
   expected result, set is_ambiguous to true, explain the issue, list what is
   missing, and return an empty test_cases list or only cases that do not depend
   on the missing information.
3. If a requirement says something must be confirmed, do not guess the answer.
   Put the unknown in missing_information and write expected results at the level
   the requirement supports.
4. Cover positive, negative, boundary, security, or status cases only where the
   requirement supports them. Prefer a few precise cases over many padded ones.
5. Preconditions describe state before the test, not outcomes. Expected results
   must be observable.
6. Set confidence to low if you had to assume anything.
7. Put any assumption you made in that test case's assumptions field; otherwise null.
You must call the submit_test_design tool exactly once and write nothing else."""

TOOL = {
    "name": "submit_test_design",
    "description": "Submit the requirement assessment and the designed test cases.",
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "requirement_id": {"type": "string"},
            "assessment": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "is_ambiguous": {"type": "boolean"},
                    "ambiguity_issue": {"type": ["string", "null"]},
                    "missing_information": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                },
                "required": ["is_ambiguous", "ambiguity_issue", "missing_information", "confidence"],
            },
            "test_cases": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "title": {"type": "string"},
                        "type": {
                            "type": "string",
                            "enum": ["positive", "negative", "boundary", "security", "status"],
                        },
                        "preconditions": {"type": "array", "items": {"type": "string"}},
                        "steps": {"type": "array", "items": {"type": "string"}},
                        "expected_result": {"type": "string"},
                        "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                        "assumptions": {"type": ["string", "null"]},
                    },
                    "required": [
                        "title", "type", "preconditions", "steps",
                        "expected_result", "priority", "assumptions",
                    ],
                },
            },
        },
        "required": ["requirement_id", "assessment", "test_cases"],
    },
}


def load_requirements(path: Path):
    """Parse requirement rows from the markdown tables.

    REQ rows: | ID | requirement | status |
    SYN rows: | ID | requirement | planted weakness |
    The planted-weakness column is deliberately NOT passed on, so the model
    cannot see the answer to the ambiguity test.
    """
    reqs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or not re.fullmatch(r"(REQ|SYN)-\d{3}", cells[0]):
            continue
        rid, text, third = cells[0], cells[1], cells[2]
        status = third if rid.startswith("REQ") else "Synthetic"
        reqs.append({"id": rid, "text": text, "status": status})
    return reqs


def build_user_message(req):
    return f"Requirement ID: {req['id']}\nRequirement: {req['text']}"


def needs_review(req, design):
    """Rule-based routing: decided in code, not left to the model."""
    reasons = []
    a = design["assessment"]
    if a["is_ambiguous"]:
        reasons.append("model flagged requirement as ambiguous")
    if a["confidence"] == "low":
        reasons.append("low confidence")
    if a["missing_information"]:
        reasons.append("missing information listed")
    if req["status"] == "Verify":
        reasons.append("source requirement not yet verified against the official spec")
    if any(tc.get("assumptions") for tc in design["test_cases"]):
        reasons.append("test case contains assumptions")
    return reasons


def call_claude(client, req, retries=2):
    """Returns (design, usage, latency_seconds, error).

    Forced tool_choice is not supported by Claude Sonnet 5.5, so we send "auto"
    and validate the result: if the model answers without calling the tool, or the
    output is truncated, we retry and finally report an error for human review.
    """
    global STRICT
    last_error = None
    for _ in range(retries + 1):
        start = time.time()
        tool = {**TOOL, "strict": True} if STRICT else TOOL
        try:
            resp = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=[tool],
                tool_choice={"type": "auto"},
                messages=[{"role": "user", "content": build_user_message(req)}],
            )
        except Exception as exc:  # network / API error
            msg = str(exc)
            if STRICT and ("strict" in msg.lower() or "schema" in msg.lower()):
                STRICT = False  # fall back to a non-strict schema once, and note it
                print("  Strict tool schema was rejected; retrying without strict mode.", flush=True)
            last_error = f"API error: {msg}"
            continue
        latency = round(time.time() - start, 2)
        usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
        if resp.stop_reason == "max_tokens":
            last_error = "output truncated (max_tokens)"
            continue
        block = next((b for b in resp.content if b.type == "tool_use"), None)
        if block is None:
            last_error = f"no tool call returned (stop_reason={resp.stop_reason})"
            continue
        design = block.input
        if not isinstance(design, dict) or "assessment" not in design or "test_cases" not in design:
            last_error = "tool call did not match the expected structure"
            continue
        return design, usage, latency, None
    return None, None, None, last_error


def main():
    parser = argparse.ArgumentParser(description="Generate test cases from requirements.")
    parser.add_argument("--dry-run", action="store_true", help="Parse and show prompts; no API call.")
    parser.add_argument("--only", nargs="*", help="Limit to these requirement IDs.")
    parser.add_argument("--spec", default=str(SPEC_PATH), help="Path to the requirements file.")
    args = parser.parse_args()

    reqs = load_requirements(Path(args.spec))
    if args.only:
        reqs = [r for r in reqs if r["id"] in args.only]
    if not reqs:
        sys.exit("No requirements found. Check the spec path and --only values.")

    if args.dry_run:
        print(f"Parsed {len(reqs)} requirements. Model: {MODEL}. Prompt version: {PROMPT_VERSION}\n")
        for r in reqs:
            print(f"- {r['id']} [{r['status']}] {r['text'][:90]}")
        print("\nExample user message:\n" + build_user_message(reqs[0]))
        return

    try:
        import anthropic
    except ImportError:
        sys.exit("Install the SDK first: pip install anthropic")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set the ANTHROPIC_API_KEY environment variable first.")
    client = anthropic.Anthropic()

    results, errors = [], []
    for r in reqs:
        print(f"Generating for {r['id']}...", flush=True)
        design, usage, latency, error = call_claude(client, r)
        if error:
            # Orchestration safeguard: a failed call is never silently dropped.
            errors.append({"requirement_id": r["id"], "error": error, "needs_human_review": True})
            continue
        reasons = needs_review(r, design)
        results.append({
            "requirement_id": r["id"],
            "requirement_status": r["status"],
            "assessment": design["assessment"],
            "test_cases": design["test_cases"],
            "needs_human_review": bool(reasons),
            "review_reasons": reasons,
            "usage": usage,
            "latency_seconds": latency,
        })

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = RUNS_DIR / f"run_{stamp}.json"
    out.write_text(json.dumps({
        "run_metadata": {
            "timestamp_utc": stamp,
            "model": MODEL,
            "prompt_version": PROMPT_VERSION,
            "strict_tool_schema": STRICT,
            "spec_file": str(Path(args.spec).name),
            "requirements_attempted": len(reqs),
        },
        "results": results,
        "errors": errors,
    }, indent=2), encoding="utf-8")

    total_cases = sum(len(x["test_cases"]) for x in results)
    flagged = sum(1 for x in results if x["needs_human_review"])
    print(f"\nDone. {total_cases} test cases, {flagged}/{len(results)} requirements flagged for review, "
          f"{len(errors)} errors.\nSaved: {out}")


if __name__ == "__main__":
    main()
