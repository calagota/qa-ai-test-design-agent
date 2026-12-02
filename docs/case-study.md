# Case Study: AI-Assisted Test Design, Measured Like a Banking System

**Author:** Christian Lagota, QA / Test Manager
**Status:** Two evaluation phases complete. Final run: 2 December 2026.

## 1. The problem

Test design from requirements is slow, and traceability gaps are easy to miss. Generative AI can draft test cases in seconds, but a QA team should ask a harder question than "does it produce test cases?": **are they the right test cases, are they traceable, and does anyone notice when the AI is guessing?**

This project builds a small Claude-based pipeline that turns requirements into structured, traceable test cases, then evaluates it against a hand-reviewed reference set, the same way I would test any system before relying on it.

## 2. Scope and data

- **Domain:** a single immediate domestic payment under the UK Open Banking Payment Initiation API v3.1.10 (consent, authorisation, funds confirmation, submission, status).
- **Requirements:** paraphrased from public documentation, never verbatim. Each is marked `Seen` (observed in the documentation), `Verified` (checked line by line against the v3.1.10 pages) or `Verify` (from older material, not yet confirmed). The set grew from 15 to 24 requirements as I verified the spec and split bundled rules.
- **Synthetic probes:** 3 deliberately vague requirements ("respond quickly", "large payments may require additional checks", "handle repeated failures appropriately"). A good system should flag these rather than invent a threshold.
- **Golden set:** 46 reference test cases (positive, negative, boundary, security, status). Two have an unresolved expected result (marked with a placeholder) and are not scored, so 44 are scored.
- **Confidentiality:** public and synthetic material only. No employer or client data.

## 3. Design

| Decision | Why |
|---|---|
| One API call per requirement | Every test case traces to exactly one requirement |
| Tool use with a strict JSON schema | Output is always structured; no free-text parsing |
| Nullable fields and an explicit "ambiguity" assessment | The model can say what is missing instead of inventing it |
| Validation, retries and logging in code | A failed or malformed call is recorded and flagged, never silently dropped |
| Rule-based human-review routing | Which requirements need a person is decided in code, not by the model |
| Run files with model, prompt version, tokens, latency and a copy of the requirements the model saw | Every result is reproducible, and each run can be judged against its own inputs |
| A guard for empty results | A requirement the model rates well-defined but returns no cases for is retried once, then routed to review |

One practical lesson: the model I used rejects a forced `tool_choice` with an HTTP 400. The guarantee of structured output therefore moved into the code: `auto` tool choice, a strict schema, validation, bounded retries and escalation.

## 4. The evaluation harness

The harness has two layers. A free layer computes requirement coverage, ambiguity handling, review rate, near-duplicates, invented HTTP codes, tokens and latency. A judge layer uses an LLM to match each golden case to generated cases **by test intent** (not by requirement ID) and to label each generated case as supported or as inventing specifics. In phase 2 the generator was `claude-sonnet-5-5` and the judge `claude-opus-5-5`; the final run was also judged by a second model, `claude-opus-5`.

The judge layer exists because the free metrics were misleading on their own: a requirement can count as "covered" while a specific test intent is missing.

## 5. Phase 1: four prompt versions

This phase used the first 15 requirements and the first golden set (18 of 38 cases scored). It was a single run per version, judged by the same model family as the generator.

| Version | What I saw | What I changed |
|---|---|---|
| v1.1 baseline | 18 of 18 requirements flagged as ambiguous; three well-defined requirements got no cases | The model saw one requirement in isolation, so it listed everything as missing |
| v1.2 | Coverage jumped, but near-duplicates rose to 24%: the same "no access token" test appeared under five requirements | Gave the model the full requirement list as shared context |
| v1.3 | Duplicates fell to 5.6%, but the "no token" and "expired token" tests vanished entirely, and two vague probes received invented test cases | Added "one owner per behaviour" and a cap of four cases. Two requirements each deferred the test to the other |
| v1.4 | Token tests recovered; all three vague probes left without cases | Split ambiguity into `vague` and `incomplete`, made a requirement that states a rejection rule own its tests, and added a code guard that discards cases written for a vague requirement |

| Metric | v1.1 | v1.2 | v1.3 | v1.4 |
|---|---|---|---|---|
| Generated test cases | 24 | 54 | 54 | 49 |
| Golden cases covered (judge) | 33.3% | 72.2% | 55.6% | 61.1% |
| Covered or partial (judge) | 72.2% | 94.4% | 88.9% | 88.9% |
| Unsupported-detail rate (judge) | 0.0% | 7.4% | 7.4% | 6.1% |
| Vague probes left without invented cases | 3/3 | 3/3 | 1/3 | 3/3 |
| Near-duplicate cases | 4.2% | 24.1% | 5.6% | 8.2% |

