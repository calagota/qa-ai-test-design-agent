# AI-Assisted Test Design with an Evaluation Harness

> A Claude-based pipeline that turns requirements into traceable test cases, with human review checkpoints and a measurable evaluation framework.

**Author:** Christian Lagota, QA / Test Manager
**Status:** Work in progress (v0.1: project setup)

## Why this project

Test design from requirements is slow, and traceability gaps slip through. This project explores how Claude can help QA teams design tests faster **without losing control of quality**, and how to measure whether the AI is actually helping.

## What it does (target scope)

1. Reads a requirements/spec document (public or synthetic only).
2. Produces structured test cases (JSON schema) linked to requirement IDs.
3. Flags ambiguous or missing requirements instead of inventing details.
4. Routes low-confidence items to a human reviewer.
5. Is evaluated against a hand-built golden set.

## Evaluation metrics

| Metric | What it tells us |
|---|---|
| Requirement coverage | Are all requirements tested? |
| Hallucinated requirements | Does the AI invent things not in the spec? |
| Duplicate rate | Is output padded? |
| Reviewer edit rate | How much human rework is needed? |
| Cost and latency per spec | Is it practical? |

## Repo structure

```
docs/    Case study, design decisions, governance notes
data/    Public/synthetic specs and the golden test set
src/     Pipeline code
eval/    Evaluation harness and results
```

## Roadmap

- [ ] v0.1 Repo setup and project spec
- [ ] v0.2 Choose public spec and build golden set
- [ ] v0.3 First working test-case generator
- [ ] v0.4 Evaluation harness and baseline results
- [ ] v0.5 Prompt/model comparison (A/B)
- [ ] v0.6 Human-in-the-loop routing and audit trail
- [ ] v1.0 Case study write-up

## Data and confidentiality

Only public or synthetic data is used. No employer or client material is included.

## Skills demonstrated

Structured output with JSON schemas, prompt engineering, evaluation design, A/B testing, human-in-the-loop governance, cost/latency trade-offs.
