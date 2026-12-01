# Evaluation

`evaluate.py` (v0.4) scores generator runs in `eval/runs/` against `data/golden_set.json`.

## Run

```
python eval/evaluate.py --runs eval/runs/<run file>                      # free, no API call
python eval/evaluate.py --runs eval/runs/<run A> eval/runs/<run B>      # side-by-side A/B
python eval/evaluate.py --runs eval/runs/<run file> --judge             # adds LLM-judge metrics (uses the API)
```

Optional: `--price-in` and `--price-out` (USD per million tokens, from the pricing page) add a cost estimate. Set `JUDGE_MODEL` to judge with a different model than the one that generated the tests.

Results are written to `eval/results/` as a Markdown report and a JSON detail file.

## Metrics

| Metric | Meaning |
|---|---|
| Requirement coverage | Share of requirements with at least one generated test case |
| Synthetic probes detected / flagged with no invented cases | Vague SYN requirements called ambiguous, and whether the model also wrote test cases for them anyway |
| Seen requirements flagged ambiguous | False-alarm proxy: well-defined requirements the model called ambiguous |
| Flagged for human review | How often a person is asked to look |
| Invented HTTP codes | Test cases containing status codes not in the requirements (pattern match) |
| Near-duplicate cases | Cases whose title is a near-twin of an earlier case anywhere in the run (heuristic) |
| Golden covered / partial (judge) | Golden cases whose test intent is covered, matched by intent not requirement ID |
| Unsupported-detail rate (judge) | Generated cases that add specifics not in the requirements |
| Tokens, latency | Cost and speed |

Reviewer edit rate is manual: sample generated cases and record how many needed changes.

## Notes

- Golden cases that still contain `{PLACEHOLDERS}` are reported as unresolved and are not scored.
- The judge is an LLM and can be wrong. Spot-check its verdicts in the JSON detail file.