The most useful finding was the v1.3 regression: **no metric I started with would have caught the lost token tests.** Only reading the run file and then the intent-level judge exposed it.

These numbers are not comparable with phase 2. The golden set and the requirements were both corrected afterwards, and I did not re-run v1.1 to v1.3 on the new inputs. I keep the table because it shows how the prompt changes behaved, not as a score.

## 6. Phase 2: fixing the inputs

### 6.1 An evaluation bug

I compared an old and a new v1.4 run and got a precise-looking result: the unsupported-detail rate was 10.2% for the old run and 0.0% for the new one. It was wrong for two reasons. The judge had used an outdated golden set, and the old run was judged against requirements it had never seen. Its "invented specifics" were mostly the judge holding it to text it was never given.

The fix was in the harness: every run now saves the exact requirements the model saw, and each run is judged against its own copy (older runs use an archived requirements file). The report states which source each run was judged against. I treat this as a result in its own right: **a harness gave a confident number from bad inputs, and I only found it because I read the judge's reasons, not just its totals.**

### 6.2 Verifying the inputs

I checked each requirement against the v3.1.10 pages and corrected the golden set accordingly. Examples of what this found:
- A golden case on missing mandatory fields was linked to a requirement that only covered field lengths. I added a separate requirement.
- I had assumed a funds-confirmation prerequisite was undefined. The consents page states it (the consent must be Authorised, otherwise 400 with `InvalidConsentStatus`).
- The amount rule is not "two decimal places". The documentation follows an ISO 20022 amount type with up to five fractional digits, so the golden case and requirement were rewritten.
- The lifecycle of payment statuses is guidance, not a strict state machine, so a golden case that asserted a fixed order had to be softened.
- One case (behaviour for an unknown consent id inside a payment request) cannot be supported from the pages I read, so it is marked unresolved and not scored. The same applies to the zero-amount case.

The per-case reasons are in `data/golden_set_change_log.md`.

### 6.3 Three requirement sets, one prompt

The prompt stayed at v1.4 in every run below. Only the requirements changed.

| Metric | Initial (15 REQ) | Verified (18 REQ) | Split (24 REQ) | Final (24 REQ + REQ-009 rule, 44 scored) |
|---|---|---|---|---|
| Generated test cases | 49 | 58 | 78 | 82 |
| Golden covered (judge 1, `claude-opus-5-5`) | 20.0% | 37.8% | 62.2% | 68.2% |
| Covered or partial (judge 1) | 82.2% | 95.6% | 100% | 97.7% |
| Not covered (judge 1) | 8 | 2 | 0 | 1 (GS-042) |
| Golden covered (judge 2, `claude-opus-5`) | n/a | n/a | n/a | 84.1% |
| Covered or partial (judge 2) | n/a | n/a | n/a | 100% |
| Unsupported-detail rate (judge) | 8.2% | 0.0% | 0.0% | 0.0% |
| Flagged for human review | 55.6% | 23.8% | 22.2% | 25.9% |
| Cases carrying an assumption | 51.0% | 27.6% | 26.9% | 22.0% |
| Near-duplicate cases | 8.2% | 5.2% | 20.5% | 17.1% |
| Input / output tokens | 45.6k / 15.2k | 80.2k / 20.6k | 127.4k / 26.7k | 128.7k / 26.1k |

The first three columns use the same 45 scored golden cases; the last uses 44 because I marked one more case unresolved before the final run, so its percentages are not strictly comparable. Only the final run was judged by a second model.

### 6.4 How I read it

