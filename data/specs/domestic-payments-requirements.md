# Domestic Payment Initiation: Requirements (paraphrased)

Scope: single immediate domestic payment in GBP, via a Payment Initiation Service Provider (PISP).

| ID | Requirement (paraphrased) | Status |
|---|---|---|
| REQ-001 | A PISP can create a domestic payment consent with POST /domestic-payment-consents. | Seen |
| REQ-002 | The consent's initiation payload describes one domestic GBP payment from a debtor account to a creditor. | Seen |
| REQ-003 | Fields in the initiation payload have length and format limits (for example InstructionIdentification and Reference). Exact limits must be confirmed from the official spec. | Verify |
| REQ-004 | A PISP can retrieve an existing consent with GET /domestic-payment-consents/{ConsentId}. | Seen |
| REQ-005 | The payment service user (PSU) must authorise the consent with the bank (strong customer authentication) before a payment can be submitted. | Seen |
| REQ-006 | A PISP can check funds availability for a consent with GET /domestic-payment-consents/{ConsentId}/funds-confirmation. Preconditions (for example consent status) must be confirmed. | Verify |
| REQ-007 | After authorisation, the PISP submits the payment with POST /domestic-payments. | Seen |
| REQ-008 | The submitted payment must match the initiation details in the authorised consent. Handling of a mismatch must be confirmed. | Verify |
| REQ-009 | A PISP can retrieve the latest execution status of a payment with GET /domestic-payments/{DomesticPaymentId}. | Seen |
| REQ-010 | Payment status moves through defined states. The set of states and allowed transitions must be confirmed. | Verify |
| REQ-011 | Requests are protected by TLS and OAuth 2.0 tokens scoped for payments. | Seen |
| REQ-012 | Submitting the same payment request twice must not create two payments (idempotency). Mechanism and window must be confirmed. | Verify |
| REQ-013 | Requests without a valid token, or with an unauthorised consent, are rejected with an error. Exact codes must be confirmed. | Verify |
| REQ-014 | Errors use a standard error response structure, with server-side failures distinguished from client errors. | Verify |
| REQ-015 | Amounts are in GBP only for this scope. | Seen |

## Synthetic ambiguity probes (my own additions, NOT from the official spec)

These are deliberately vague so the pipeline can be tested on whether it flags ambiguity instead of inventing details.

| ID | Requirement | Planted weakness |
|---|---|---|
| SYN-001 | The service shall respond to payment status requests quickly. | No measurable threshold |
| SYN-002 | Large payments may require additional checks. | "Large" and "additional checks" undefined |
| SYN-003 | The bank should handle repeated failures appropriately. | No behaviour or limit defined |
