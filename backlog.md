# Meeting Notes Processor - Implementation Backlog

Source: [project_spec.md](/Users/anuj_kohli/Workspace/hello-genai/work/module03-task/project_spec.md)

## Backlog conventions

- **Priority:** MoSCoW (Must, Should, Could, Won't)
- **MVP:** The smallest deployable slice that proves transcript ingestion through human-approved Jira issue creation.
- **Phasing:** MVP first, followed by full requirement coverage and production polish.
- **Checkbox text:** Tasks are specific, actionable, and should be completed independently enough to produce a verifiable result.

Dependencies on configuration decisions in sections 12 and 13 must be resolved before implementation work that consumes those values. Initially assume IST, working-day calendars without holidays, manual project routing, manual resolution before Jira issue creation, and risk owner plus project manager as escalation recipients; replace these defaults with confirmed values.

## 1. Setup

### MVP setup - Must

- [ ] **MUST** Confirm and record the implementation stack, hosting location, database, queue or scheduler mechanism, and authentication approach.
- [ ] **MUST** Create the application repository structure with separate modules for Teams, extraction, review, Jira, notification, scheduling, retention, configuration, and shared data types.
- [ ] **MUST** Add dependency manifests and lockfiles for the chosen language and runtime.
- [ ] **MUST** Configure local development, test, lint, formatting, and build commands.
- [ ] **MUST** Add environment-based configuration for tenant IDs, endpoints, secrets, project keys, issue types, polling interval, retention period, timezone, and notification recipients.
- [ ] **MUST** Add a secrets abstraction and verify that credentials are read only from the approved secrets store or local-development environment variables.
- [ ] **MUST** Configure structured operational logging that excludes transcript text, extracted sensitive content, credentials, and tokens.
- [ ] **MUST** Add a migration mechanism and initialize the database for transcripts, candidates, review/audit events, and issue keys. (GitHub issue #2)
- [ ] **MUST** Define configuration and schema validation that fails startup when required integrations or project mappings are missing.
- [ ] **MUST** Create synthetic or anonymized fixture transcripts for development and tests. (GitHub issue #3)

### Configuration decisions - Must

- [ ] **MUST** Obtain the Microsoft tenant, Teams transcript location, supported transcript format, language, API mechanism, and least-privilege permissions.
- [ ] **MUST** Obtain the two Jira project keys and confirm that only those projects are selectable.
- [ ] **MUST** Map action-item and risk issue types, required fields, summary conventions, description conventions, and source-reference field support.
- [ ] **MUST** Confirm Jira status values or workflow transitions that indicate a risk is resolved after issue creation.
- [ ] **MUST** Confirm the owner directory source and email-based matching rules, including ambiguity and missing-email behavior.
- [ ] **MUST** Confirm the working-day calendar, weekends, holidays, timezone, and risk-clock start-time behavior.
- [ ] **MUST** Confirm whether project routing is manual or derivable from meeting metadata.
- [ ] **MUST** Confirm risk notification recipients and escalation templates.
- [ ] **MUST** Confirm the approved data deletion mechanism, backup handling, and operational log retention period.

### Full setup and infrastructure - Should

- [ ] **SHOULD** Add separate development, test, and production configuration profiles.
- [ ] **SHOULD** Configure CI to run formatting, linting, unit tests, migrations, and security checks.
- [ ] **SHOULD** Add infrastructure as code for the application, scheduler, database, secrets, networking, and notification integrations.
- [ ] **SHOULD** Establish metrics, health checks, dashboards, and alert destinations.
- [ ] **SHOULD** Create an operator-runbook skeleton covering connector, Jira, and retention failures. (GitHub issues #1, #4)

## 2. Core Features

### MVP data model and retention - Must

- [ ] **MUST** Implement the MeetingTranscript entity with source ID, source version, Teams reference, meeting date/time, ingestion timestamp, processing state, and temporary content location.
- [ ] **MUST** Implement the ActionCandidate entity with source meeting, extracted description, owner name/email, ETA, proposed project, review state, reviewer edits, and created Jira issue key.
- [ ] **MUST** Implement the RiskCandidate entity with source meeting, risk description, owner name/email, resolve ETA, issue date, recorded timestamp, escalation state, resolution state, proposed project, review state, and Jira issue key.
- [ ] **MUST** Implement ReviewAuditEvent with candidate ID, event type, actor, timestamp, and outcome without storing transcript text.
- [ ] **MUST** Support candidate states: needs_review, approved, rejected, deferred, created, and expired.
- [ ] **MUST** Keep risk resolution state separate from Jira issue workflow status.
- [ ] **MUST** Add database constraints and indexes that enforce one logical candidate creation and prevent duplicate issue-key association.
- [ ] **MUST** Implement deletion of processor-held transcript copies, extracted text, derived data, and unapproved drafts exactly nine days after ingestion.
- [ ] **MUST** Mark deleted or expired candidates consistently and record deletion/audit metadata without retaining transcript content.
- [ ] **MUST** Expose retention-job start, success, failure, records scanned, and records deleted as operational metadata.

### MVP Teams ingestion - Must

- [ ] **MUST** Implement an authorized Teams transcript connector for the configured tenant and transcript location.
- [ ] **MUST** Parse supported transcript formats and normalize speaker, text, meeting date, source reference, source ID, and version.
- [ ] **MUST** Implement a scheduler that checks the configured location every 15 minutes.
- [ ] **MUST** Record each source identity and version before extraction begins.
- [ ] **MUST** Make ingestion idempotent so reprocessing the same source ID and version creates no duplicate candidates or Jira issues.
- [ ] **MUST** Implement retries for transient Teams, network, and permission failures.
- [ ] **MUST** Surface failed or incomplete polls and transcript fetches in operator-visible status.
- [ ] **MUST** Store the meeting/transcript source reference and meeting date/time with each processed meeting when available.
- [ ] **SHOULD** Implement bounded backoff and retry limits for connector failures.

### MVP extraction - Must

- [ ] **MUST** Implement extraction of concise action-item title and description, named owner, and ETA/due date when stated.
- [ ] **MUST** Implement extraction of risk description, risk owner, ETA to resolve, and potential issue date when stated.
- [ ] **MUST** Preserve a relevant transcript excerpt or a source reference for every reviewable candidate.
- [ ] **MUST** Return structured uncertainty flags for missing, conflicting, or ambiguous owners, dates, projects, and required fields.
- [ ] **MUST** Never infer or invent an owner or date from insufficient evidence.
- [ ] **MUST** Include source meeting/version metadata in each extracted candidate.
- [ ] **MUST** Produce review-ready output even when extraction is partial, with incomplete fields explicitly marked.
- [ ] **SHOULD** Add extraction quality telemetry that records candidate count and uncertainty count without storing transcript text.

### MVP review experience - Must

- [ ] **MUST** Restrict access to the project manager as the sole approver unless an explicitly delegated approver is configured.
- [ ] **MUST** Implement a review queue containing action and risk candidates for both configured projects.
- [ ] **MUST** Add filtering and sorting for candidate type, project, state, owner, risk stage, and ingestion date.
- [ ] **MUST** Display the extracted value, uncertainty flags, source reference or excerpt, and relevant meeting metadata.
- [ ] **MUST** Allow the approver to edit title, description, owner, ETA, project, and configurable Jira fields.
- [ ] **MUST** Require project selection if project routing is uncertain.
- [ ] **MUST** Allow an explicit approve, reject, or defer action for every candidate.
- [ ] **MUST** Record actor, timestamp, decision, and reviewer edits for every review event.
- [ ] **MUST** Ensure reject and defer decisions can never trigger Jira issue creation.
- [ ] **MUST** Prevent approval of a candidate with unresolved required fields or unresolved owner ambiguity.
- [ ] **MUST** Add an issue-preview view that shows the exact proposed Jira fields before approval.

### MVP Jira creation - Must

- [ ] **MUST** Implement an authorized Jira Cloud connector for only the two configured projects.
- [ ] **MUST** Resolve configured project, issue type, owner, required fields, and field mappings before issue creation.
- [ ] **MUST** Create an action-item issue only after an explicit approval event.
- [ ] **MUST** Refuse to create issues for rejected, deferred, needs-review, or expired candidates.
- [ ] **MUST** Attach or reference the Teams meeting/transcript source where supported by the configured Jira fields.
- [ ] **MUST** Persist the created Jira issue key against the source candidate atomically with the candidate created state.
- [ ] **MUST** Prevent duplicate issue creation across retries by checking persisted issue key and candidate state before any Jira request.
- [ ] **MUST** Surface Jira validation, authentication, permission, and network failures with retry-safe status.
- [ ] **MUST** Retry transient Jira failures without creating duplicate issues.

### MVP risk processing - Must

- [ ] **MUST** Implement a working-day clock starting from recorded risk time using IST and the confirmed calendar.
- [ ] **MUST** Add a resolution state for risks before Jira issue creation.
- [ ] **MUST** Allow the project manager to mark a pre-creation risk as resolved or unresolved.
- [ ] **SHOULD** Implement idempotent scheduling for working-day 3 and day 5 escalation checks.
- [ ] **SHOULD** Implement Teams and email escalation delivery for unresolved risks on working days 3 and 5.
- [ ] **SHOULD** Prevent duplicate escalation notifications for the same risk and escalation day.
- [ ] **SHOULD** On working day 7, add an unresolved risk as a needs-review risk issue candidate.
- [ ] **SHOULD** Create no Jira risk issue until the candidate receives explicit approval.
- [ ] **SHOULD** Once a Jira issue exists, resolve risk state from configured Jira resolved statuses.

### Full feature expansion - Could

- [ ] **COULD** Add owner ambiguity resolution with candidate directory matches and reviewer selection.
- [ ] **COULD** Add candidate reassignment or manual project routing beyond the two configured projects if later approved.
- [ ] **COULD** Add bulk review actions while preserving explicit approval for every candidate.
- [ ] **COULD** Add richer search across candidate type, owner, project, and state.
- [ ] **COULD** Add optional comments or reviewer notes to audit events.
- [ ] **COULD** Add configurable issue templates for future issue types.

## 3. Integration

### MVP integration - Must

- [ ] **MUST** Implement Teams OAuth or approved service authentication and token refresh.
- [ ] **MUST** Implement Jira OAuth or approved service authentication and token refresh.
- [ ] **MUST** Configure least-privilege Teams permissions for reading configured transcripts only.
- [ ] **MUST** Configure least-privilege Jira permissions for configured-project read/create/status operations.
- [ ] **MUST** Implement integration configuration validation and startup connectivity checks.
- [ ] **MUST** Add connector health status for Teams, extraction, Jira, notifications, scheduling, database, and retention.
- [ ] **MUST** Implement retry-safe integration adapters with a shared error model and visible failure state.
- [ ] **MUST** Verify that no integration credential or sensitive transcript content appears in logs or audit events.

### Email and Teams notifications - Should

- [ ] **SHOULD** Implement Teams escalation delivery using an approved integration or workflow.
- [ ] **SHOULD** Implement email escalation delivery using an approved mail provider.
- [ ] **SHOULD** Implement notification recipients for risk owner and project manager after confirmation.
- [ ] **SHOULD** Include candidate description, owner, risk age, resolution state, and secure review link in escalation notifications.
- [ ] **SHOULD** Record notification day, channel, recipient, delivery state, and retry outcome without transcript content.
- [ ] **SHOULD** Add retry and failure handling for partial Teams/email delivery.

### Production integrations - Could

- [ ] **COULD** Add hosted secret rotation support.
- [ ] **COULD** Add connector API webhook or event support if Teams availability mechanisms support it.
- [ ] **COULD** Add Jira webhooks for faster issue-status resolution.

## 4. Testing

### Unit and component tests - Must

- [ ] **MUST** Test Teams metadata parsing and supported-format normalization.
- [ ] **MUST** Test source ID and version idempotency for duplicate transcript polling.
- [ ] **MUST** Test extraction of action candidates with owner and ETA present.
- [ ] **MUST** Test extraction of action candidates with missing or conflicting owner and ETA values.
- [ ] **MUST** Test extraction of risk candidates with risk owner, resolve ETA, and issue date.
- [ ] **MUST** Test uncertainty flags and verify that owners and dates are never invented.
- [ ] **MUST** Test candidate state transitions, including needs_review to approved, rejected, deferred, created, and expired.
- [ ] **MUST** Test review edit persistence and audit-event creation.
- [ ] **MUST** Test required-field and owner-ambiguity approval guards.
- [ ] **MUST** Test risk working-day calculations across weekends and confirmed holidays in IST.
- [ ] **MUST** Test day 3, day 5, and day 7 scheduling boundaries.
- [ ] **MUST** Test risk resolution state independently from Jira issue status.
- [ ] **MUST** Test retention cutoff behavior at nine days and exact deletion boundaries.
- [ ] **MUST** Test that original Teams transcripts and approved Jira issues are outside the deletion scope.
- [ ] **MUST** Test Jira field mapping, source-reference inclusion, and issue-key persistence.
- [ ] **MUST** Test rejection and deferral do not create Jira issues.

### Integration tests - Must

- [ ] **MUST** Run a Teams polling-to-candidate integration test with a fixture transcript.
- [ ] **MUST** Run a review-edit-approve-to-Jira integration test for an action candidate.
- [ ] **MUST** Run a duplicate reprocessing test and prove no duplicate candidate or Jira issue is created.
- [ ] **MUST** Run a retry test that proves a failed Jira response cannot create duplicate issues.
- [ ] **MUST** Run a partial extraction test and prove ambiguous fields remain review-gated.
- [ ] **MUST** Run risk day 3 and day 5 notification integration tests with mocked Teams and email providers.
- [ ] **MUST** Run the risk day 7 approval-gate test and prove no issue is created before approval.
- [ ] **MUST** Run retention integration tests with synthetic processor data and verify deletion failure visibility.
- [ ] **MUST** Run authorized-access tests that prove only the project manager can approve candidates.

### End-to-end acceptance tests - Must

- [ ] **MUST** Verify acceptance criterion 1: a newly available transcript is detected and produces reviewable candidates.
- [ ] **MUST** Verify acceptance criterion 2: reprocessing a transcript version creates no duplicates.
- [ ] **MUST** Verify acceptance criterion 3: edit, approve, reject, and defer behavior works as specified.
- [ ] **MUST** Verify acceptance criterion 4: approved action creation produces exactly one issue in one configured project.
- [ ] **MUST** Verify acceptance criterion 5: unresolved risks trigger day 3 and day 5 notifications through both channels.
- [ ] **MUST** Verify acceptance criterion 6: unresolved risks enter day 7 review and remain uncreated until approval.
- [ ] **MUST** Verify acceptance criterion 7: missing or ambiguous owner matches remain unresolved for manual action.
- [ ] **MUST** Verify acceptance criterion 8: nine-day processor retention is enforced without deleting source or created Jira issues.
- [ ] **MUST** Verify acceptance criterion 9: connector failures are visible and retries remain duplicate-free.

### Security, resilience, and performance tests - Should

- [ ] **SHOULD** Add secret scanning and dependency vulnerability checks to CI.
- [ ] **SHOULD** Test unauthorized review or approval attempts are denied.
- [ ] **SHOULD** Test that transcript text and extraction content do not appear in logs or audit text.
- [ ] **SHOULD** Test malformed transcript and incomplete extraction behavior.
- [ ] **SHOULD** Test connector outage and database outage visibility.
- [ ] **SHOULD** Test retention deletion failures remain visible after retries.
- [ ] **SHOULD** Establish baseline load and polling behavior for two projects and approximately 15 owners.
- [ ] **SHOULD** Rehearse backup restoration and verify backup deletion obligations where technically feasible.

### Quality gates - Must

- [ ] **MUST** Resolve all blocking test failures before MVP release.
- [ ] **MUST** Complete manual security and privacy review of integrations, logs, storage, and deletion behavior.
- [ ] **MUST** Complete a human-reviewed pilot with approved, rejected, deferred, ambiguous, and duplicate cases.
- [ ] **SHOULD** Document measured release risks and accepted exceptions.

## 5. Documentation

### MVP documentation - Must

- [ ] **MUST** Document architecture and data flow from Teams transcript ingestion through review and Jira issue creation.
- [ ] **MUST** Document entity definitions, candidate states, review states, resolution states, and audit events.
- [ ] **MUST** Document Teams and Jira application setup, permissions, credentials, project keys, issue types, field mappings, and source references.
- [ ] **MUST** Document the 15-minute polling flow and source ID/version idempotency behavior.
- [ ] **MUST** Document manual project routing and owner-matching rules.
- [ ] **MUST** Document the human approval rules and provide screenshots or a walkthrough of approve, reject, defer, and edit actions.
- [ ] **MUST** Document the working-day 3, 5, and 7 risk workflow and resolution source of truth.
- [ ] **MUST** Document the nine-day retention scope and explicit exclusions for original Teams transcripts and Jira issues.
- [ ] **MUST** Create setup instructions for local development and test fixtures.
- [ ] **MUST** Create an operator runbook for ingestion failures, Jira failures, notification failures, and retention failures.
- [ ] **MUST** Document configuration values and their required ownership/approval.
- [ ] **MUST** Document privacy boundaries: transcript and derived-data handling, log restrictions, and access control.

### Operational documentation - Should

- [ ] **SHOULD** Add deployment and rollback procedures.
- [ ] **SHOULD** Add dashboard and alert descriptions for operators.
- [ ] **SHOULD** Add incident-response guidance for connector outages and missed escalations.
- [ ] **SHOULD** Add backup and deletion verification procedures.
- [ ] **SHOULD** Add release, support, and escalation ownership documentation.
- [ ] **SHOULD** Record unresolved non-functional expectations and confirm availability or performance targets before production.

### Future scope - Won't in MVP

- [ ] **WON'T** Implement automatic Jira issue creation without human approval.
- [ ] **WON'T** Delete or modify original Teams transcripts.
- [ ] **WON'T** Process audio or video or generate transcripts.
- [ ] **WON'T** Support transcript sources outside Microsoft Teams.
- [ ] **WON'T** Support Jira products outside Jira Cloud.
- [ ] **WON'T** Support projects beyond the two configured Jira projects.
- [ ] **WON'T** Automatically assign owners when matching is ambiguous or email is unavailable.
- [ ] **WON'T** Add delegated approvers unless later explicitly approved.
- [ ] **WON'T** Add a production SLA commitment without a separately approved availability and performance requirement.