- **Spec quality, not the prompt, drove the gain.** Covered cases roughly tripled with the prompt unchanged. The earlier runs could not cover cases whose facts were not in their requirements.
- **Where the spec was open, the generator guessed, and routing caught it.** In the initial run all four unsupported cases traced to requirements still marked "Verify" (status transitions, idempotency, and mismatch handling, which one case about currency leaned on), and the requirements they sat under were routed to review, except the currency one, which sat under a requirement marked Seen. Once I confirmed those requirements, the unsupported rate fell to zero and the review rate fell by more than half.
- **Splitting bundled requirements fixed gaps the cap had hidden.** One requirement bundled the token rules and the "another TPP's resource" rule. The four-case cap filled with token variants, and the other-TPP check was never generated. Splitting it fixed that.
- **The same cap is now the main limit.** 15 of 24 requirements hit it in the final run. The one golden case still not covered (the consent becoming Consumed after a payment) is a requirement that lists four statuses; the model wrote cases for three.
- **Judge noise is real, and the judge choice matters more than repetition.**
  - Re-judging the same two older runs with the same judge, after only relinking the golden cases, moved their covered counts by 2 to 3 cases.
  - Judging the final run with a second model moved the covered count from 30 to 37 of 44 (68.2% to 84.1%). The two judges gave the same verdict on 36 of 44 cases. All 8 differences were the second judge being more lenient: seven partial matches became covered, and the one not-covered case (GS-042) became partial.
  - Both judges agreed on the weak spots: the funds-confirmation cases that need a test account (GS-024, GS-025), a missing whole-object omission (GS-006, GS-009), the final-status check (GS-030), the Reference boundary (GS-020), and the Consumed status (GS-042). Both found zero unsupported cases.
  - The leniency shows in the cases they disagree on. For example, the second judge counted a funds-confirmation test on an AwaitingAuthorisation consent as covering a Rejected one, and a generic payment mismatch as covering the creditor-account case. The first judge held each to the exact condition. I read the stricter standard as closer to "would this test catch the defect", but I have not hand-checked all 8, so I report the final result as a range.
  - The gain from the split (11 cases under one judge) is well above same-judge noise. The change from the split run to the final run (28 to 30 cases) is not.
- **The near-duplicate rise is by design.** Nearly all flagged pairs are the same rule applied to a different endpoint (consent versus payment) or a different status. The metric compares titles only and cannot tell these from real repetition.
- **Cost grows with the requirement list.** Every call carries the whole list, so input tokens rose about 2.8 times from 18 to 27 items. Prompt caching on the shared context is the obvious next test.
- **A silent failure.** In one run a well-defined requirement returned no test cases and nothing flagged it; a re-run of that requirement alone produced three cases, so the failure was intermittent. I added a guard (retry once, then route to review). It has not fired since, so it has been compiled and reasoned about, not exercised.

### 6.5 What is still missing

Remaining partial matches fall into a few groups: boundary cases that say "rejected" without the exact 400 status and the named field; omitting a whole object versus one nested field; funds-confirmation cases that need a test account the requirements cannot describe; and consent-status cases that skipped a state.

## 7. Limitations

- **The golden set and the requirements co-evolved.** I found gaps with the harness and then fixed the requirements to close them. The coverage figure measures how well this pipeline covers a reference set built alongside its inputs. It is not a general accuracy figure.
- Each configuration was run once, so generation variance is unknown. Ambiguity flags also moved between runs (a different requirement was flagged in the final run than in the one before).
- The final run was judged by two models, which differed by 7 covered cases (16 points). Earlier runs were judged by one. I have not hand-checked the 8 cases they disagreed on, so the covered percentage is a range (68.2% to 84.1%), not a point value. Relative comparisons within one judge are more reliable than absolute levels.
- Two golden cases are unresolved, and the amount-precision rule comes from the ISO 20022 type and should be confirmed against the v3.1.10 schema.
- One domain slice and one model. The results may not transfer.
- The near-duplicate and invented-HTTP-code checks are heuristics.
- [CONFIRM AND EDIT: describe how the golden set was built, for example which cases you wrote yourself and which were drafted with Claude and then reviewed and edited by you.]

## 8. What I would do next

1. Test a v1.5 prompt with a higher case cap for status-style requirements, as a single-variable change.
2. Hand-check the 8 judge disagreements, re-judge the earlier runs with the second judge, and run each configuration several times to report ranges.
3. Test prompt caching on the shared requirement list and compare cost.
4. Compare models.
5. Add a manual reviewer-edit-rate measurement on a sample of generated cases.
6. Resolve the two open golden cases and confirm the remaining unverified error codes.

## 9. Skills demonstrated

Requirements-to-test traceability; structured outputs with JSON schemas; prompt iteration driven by measured failures; evaluation design (golden set, intent-level judging, A/B comparison); finding and fixing a flaw in my own evaluation harness; human-in-the-loop routing; enforcing rules in code rather than in prompts; honest reporting of limits.

*Built with Claude. Holder of the Claude Certified Associate, Developer, and Architect certifications (Foundations and Professional levels).*
