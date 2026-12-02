# Specs

## Source

Requirements here are based on the **UK Open Banking Read/Write Payment Initiation API**, domestic payments slice.

- Official spec repo: https://github.com/OpenBankingUK/read-write-api-specs
- Open Banking terms: https://www.openbanking.org.uk/terms

## Licence and usage

The official specification is **not copied** into this repo. `domestic-payments-requirements.md` contains **my own paraphrased requirement statements**, each with an ID, plus clearly labelled synthetic requirements. Check the Open Banking terms before adding any verbatim excerpts.

## Scope

In scope: single immediate domestic payment in GBP (consent, authorisation, funds confirmation, submission, status).
Out of scope: scheduled payments, standing orders, international and file payments, VRP.

## Verification status

Each requirement carries a status:

- **Seen**: the behaviour was seen in public API documentation (a bank's published implementation of the spec).
- **Verify**: drafted from general knowledge of the spec and **must be checked against the official spec** before it goes into the golden set.
- **Verified**: confirmed against the official specification (UK Open Banking Read/Write API v3.1.10) by the author, and the requirement text states the confirmed facts.
