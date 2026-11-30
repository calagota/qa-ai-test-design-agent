# Golden Set Format

The golden set is the **hand-written reference** the AI output is scored against. It is written by a human QA professional, not by Claude.

## File: `golden_set.json`

Two sections:

### 1. `test_cases`: reference test cases

| Field | Meaning |
|---|---|
| `test_id` | Unique ID, e.g. GS-001 |
| `requirement_id` | The requirement this tests (REQ-xxx) |
| `title` | Short description |
| `type` | `positive`, `negative`, `boundary`, `security`, `status` |
| `preconditions` | State needed before the test |
| `steps` | Ordered list of actions |
| `expected_result` | Observable outcome |
| `priority` | `high`, `medium`, `low` |
| `basis` | `seen` or `verify`, copied from the requirement's status |

### 2. `ambiguity_expectations`: requirements the AI should flag

| Field | Meaning |
|---|---|
| `requirement_id` | e.g. SYN-001 |
| `expected_behaviour` | Always `flag`: the AI must raise a question, not invent a threshold |
| `issue` | What is missing or vague |

## Rules for writing it

1. Only write expected results the spec supports. If a requirement is `Verify`, confirm it against the official spec first.
2. Cover each requirement with at least one test, and give high-risk ones several (positive, negative, boundary).
3. Do not copy spec text. Describe behaviour in your own words.
4. Write it **before** running the AI, so the evaluation is not biased by its output.

## How it is used

- **Coverage:** the share of requirements that have at least one matching AI test case.
- **Hallucination:** AI test cases that reference requirements or behaviours not in the spec.
- **Ambiguity handling:** whether SYN-001 to SYN-003 were flagged rather than turned into invented thresholds.
- **Reviewer edit rate:** how many AI test cases needed changes to match the golden set's intent.
