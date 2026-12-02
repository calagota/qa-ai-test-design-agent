# Pipeline code

`generate.py` reads the requirements in `data/specs/domestic-payments-requirements.md`, asks Claude to design test cases for each one, and saves a run file in `eval/runs/`.

## Setup

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"      # Windows PowerShell: $env:ANTHROPIC_API_KEY="your-key"
```

Never commit your API key. `.env` is already in `.gitignore`. The API is billed separately from a Claude subscription.

## Run

```
python src/generate.py --dry-run                 # check parsing and the example prompt; no API call, no cost
python src/generate.py --only REQ-001 SYN-001    # try two requirements first
python src/generate.py                           # all requirements (REQ and SYN rows)
```

| Option | What it does |
|---|---|
| `--dry-run` | Parses the requirements and shows an example user message. No API call. |
| `--only ID [ID ...]` | Limits the run to these requirement IDs. |
| `--prompt-version` | `v1.1` to `v1.4` (default `v1.4`). Older versions are kept so earlier results can be reproduced. |
| `--show-prompt` | Prints the full system prompt and exits. |
| `--spec PATH` | Uses a different requirements file. |

Environment variables:

- `CLAUDE_MODEL` selects the generator model (default `claude-sonnet-5-5`).
- `STRICT_TOOLS=0` turns off strict tool schemas. By default the code falls back to a non-strict schema once if the strict one is rejected, and records the setting in the run file.

## How a run works

1. **Parse.** Requirement rows come from the markdown tables (`| ID | text | status |`). Rows with an ID starting `SYN-` are synthetic ambiguity probes.
2. **One call per requirement.** The system prompt contains the list of all REQ rows as shared context (never the SYN rows or the planted-weakness column), and the user message names the one requirement to design tests for.
3. **Structured output.** Claude returns an assessment and test cases through a tool with a strict JSON schema. The model rejects a forced `tool_choice`, so the code uses `auto`, then validates the result and retries up to twice. A call that still fails is logged under `errors` and flagged, never dropped.
4. **Rules in code (v1.4).**
   - A requirement classified `vague` must have no test cases. Any the model wrote anyway are moved to `discarded_test_cases` and kept for audit.
   - A requirement classified `vague` or `incomplete` is marked ambiguous.
   - A requirement the model rates well-defined that returns no test cases is retried once, and routed to review if it stays empty.
5. **Review routing.** A requirement is flagged for a human if the model called it ambiguous, its confidence is low, its status is `Verify`, or one of the guards above fired. The reasons are written to the run file.
6. **Save.** The run file is `eval/runs/run_<timestamp>.json`.

## Run file contents

- `run_metadata`: timestamp, model, prompt version, whether strict tool schemas were used, spec file, number of requirements attempted.
- `requirements_snapshot`: the exact requirements the model saw. The evaluation judges each run against its own snapshot, so later edits to the requirements file do not change how an old run is scored.
- `results`: per requirement, the assessment, test cases, discarded cases, review flag and reasons, token usage and latency.
- `errors`: calls that failed after retries.

## Prompt versions

| Version | Summary |
|---|---|
| v1.1 | Baseline: each requirement seen in isolation. |
| v1.2 | Adds the full requirement list as shared context. |
| v1.3 | Adds "one owner per behaviour" and a cap of four cases per requirement. |
| v1.4 | Splits ambiguity into `vague` and `incomplete`, and enforces "vague gets no test cases" in code. |

See [docs/case-study.md](../docs/case-study.md) for what each change fixed and broke.
