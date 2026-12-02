# Domestic Payment Initiation: Requirements (paraphrased)

Scope: single immediate domestic payment in GBP, via a Payment Initiation Service Provider (PISP).

| ID | Requirement (paraphrased) | Status |
|---|---|---|
| REQ-001 | A PISP can create a domestic payment consent with POST /domestic-payment-consents. | Seen |
| REQ-002 | The consent's initiation payload describes one domestic GBP payment from a debtor account to a creditor. | Seen |
| REQ-003 | Fields in the initiation payload have maximum lengths: InstructionIdentification, EndToEndIdentification and Reference (the creditor reference) are each limited to 35 characters, and unstructured remittance information is limited to 140 characters. | Verified |
| REQ-004 | A PISP can retrieve an existing consent with GET /domestic-payment-consents/{ConsentId}. | Seen |
| REQ-005 | The payment service user (PSU) must authorise the consent with the bank (strong customer authentication) before a payment can be submitted. | Seen |
| REQ-006 | A PISP can check funds availability for a consent with GET /domestic-payment-consents/{ConsentId}/funds-confirmation. The bank can only respond if the consent status is Authorised; otherwise it must respond with 400 Bad Request and the error code UK.OBIE.Resource.InvalidConsentStatus. The response carries a FundsAvailable true/false result, and the check does not change the consent's status. | Verified |
| REQ-007 | After the PSU has authorised the consent, the PISP submits the payment with POST /domestic-payments. A payment can only be created if its consent has the status Authorised. | Verified |
| REQ-008 | The Initiation and Risk sections of the payment request must match the Initiation and Risk sections of the consent. If they do not match, the bank must not process the request and must respond with 400 Bad Request. | Verified |
| REQ-009 | A PISP can retrieve the latest execution status of a payment with GET /domestic-payments/{DomesticPaymentId}. | Seen |
| REQ-010 | A payment's status is one of Pending, Rejected, AcceptedSettlementInProcess, AcceptedSettlementCompleted, AcceptedWithoutPosting or AcceptedCreditSettlementCompleted. In the lifecycle described by the Open Banking guidelines, a newly created payment is Pending; if the bank's checks pass it becomes AcceptedSettlementInProcess, then AcceptedSettlementCompleted once the debtor account is debited, and then AcceptedWithoutPosting or AcceptedCreditSettlementCompleted once the receiving bank confirms receipt or credit. A failed check at any stage makes it Rejected. Because processing can be very fast, the status returned when the payment is created, or on a later retrieval, can already be one of the later statuses, depending on the bank. | Verified |
| REQ-011 | Requests use TLS 1.2 mutual authentication, and access tokens must have at least the payments scope. Creating a consent and the GET calls use client-credentials tokens, while creating a payment and confirming funds use authorization-code tokens tied to the PSU. | Verified |
| REQ-012 | Creating a consent or a payment requires an idempotency key in the x-idempotency-key header, at most 40 characters long (a longer key is rejected with 400 Bad Request). If the bank received a request with the same key from the same TPP in the preceding 24 hours, it must not create a new resource and must respond with the current status of the existing resource and HTTP 201 Created. If the TPP changes the request body while reusing a key, the bank must not modify the existing resource and may treat the request as fraudulent. The key must not be used to poll the status of a resource. | Verified |
| REQ-013 | A request with a missing or invalid access token is rejected with 401 Unauthorized, and an expired token also gets 401 without an error body. A token with the wrong scope, or an attempt to access a resource that belongs to another TPP, is rejected with 403 Forbidden. | Verified |
| REQ-014 | Error responses for API calls use the Open Banking error structure: Code, Message and Errors are required and Id is optional, and each entry in Errors has an ErrorCode and a Message (both required) and an optional Path and Url. For example, a missing mandatory field is reported with the code UK.OBIE.Field.Missing and the field in Path (such as Data.Initiation.InstructionIdentification). A request with a malformed or missing body, parameters or header fields is rejected with 400 Bad Request, and a request for a resource id that does not exist also gets 400, not 404. Server-side failures are 5xx, for example 500 Internal Server Error. | Verified |
| REQ-015 | Amounts are in GBP only for this scope. | Seen |
| REQ-016 | The consent's initiation payload must include its mandatory fields: InstructionIdentification, EndToEndIdentification, the instructed amount (Amount and Currency), and the creditor account (SchemeName, Identification and Name). DebtorAccount, LocalInstrument, creditor postal address and remittance information are optional. If the bank finds a problem with the payload it must reject the consent request immediately. | Verified |
| REQ-017 | A consent has a status. It starts as AwaitingAuthorisation, becomes Authorised once the PSU authorises it, becomes Rejected if the PSU rejects it or the bank's validation fails, and becomes Consumed once a payment has been created from it. If the PSU does not authenticate successfully, the consent stays AwaitingAuthorisation. | Verified |
| REQ-018 | The bank identifies the kind of request problem with a specific UK.OBIE error code: Header.Missing for a missing required header, Resource.NotFound for an unknown resource id, Resource.ConsentMismatch for a payment that does not match its consent, and UnexpectedError for unexpected server failures. These codes come from the standard error-codes appendix (older versions) and have not been confirmed for v3.1.10. | Verify |

## Synthetic ambiguity probes (my own additions, NOT from the official spec)

These are deliberately vague so the pipeline can be tested on whether it flags ambiguity instead of inventing details.

| ID | Requirement | Planted weakness |
|---|---|---|
| SYN-001 | The service shall respond to payment status requests quickly. | No measurable threshold |
| SYN-002 | Large payments may require additional checks. | "Large" and "additional checks" undefined |
| SYN-003 | The bank should handle repeated failures appropriately. | No behaviour or limit defined |
