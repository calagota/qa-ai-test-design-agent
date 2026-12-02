## Results so far

Two phases, both with a single run per configuration. Phase 1 compared four prompt versions. Phase 2 held the prompt at v1.4 and improved the inputs (generator `claude-sonnet-5-5`, judge `claude-opus-5-5`, 44 of 46 golden cases scored in the final run; the final run was also judged by `claude-opus-5`).

**Phase 2: same prompt, better requirements**

| Metric | Initial (15 REQ) | Verified (18 REQ) | Split (24 REQ) | Final (24 REQ) |
|---|---|---|---|---|
| Golden cases covered (judge 1) | 20.0% | 37.8% | 62.2% | 68.2% |
| Golden cases covered (judge 2) | n/a | n/a | n/a | 84.1% |
| Covered or partial (judge 1) | 82.2% | 95.6% | 100% | 97.7% |
| Unsupported-detail rate (judge) | 8.2% | 0.0% | 0.0% | 0.0% |
| Flagged for human review | 55.6% | 23.8% | 22.2% | 25.9% |
| Input tokens | 45.6k | 80.2k | 127.4k | 128.7k |

**Takeaways**

- Requirement quality drove the gain, not the prompt. Where a requirement was still marked "Verify", the generator guessed, and those cases were routed to a human. After verification the unsupported rate fell to zero.
- Splitting bundled requirements exposed cases the four-case cap had hidden. That cap is now the main limit.
- Re-judging the same runs with the same judge moved counts by 2 to 3 cases. A second judge model rated the final run 7 cases higher (84.1% against 68.2%), and was more lenient on all 8 cases they disagreed on, so I report the final result as a range. Both judges found no unsupported cases and agreed on the weak spots. The final run is not a significant improvement over the split run.
- I found and fixed a bug in my own harness: a comparison that looked precise was built on a stale golden set and mismatched requirements. Each run now saves the requirements it saw.
- Caveat: the golden set and requirements were built together, so this measures coverage of a co-developed reference set, not general accuracy.

**Phase 1 (first prompt iteration, earlier inputs, 18 of 38 golden cases scored)**

| Metric | v1.1 | v1.2 | v1.3 | v1.4 |
|---|---|---|---|---|
| Golden cases covered (judge) | 33.3% | 72.2% | 55.6% | 61.1% |
| Vague probes left without invented cases | 3/3 | 3/3 | 1/3 | 3/3 |
| Near-duplicate cases | 4.2% | 24.1% | 5.6% | 8.2% |

v1.2 added shared context (more recall, more repetition), v1.3 added "one owner per behaviour" (less repetition, lost token tests), and v1.4 split ambiguity into `vague` and `incomplete` and enforces "vague gets no cases" in code. These numbers are not comparable with phase 2.

Full write-up: [docs/case-study.md](docs/case-study.md). To reproduce: see `src/README.md` and `eval/README.md`.

## Roadmap

- [x] v0.1 Repo setup and project spec
- [x] v0.2 Choose public spec and build golden set (46 cases, 44 scored; 2 awaiting spec confirmation)
- [x] v0.3 First working test-case generator
- [x] v0.4 Evaluation harness and baseline results
- [x] v0.5 Prompt A/B comparison and requirement verification (model comparison still to do)
- [ ] v0.6 Human-in-the-loop routing and audit trail (rule-based routing and run logs in place; reviewer workflow still to do)
- [ ] v1.0 Repeated runs, hand-check of judge disagreements, prompt-caching test, final case study
