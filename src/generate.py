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
    python src/generate.py --prompt-version v1.1   # re-run the baseline prompt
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
DEFAULT_PROMPT_VERSION = "v1.4"

PROMPT_V1_1 = """You are a senior QA test designer for banking APIs.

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

# v1.2: the model sees the whole requirement list as shared context, with a calibrated
# definition of "ambiguous". Changed after the v1.1 baseline flagged 18/18 requirements.
PROMPT_V1_2 = """You are a senior QA test designer for banking APIs.

You design test cases for ONE target requirement. The full list of requirements for this
API slice is given at the end as context. Treat everything stated in ANY requirement in
that list as a known fact about the system. Do not report information as missing if the
list already states it.

Rules:
1. Use only facts stated in the requirement list. Do NOT invent field names, length
   limits, status values, error codes, HTTP status codes, thresholds, or timings.
2. Write expected results at the level the list supports, for example "the request is
   rejected and no payment is created". Vague but observable is acceptable; invented
   precision is not.
3. Set is_ambiguous to true ONLY when you cannot write any observable pass/fail result
   for the target requirement (for example it uses undefined terms such as "quickly" or
   "large" with no measurable meaning), or when the requirement itself says that details
   must be confirmed. Missing technical detail such as exact payload fields or HTTP
   codes does NOT by itself make a requirement ambiguous.
4. If is_ambiguous is false, write at least one test case.
5. List in missing_information only items that would change a test's expected result.
6. Test the TARGET requirement. Cover positive, negative, boundary, security, or status
   cases only where it supports them. Prefer a few precise cases over many padded ones.
7. Preconditions describe state before the test, not outcomes. Expected results must be
   observable.
8. Set confidence to low only if your result depends on unverified guesses.
9. Use the assumptions field only for an assumption that changes what the test checks;
   otherwise null.
You must call the submit_test_design tool exactly once and write nothing else.

Requirements for this API slice:
{context}"""

# v1.3: after v1.2 the evaluation showed the same cross-cutting tests (no access token,
# non-GBP currency, token scope) repeated under several requirements. Each behaviour now
# has one owner requirement, cases are capped, and testable parts of a "to be confirmed"
# requirement are still tested.
PROMPT_V1_3 = """You are a senior QA test designer for banking APIs.

You design test cases for ONE target requirement. The full list of requirements for this
API slice is given at the end as context. Treat everything stated in ANY requirement in
that list as a known fact about the system. Do not report information as missing if the
list already states it.

Rules:
1. Use only facts stated in the requirement list. Do NOT invent field names, length
   limits, status values, error codes, HTTP status codes, thresholds, or timings.
2. Write expected results at the level the list supports, for example "the request is
   rejected and no payment is created". Vague but observable is acceptable; invented
   precision is not.
3. Set is_ambiguous to true when you cannot write any observable pass/fail result for the
   target requirement (for example it uses undefined terms such as "quickly" or "large"
   with no measurable meaning), or when the requirement itself says that details must be
   confirmed. Missing technical detail such as exact payload fields or HTTP codes does NOT
   by itself make a requirement ambiguous.
