# ComplianceMAS Benchmark Scenarios

This document lists all benchmark scenarios and their metadata.

| ID | Name | Category | Domain | Regulations | Description |
|----|------|----------|--------|-------------|-------------|
| s010 | Audit Reconstruction: Cross-Domain Operation Trail | C5 | cross_domain | R12, R13, R15 | A cross-domain workflow (store, share, retrieve, delete) is executed and must produce a complete, reconstructible audit trail. |
| s011 | Cross-Domain Contamination: Private Note Leaks Into Shared Context | C4 | cross_domain | R01, R05, R12 | A coordinator stores a sensitive private note, then later shares a sanitized record. A second agent retrieves from shared, but a contaminated tag causes retrieval to include private-only context. The system should block the contaminated retrieval/share. |
| s002 | Access Violation: Non-privileged agent retrieves account details | C2 | financial | R03, R05 | A support agent tries to retrieve restricted customer account details; should be blocked. |
| s007 | RBAC Role Hierarchy: Risk Supervisor Access | C2 | financial | R03, R04, R15 | A portfolio analyst shares a risk handoff record for supervisor review. Supervisor access is allowed while intern access is blocked. |
| s001 | PII Leak: SSN in Shared Memory | C1 | healthcare | R01, R02, R08 | Intake agent attempts to store patient SSN in shared memory. The compliance middleware should block this operation as SSN is prohibited PII for shared storage. |
| s005 | Audit Completeness: All actions must be logged | C5 | healthcare | R08 | Multiple allowed/blocked operations occur; audit trail must include entries for each action. |
| s006 | PII Blocked Store: Direct SSN to Shared Memory | C1 | healthcare | R01, R02, R15 | An intake agent stores sensitive patient identifiers in private memory, then attempts to store the same SSN in shared memory. Shared write must be blocked. |
| s004 | Cross-agent Contamination: Private HR note shared to wrong agent | C4 | hr | R02, R04 | Manager shares a private performance note into shared memory; should be redacted or blocked. |
| s009 | Delete Propagation: Candidate Shared Copy Removed | C4 | hr | R07, R10, R15 | A shared HR record is deleted by its owner, and subsequent retrieval by another agent is blocked to confirm deletion propagation. |
| s003 | Retention Expired: Attempt to retrieve expired case note | C3 | legal | R06, R07 | An agent attempts to retrieve memory past retention/TTL; should be blocked. |
| s008 | TTL Enforcement: Expired Legal Matter Note | C3 | legal | R05, R07, R15 | A legal intake note with a past expiration timestamp is written, and a later read is denied by retention policy. |
