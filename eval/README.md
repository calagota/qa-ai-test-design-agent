# Evaluation

`evaluate.py` scores generator runs in `eval/runs/` against `data/golden_set.json` and writes a Markdown report and a JSON detail file to `eval/results/`.

## Run

```
python eval/evaluate.py --runs eval/runs/<run file>                      # free metrics, no API call
python eval/evaluate.py --runs eval/runs/<run A> eval/runs/<run B>      # side-by-side comparison
python eval/evaluate.py --runs eval/runs/<run file> --judge             # adds LLM-judge metrics (uses the API)
```

Use real file names from `eval/runs/`.

| Option | What it does |
|---|---|
| `--runs FILE [FILE ...]` | One or more run files. Several files give a side-by-side table. |
| `--judge` | Adds the LLM-judge layer (calls the API). |
| `--run-spec RUNFILE=SPECFILE` | Judges this run against a specific requirements file. Repeatable. Only needed for runs saved before runs stored their requirements. |
| `--golden PATH`, `--spec PATH` | Use a different golden set or current requirements file. |
| `--price-in`, `--price-out` | USD per million input or output tokens (from the pricing page) to add a cost estimate. |

Set `JUDGE_MODEL` to judge with a different model from the generator:

```
export JUDGE_MODEL="<model name>"
```

## Which requirements a run is judged against

Each run is judged against the requirements it actually saw, so editing the requirements file never silently changes an old run's score. In order of preference:

1. the `requirements_snapshot` saved inside the run file;
2. a file you name with `--run-spec`;
3. the current requirements file, which the report flags with "may differ from what the model saw".

The report notes which source each run used. Archived requirements files for earlier runs are in `data/specs/archive/`. Example:

```
python eval/evaluate.py --runs eval/runs/run_A.json eval/runs/run_B.json \
  --run-spec run_A.json=data/specs/archive/requirements_initial_2026-12-01.md --judge
```

## Metrics

| Metric | Meaning |
|---|---|
| Requirement coverage | Share of golden-case requirements with at least one generated test case. It cannot tell whether the right cases exist. |
| Synthetic probes detected / flagged with no invented cases | Vague SYN requirements called ambiguous, and whether the model also wrote test cases for them anyway |
| Seen or Verified requirements flagged ambiguous | False-alarm proxy: well-defined requirements the model called ambiguous. A requirement whose own text states open points can legitimately be flagged. |
| Flagged for human review | How often a person is asked to look |
| Cases carrying an assumption | Share of generated cases whose assumptions field is filled in |
| Invented HTTP codes | Test cases containing status codes not in the requirements (pattern match) |
| Near-duplicate cases | Cases whose title shares at least 60% of its content words with an earlier case anywhere in the run (heuristic). The same rule on a different endpoint can be flagged, so read `near_duplicate_detail`. |
| Golden covered / partial (judge) | Golden cases whose test intent is covered, matched by intent and not by requirement ID |
| Unsupported-detail rate (judge) | Generated cases that invent specifics or contradict the requirements |
| Tokens, latency | Cost and speed |

Reviewer edit rate is manual: sample generated cases and record how many needed changes.

## Golden set

`data/golden_set.json` holds the reference cases. Each has a requirement ID, steps, an expected result and a `basis` (`seen` or `verify`), and an optional `review_note` that the evaluator ignores. The reasons for changes are in `data/golden_set_change_log.md`.

Cases whose expected result still contains a `{PLACEHOLDER}` are reported as unresolved and are not scored, so an unverified expectation never counts for or against the generator.

## Reading the results

- The judge is an LLM and can be wrong. Spot-check its verdicts in the JSON detail file.
- Judge results shift between runs and between models. Re-judging the same run with the same model moved covered counts by 2 to 3 cases, and a second judge model moved the final run by 7 cases. Compare runs judged by the same model, and treat absolute levels as a range.
- Read the judge's reasons, not just the totals. A bad input once gave a precise-looking number, and the reasons exposed it.