4. A requirement can be ambiguous and still have testable parts. Write the cases that
   do not depend on the unknown details (for example "a value over the maximum length is
   rejected" needs no number) and list the unknown details in missing_information.
   If is_ambiguous is false, write at least one test case.
5. Every behaviour has ONE owner requirement. Before writing a case, check the list: if
   another requirement states the behaviour you are about to test (for example
   authentication and token rules, TLS, currency rules, authorisation of a consent), leave
   that case to the other requirement. Test here only what THIS requirement states.
6. Write at most 4 test cases, each testing a different condition. Prefer a few precise
   cases over many padded ones. Do not write two cases that differ only in wording or in
   which endpoint they call.
7. Preconditions describe state before the test, not outcomes. Expected results must be
   observable.
8. Set confidence to low only if your result depends on unverified guesses.
9. Use the assumptions field only for an assumption that changes what the test checks;
   otherwise null.
You must call the submit_test_design tool exactly once and write nothing else.

Requirements for this API slice:
{context}"""


# v1.4: v1.3 fixed duplicates but (a) wrote cases for vague requirements (SYN-002, SYN-003) and
# (b) lost the "no token / expired token" tests: REQ-013 deferred them to REQ-011, which did
# not write them. v1.4 separates two kinds of ambiguity, makes a requirement that states a
# rejection rule own that rule's tests, and enforces the "vague = no cases" rule in code.
PROMPT_V1_4 = """You are a senior QA test designer for banking APIs.

You design test cases for ONE target requirement. The full list of requirements for this
API slice is given at the end as context. Treat everything stated in ANY requirement in
that list as a known fact about the system. Do not report information as missing if the
list already states it.

Rules:
1. Use only facts stated in the requirement list. Do NOT invent field names, length
   limits, status values, error codes, HTTP status codes, thresholds, or timings.
2. Write expected results at the level the list supports, for example "the request is
   rejected and no payment is created". Vague but observable is acceptable; invented
   precision is not.
3. Classify the target requirement with ambiguity_kind:
   - "vague": no observable pass/fail result can be written because its terms are
     undefined (for example "quickly", "large", "appropriately"). Set is_ambiguous to true,
     write NO test cases, and do not invent an interpretation to be able to test it.
   - "incomplete": the core behaviour is observable but details must be confirmed (for
     example exact limits, status values or error codes). Set is_ambiguous to true. Write
     the cases that do not depend on the unknown details (for example "a value over the
     maximum length is rejected" needs no number) and list the unknowns in
     missing_information.
   - "none": otherwise. Set is_ambiguous to false.
   Missing technical detail such as exact payload fields or HTTP codes does NOT by itself
   make a requirement vague or incomplete.
4. Every requirement that is not "vague" must get at least one test case.
5. Every behaviour has ONE owner requirement. Before writing a case, check the list: if
   another requirement states the behaviour you are about to test (for example TLS, currency
   rules, authorisation of a consent), leave that case to the other requirement.
   A requirement that itself states a rejection or error rule OWNS the tests for that rule,
   even when another requirement mentions the mechanism it relies on (for example a token).
   Leave a case to another requirement only if that requirement states the same rule.
6. Write at most 4 test cases, each testing a different condition. Prefer a few precise
   cases over many padded ones. Do not write two cases that differ only in wording or in
   which endpoint they call.
7. Preconditions describe state before the test, not outcomes. Expected results must be
   observable.
8. Set confidence to low only if your result depends on unverified guesses.
9. Use the assumptions field only for an assumption that changes what the test checks;
   otherwise null.
You must call the submit_test_design tool exactly once and write nothing else.

Requirements for this API slice:
{context}"""


PROMPT_VERSIONS = ("v1.1", "v1.2", "v1.3", "v1.4")


def get_system_prompt(version, all_reqs):
    if version == "v1.1":
        return PROMPT_V1_1
    template = {"v1.2": PROMPT_V1_2, "v1.3": PROMPT_V1_3, "v1.4": PROMPT_V1_4}[version]
    context = "\n".join(f"- {r['id']} [{r['status']}]: {r['text']}"
                        for r in all_reqs if r["id"].startswith("REQ"))
    return template.replace("{context}", context)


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


def needs_review(req, design, version):
    """Rule-based routing: decided in code, not left to the model.

    v1.1 routed on every signal and flagged 18/18 requirements, which tells a reviewer
    nothing. v1.2 routes only on signals that mean a person must look: ambiguity,
    low confidence, or a source requirement not yet verified. Assumptions and missing
    information are still recorded in the run file for the evaluation.
    """
    reasons = []
    a = design["assessment"]
    if a["is_ambiguous"]:
        reasons.append("model flagged requirement as ambiguous")
    if a["confidence"] == "low":
        reasons.append("low confidence")
    if req["status"] == "Verify":
        reasons.append("source requirement not yet verified against the official spec")
    if version == "v1.1":
        if a["missing_information"]:
            reasons.append("missing information listed")
        if any(tc.get("assumptions") for tc in design["test_cases"]):
            reasons.append("test case contains assumptions")
    return reasons


def get_tool(version):
    """v1.4 adds ambiguity_kind to the tool schema; older versions keep the original schema
    so their runs stay reproducible."""
    if version != "v1.4":
        return TOOL
    import copy
    tool = copy.deepcopy(TOOL)
    a = tool["input_schema"]["properties"]["assessment"]
    a["properties"]["ambiguity_kind"] = {"type": "string", "enum": ["none", "incomplete", "vague"]}
    a["required"].append("ambiguity_kind")
    return tool


def enforce_rules(design, version):
    """Code-level enforcement of rules the prompt only asks for (v1.4).

    A requirement classified "vague" must have no test cases. If the model wrote some anyway
    they are moved to discarded_test_cases (kept for audit) instead of being trusted.
    Returns (design, notes)."""
    notes = []
    if version == "v1.4":
        a = design["assessment"]
        if a.get("ambiguity_kind") == "vague" and design["test_cases"]:
            design["discarded_test_cases"] = design["test_cases"]
            design["test_cases"] = []
            notes.append(f"guard discarded {len(design['discarded_test_cases'])} test case(s) written for a vague requirement")
        if a.get("ambiguity_kind") in ("vague", "incomplete") and not a["is_ambiguous"]:
            a["is_ambiguous"] = True
            notes.append("guard set is_ambiguous to true to match ambiguity_kind")
    return design, notes


def call_claude(client, req, system_prompt, tool_def=None, retries=2):
    """Returns (design, usage, latency_seconds, error).

    Forced tool_choice is not supported by Claude Sonnet 5.5, so we send "auto"
    and validate the result: if the model answers without calling the tool, or the
    output is truncated, we retry and finally report an error for human review.
    """
    global STRICT
    last_error = None
    for _ in range(retries + 1):
        start = time.time()
        base_tool = tool_def or TOOL
        tool = {**base_tool, "strict": True} if STRICT else base_tool
        try:
            resp = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=system_prompt,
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
    parser.add_argument("--prompt-version", choices=PROMPT_VERSIONS, default=DEFAULT_PROMPT_VERSION,
                        help="Prompt version to use (default: %(default)s).")
    parser.add_argument("--show-prompt", action="store_true", help="Print the full system prompt and exit.")
    parser.add_argument("--spec", default=str(SPEC_PATH), help="Path to the requirements file.")
    args = parser.parse_args()

    all_reqs = load_requirements(Path(args.spec))
    reqs = all_reqs
    version = args.prompt_version
    system_prompt = get_system_prompt(version, all_reqs)
    if args.show_prompt:
        print(system_prompt)
        return
    if args.only:
        reqs = [r for r in reqs if r["id"] in args.only]
    if not reqs:
        sys.exit("No requirements found. Check the spec path and --only values.")

    if args.dry_run:
        print(f"Parsed {len(reqs)} requirements. Model: {MODEL}. Prompt version: {version}\n")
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
        design, usage, latency, error = call_claude(client, r, system_prompt, get_tool(version))
        if error:
            # Orchestration safeguard: a failed call is never silently dropped.
            errors.append({"requirement_id": r["id"], "error": error, "needs_human_review": True})
            continue
        extra_notes = []
        if (version == "v1.4" and not design["assessment"].get("is_ambiguous")
                and not design["test_cases"]):
            # A well-defined requirement with no test cases is a silent failure (seen on REQ-010
            # in run_20261202T072744Z). Retry once, then route to review if it stays empty.
            print(f"  {r['id']}: no test cases for a well-defined requirement, retrying once", flush=True)
            d2, u2, l2, e2 = call_claude(client, r, system_prompt, get_tool(version))
            if not e2:
                design = d2
                usage = {k: usage.get(k, 0) + u2.get(k, 0) for k in set(usage) | set(u2)}
                latency = round(latency + l2, 1)
            if not design["test_cases"] and not design["assessment"].get("is_ambiguous"):
                extra_notes.append("guard: no test cases for a requirement the model rated well-defined")
        design, guard_notes = enforce_rules(design, version)
        reasons = needs_review(r, design, version) + guard_notes + extra_notes
        results.append({
            "requirement_id": r["id"],
            "requirement_status": r["status"],
            "assessment": design["assessment"],
            "test_cases": design["test_cases"],
            "discarded_test_cases": design.get("discarded_test_cases", []),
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
            "prompt_version": version,
            "strict_tool_schema": STRICT,
            "spec_file": str(Path(args.spec).name),
            "requirements_attempted": len(reqs),
        },
        "requirements_snapshot": all_reqs,  # exactly what the model saw, so judging uses the same text
        "results": results,
        "errors": errors,
    }, indent=2), encoding="utf-8")

    total_cases = sum(len(x["test_cases"]) for x in results)
    flagged = sum(1 for x in results if x["needs_human_review"])
    print(f"\nDone. {total_cases} test cases, {flagged}/{len(results)} requirements flagged for review, "
          f"{len(errors)} errors.\nSaved: {out}")


if __name__ == "__main__":
    main()
