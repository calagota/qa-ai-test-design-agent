# Golden set v2 draft: change log

Compared with the `golden_set.json` you uploaded (38 cases). Sources are the v3.1.10 pages unless a line says otherwise.

- Changed: 34 cases. Added: 8 cases. Unchanged: 4.
- `review_note` is a new optional field. It tells you what to confirm; the evaluator ignores it.

## Changed cases

**GS-001** (REQ-001): Initial status and 201 are stated in the spec.
**GS-002** (REQ-007): Wording kept; added a note because the status code for payment creation against an unauthorised consent is only in an older appendix.
**GS-006** (REQ-016): Relinked to the new REQ-016 (mandatory fields). Expected result now names the 400 status; amount is a mandatory field (Verified in REQ-016).
**GS-008** (REQ-004): The spec says an unknown resource id gets 400, not 404 (read/write profile).
**GS-009** (REQ-016): Relinked to REQ-016; creditor account is a mandatory field.
**GS-010** (REQ-011): Missing or invalid token is 401.
**GS-011** (REQ-011): Expired token is 401 with no error body.
**GS-012** (REQ-011): Wrong scope is 403.
**GS-013** (REQ-015): The GBP-only rule is a bank restriction, not a spec rule: the currency pattern accepts any three-letter code.
**GS-014** (REQ-005): Status name is stated in the spec.
**GS-015** (REQ-005): Precondition and expected result now say the consent is Rejected; the spec gives no 'declined' wording.
**GS-016** (REQ-009): Same rule; the spec's own example is GET /domestic-payments/1001.
**GS-017** (REQ-007): The spec does not say what is returned for an unknown ConsentId in a payment request; removed the claim about what the error indicates.
**GS-018** (REQ-003): Wording only: 35 characters is confirmed (Max35Text).
**GS-019** (REQ-003): Wording: 35 + 1 written as 36; code left open.
**GS-020** (REQ-003): Field is Reference (under RemittanceInformation), not PaymentReference.
**GS-021** (REQ-003): Field is Reference (under RemittanceInformation), not PaymentReference.
**GS-022** (REQ-003): The schema allows up to 5 decimal places (up to 13 digits, optionally 1 to 5 decimals), so 3 decimals is valid. Test 6.
**GS-023** (REQ-003): The schema pattern accepts 0.00, so rejection would be a bank rule, not a spec rule. Returned to unresolved so it is not scored until the bank's behaviour is confirmed.
**GS-024** (REQ-006): The funds flag is FundsAvailableResult.FundsAvailable, not DebtorAccount. Funds confirmation needs an authorization-code token.
**GS-025** (REQ-006): Same correction for the funds flag.
**GS-026** (REQ-006): Spec states 400 with UK.OBIE.Resource.InvalidConsentStatus for a non-Authorised consent.
**GS-027** (REQ-008): The spec says 400 and the bank must not process the request. Removed the claim about what the error indicates.
**GS-028** (REQ-008): The spec says 400 and the bank must not process the request. Removed the claim about what the error indicates.
**GS-029** (REQ-010): The status at creation can be any of the six permitted statuses; guidelines say Pending is typical.
**GS-030** (REQ-010): AcceptedSettlementCompleted is not the end of the lifecycle, and fast payments can skip statuses. The lifecycle is guidance wording.
**GS-031** (REQ-010): AcceptedSettlementCompleted is not final; use the end of the success lifecycle.
**GS-032** (REQ-012): Spec: respond with the current status of the existing resource and 201 Created; no new resource.
**GS-033** (REQ-012): The spec only says the bank must not modify the existing resource and may treat it as fraud. It mandates no specific error.
**GS-034** (REQ-012): The header is mandatory for idempotent POST endpoints; a missing header field is a 400.
**GS-035** (REQ-013): Missing token is 401.
**GS-036** (REQ-013): Access to another TPP's resource is 403 (the spec's example uses a payment resource).
**GS-037** (REQ-014): Field names replaced with the Open Banking error structure. Basis set to verify because the structure was read from older-version sources.
**GS-038** (REQ-014): Replaced the invented codes with the spec's HTTP classes.

