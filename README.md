# AI-Assisted Test Design with an Evaluation Harness

> A Claude-based pipeline that turns requirements into traceable test cases, flags requirements it cannot test instead of guessing, routes uncertain items to a human, and is scored against a hand-reviewed golden set.

**Author:** Christian Lagota, QA / Test Manager
**Status:** Two evaluation phases complete. Final run: 2 December 2026. Case study: [docs/case-study.md](docs/case-study.md)

## Why this project

Test design from requirements is slow, and traceability gaps slip through. Generative AI can draft test cases in seconds, but the useful question for a QA team is harder: **are they the right test cases, are they traceable, and does anyone notice when the AI is guessing?** This project builds a small pipeline and then tests it the way I would test any system before relying on it.

## What it does

1. Reads paraphrased requirements for a public API (UK Open Banking v3.1.10, domestic payment initiation). Public and synthetic material only.
2. Makes one Claude call per requirement and returns structured test cases (strict JSON schema), each linked to its requirement ID.
3. Assesses each requirement as clear, incomplete or vague. Vague requirements get **no** test cases, and this is enforced in code, not just in the prompt.
4. Routes requirements that are ambiguous, low-confidence or not yet verified to a human reviewer, using rules in code.
5. Saves a run file with the model, prompt version, tokens, latency and the exact requirements the model saw.
6. Scores each run against a golden set: free metrics plus an LLM judge that matches by test intent.

## Results

Phase 2 held the prompt at v1.4 and improved the inputs. Generator: `claude-sonnet-5-5`. Judges: `claude-opus-5-5` (all runs) and `claude-opus-5` (final run only). One run per configuration.

| Metric | Initial (15 REQ) | Verified (18 REQ) | Split (24 REQ) | Final (24 REQ) |
|---|---|---|---|---|
| Golden cases covered (judge 1) | 20.0% | 37.8% | 62.2% | 68.2% |
| Golden cases covered (judge 2) | n/a | n/a | n/a | 84.1% |
| Unsupported-detail rate (judge) | 8.2% | 0.0% | 0.0% | 0.0% |
| Flagged for human review | 55.6% | 23.8% | 22.2% | 25.9% |
| Input tokens | 45.6k | 80.2k | 127.4k | 128.7k |

What the numbers say:

- **Requirement quality drove the gain, not the prompt.** Where a requirement was still marked "Verify", the generator guessed, and those cases were routed to a human. After verification the unsupported rate fell to zero.
- **Judge choice matters.** A second judge model rated the final run 7 cases higher (84.1% against 68.2%) and was more lenient on all 8 cases they disagreed on, so the final result is reported as a range. Both judges found no unsupported cases and agreed on the weak spots.
- **I found a bug in my own harness.** A comparison that looked precise was built on a stale golden set and mismatched requirements. Each run now saves the requirements it saw.
- **The four-case cap per requirement is now the main limit.** 15 of 24 requirements hit it.
- **Caveat:** the golden set and the requirements were built together, so this measures coverage of a co-developed reference set, not general accuracy.

The first prompt iteration (v1.1 to v1.4) and the full analysis are in the [case study](docs/case-study.md).

## Quick start

Requires Python 3 and an Anthropic API key. The API is billed separately from a Claude subscription.

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"      # Windows PowerShell: $env:ANTHROPIC_API_KEY="your-key"

python src/generate.py --dry-run          # check parsing, no API call, no cost
python src/generate.py --only REQ-001 SYN-001   # try two requirements first
python src/generate.py                    # all requirements; writes eval/runs/run_<timestamp>.json
```

Score a run:

```
python eval/evaluate.py --runs eval/runs/<run file>             # free metrics, no API call
python eval/evaluate.py --runs eval/runs/<run file> --judge     # adds LLM-judge metrics (uses the API)
JUDGE_MODEL="<another model>" python eval/evaluate.py --runs eval/runs/<run file> --judge
```

A run made before runs saved their own requirements needs `--run-spec RUNFILE=SPECFILE`, pointing at the requirements file it used (see `data/specs/archive/`). Details: [src/README.md](src/README.md) and [eval/README.md](eval/README.md).

Never commit your API key. `.env` is in `.gitignore`.

## Repo structure

```
docs/    Case study
data/
  specs/                 Paraphrased requirements (current file, archive of earlier versions, README)
  golden_set.json        46 reference test cases (44 scored; 2 awaiting spec confirmation)
  golden_set_change_log.md   Why each golden case changed
src/     generate.py: the pipeline
eval/    evaluate.py: the harness; runs/ and results/ hold outputs
```

## Design in brief

| Decision | Why |
|---|---|
| One API call per requirement | Every test case traces to exactly one requirement |
| Strict JSON schema, nullable fields | Output is always structured, and the model can say what is missing |
| `auto` tool choice with validation and retries | The model rejects a forced `tool_choice`, so the guarantee moved into code |
| Rules in code, not the prompt | Vague requirements get no cases; empty results for clear requirements are retried and flagged |
| Rule-based human-review routing | Which requirements need a person is decided in code, not by the model |
| Intent-level LLM judge | Requirement coverage alone says "covered" while a specific test intent is missing |

## Limitations

- Each configuration was run once, so generation variance is unknown.
- The two judges differed by 7 covered cases on the final run. I have not hand-checked their 8 disagreements.
- Two golden cases are unresolved and not scored. The amount-precision rule comes from the ISO 20022 type and should be confirmed against the v3.1.10 schema.
- One domain slice and one generator model. The results may not transfer.
- The near-duplicate and invented-HTTP-code checks are heuristics.

## Roadmap

- [x] v0.1 Repo setup and project spec
- [x] v0.2 Choose public spec and build golden set (46 cases, 44 scored)
- [x] v0.3 First working test-case generator
- [x] v0.4 Evaluation harness and baseline results
- [x] v0.5 Prompt A/B comparison and requirement verification (model comparison still to do)
- [ ] v0.6 Human-in-the-loop routing and audit trail (rule-based routing and run logs in place; reviewer workflow still to do)
- [ ] v1.0 Repeated runs, hand-check of judge disagreements, prompt-caching test, final case study

## Data and confidentiality

Only public or synthetic data is used. The official specification is not copied into this repo: requirements are my own paraphrases with IDs and a verification status (`Seen`, `Verified` or `Verify`). No employer or client material is included.

## Skills demonstrated

Requirements-to-test traceability; structured output with JSON schemas; prompt iteration driven by measured failures; evaluation design (golden set, intent-level judging, A/B comparison); finding and fixing a flaw in my own evaluation harness; human-in-the-loop routing; enforcing rules in code rather than in prompts; honest reporting of limits.

*Built with Claude. Holder of the Claude Certified Associate, Developer, and Architect certifications (Foundations and Professional levels).*