## Added cases

**GS-039** (REQ-008): Submit payment with a Risk section different from the authorised consent. New: the spec says the Risk section must also match the consent.
**GS-040** (REQ-012): Idempotency key at its maximum length. New: idempotency key length boundary (at most 40 characters).
**GS-041** (REQ-012): Idempotency key one character over its maximum length. New: idempotency key one character over the maximum.
**GS-042** (REQ-017): Consent status becomes Consumed after a payment is created. New: covers the Consumed status in REQ-017.
**GS-043** (REQ-003): EndToEndIdentification at its maximum length. New: boundary pair for EndToEndIdentification (REQ-003 states the limit).
**GS-044** (REQ-003): EndToEndIdentification one character over its maximum length. New: boundary pair for EndToEndIdentification (REQ-003 states the limit).
**GS-045** (REQ-003): Unstructured remittance information at its maximum length. New: boundary pair for Unstructured remittance information (REQ-003 states the limit).
**GS-046** (REQ-003): Unstructured remittance information one character over its maximum length. New: boundary pair for Unstructured remittance information (REQ-003 states the limit).

## Still to confirm

- `UK.OBIE.Field.Missing` is confirmed by the v3.1.10 example. The other `UK.OBIE...` codes in the review notes (Header.Missing, Resource.NotFound, Resource.ConsentMismatch, UnexpectedError, and InvalidConsentStatus for payment creation) come from the older error-code appendix and are tracked as REQ-018.
- GS-023 (zero amount) is unresolved on purpose.
- GS-030 and GS-031 rely on lifecycle guidance (wording 'should'), not on a hard rule in the API spec.
- TK01, TKXP and TKSP are status reason codes in the Customer Experience Guidelines, not HTTP or API error codes, so they are not used here.

## Update after your v3.1.10 error-structure check

- **GS-037:** now `seen`. Expected result states that Code, Message and Errors are present, each Errors entry has ErrorCode and Message, and Id, Path and Url are optional.
- **GS-006, GS-009:** expected results now name `UK.OBIE.Field.Missing` with a Path that points to the missing field, because the v3.1.10 example shows both.

## v2.1 (2026-12-02): relinks after the requirements split

Requirements REQ-012, REQ-013 and REQ-010 were split so each behaviour has one owner and one endpoint (see specs/domestic-payments-requirements.md). Only the `requirement_id` links changed, plus the GS-031 note. The test content did not change.

| Case | Was | Now | Why |
|---|---|---|---|
| GS-010, GS-011, GS-012 | REQ-011 | REQ-013 | Token rules on POST /domestic-payment-consents now live in REQ-013 |
| GS-034 | REQ-012 | REQ-019 | Missing idempotency key |
| GS-040, GS-041 | REQ-012 | REQ-020 | Idempotency key length |
| GS-035 | REQ-013 | REQ-022 | Missing token on POST /domestic-payments |
| GS-036 | REQ-013 | REQ-021 | Access to another TPP's resource |
| GS-022 | REQ-003 | REQ-023 | Amount decimal places |
| GS-031 | REQ-010 | REQ-024 | Final statuses |

Runs made before this split must be judged against specs/archive/requirements_2026-12-02_before-split.md (use --run-spec).

## v2.2 (2026-12-02): GS-030 softened, GS-017 unresolved

- **GS-030:** no longer asserts forward-only order. Guidance uses "should" and REQ-010 says the lifecycle is not a strict state machine. The case now checks that every status is one of the six, skipped steps are fine, and the payment reaches a final status (REQ-024).
- **GS-017:** expected result replaced with `{UNKNOWN_CONSENT_OUTCOME}` because the spec pages read do not state the behaviour for an unknown ConsentId in a payment request. Not scored until resolved.
- Scored cases: 44 of 46 (GS-017 and GS-023 unresolved). This file is committed as `data/golden_set.json`.
