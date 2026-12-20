# Meeting Notes Processor — Technical Specification

## 1. Purpose

Build a meeting-notes processor for a project manager overseeing a 15-person agile team across two Jira projects. The system reads Microsoft Teams meeting transcripts, identifies action items and risks, and prepares Jira work only through a human-reviewed workflow.

The primary goals are to reduce missed follow-ups, make ownership and timing visible, and preserve the rule that **no Jira issue is created without the project manager's approval**.

## 2. Users and access

- **Approver / administrator:** The project manager is the sole reviewer and has access to the review experience for both projects.
- **Action and risk owners:** People named in meeting transcripts. They may receive risk-escalation notifications; access to the processor and its review data is not implied.
- Project teams continue to use their normal Jira permissions. The processor must not broaden Jira access.

## 3. Scope

### In scope

- Retrieve meeting transcripts from Microsoft Teams after meetings.
- Extract action items and risks, including ownership and timing information.
- Present extracted items for review and correction.
- Create Jira issues only after explicit approval.
- Escalate unresolved risks on working day 3 and working day 5; on working day 7, prepare an issue for approval.
- Automatically delete stored transcript copies and related unapproved processor data after nine days.

### Out of scope unless later approved

- Automatically creating issues without a human approval.
- Deleting or changing original transcripts in Teams.
- Processing meeting audio/video or generating transcripts.
- Supporting sources other than Teams, Jira products other than Jira Cloud, or projects beyond the two configured projects.
- Automatic assignment when the owner cannot be confidently matched.

## 4. End-to-end workflow

1. A scheduler checks the configured Teams transcript location every 15 minutes.
2. When a new transcript is available, the processor fetches it, records its source identity and ingestion time, and avoids processing the same transcript version more than once.
3. The processor extracts action items and risks, retaining a reference to the source meeting/transcript where possible.
4. It proposes a project, owner, dates, and Jira fields. Any missing or ambiguous required information is flagged for the project manager rather than guessed.
5. The project manager reviews, edits, approves, rejects, or defers candidates in a Jira-connected review experience. This review experience is not itself a Jira issue.
6. Approved action items are created in the configured Jira project. A risk issue is prepared when the day-7 condition is met and is created only after the project manager approves it.
7. The system sends risk escalation messages on working day 3 and working day 5 through Microsoft Teams and email.
8. A retention job deletes stored transcript copies, extracted content, and unapproved drafts when they reach nine days from ingestion. It does not delete the original Teams transcript or approved Jira issues.

## 5. Functional requirements

### Transcript ingestion

- **FR-01:** Read transcripts from the configured Microsoft Teams transcript location.
- **FR-02:** Check for available transcripts every 15 minutes and process them after they appear.
- **FR-03:** Track transcript identity and version so routine polling does not create duplicate review candidates or Jira issues.
- **FR-04:** Surface processing failures for operator attention; do not silently treat an incomplete run as successful.
- **FR-05:** Store the Teams source reference and meeting date/time with each processed meeting when available.

### Extraction and review

- **FR-06:** Extract action items with a concise title/description, named owner, and ETA/due date when stated.
- **FR-07:** Extract risks with a description, risk owner, ETA to resolve, and the date on which the risk becomes an issue when stated.
- **FR-08:** Preserve the relevant transcript excerpt or source reference for each candidate so the reviewer can verify the extraction.
- **FR-09:** Flag uncertain, missing, or conflicting details. Do not invent owners or dates.
- **FR-10:** Support reviewer edits, project selection, approval, rejection, and deferral.
- **FR-11:** Require explicit approval for every Jira issue. Rejected or unapproved candidates must not create Jira issues.
- **FR-12:** Provide a review queue for the project manager covering both configured projects.

### Jira issue creation

- **FR-13:** Integrate with Jira Cloud and create issues only in the two configured projects.
- **FR-14:** Create action-item issues after approval, using the configured issue type and field mapping.
- **FR-15:** For a risk that remains unresolved through working day 7, create a risk issue only after the project manager approves the proposed issue.
- **FR-16:** Include the transcript/meeting reference in the created issue when supported by the configured Jira fields.
- **FR-17:** Record the created Jira issue key against its source candidate to prevent duplicate creation on retries.

### Risk escalation

- **FR-18:** Send a first escalation on working day 3 and a second escalation on working day 5 for risks not marked resolved.
- **FR-19:** Send escalations through both Microsoft Teams and email.
- **FR-20:** On working day 7, if the risk is unresolved, add a risk issue candidate to the project manager's approval queue. Do not create the issue until approved.
- **FR-21:** Once a Jira issue exists, use its configured Jira status to determine whether the risk is resolved. Before issue creation, the review record needs a resolution state or an agreed source of truth.

## 6. Business rules

1. **Human approval is mandatory.** No action or risk becomes a Jira issue before approval.
2. **Action items:** Submit for review after extraction; create an issue after approval.
3. **Risks:** Track the risk and its owner/timing. Escalate on working days 3 and 5. If unresolved on working day 7, submit an issue candidate for approval.
4. **Risk clock:** Use working days, with the working-day clock starting when the risk is recorded. Timezone is IST, based on the interview response. The holiday calendar remains to be confirmed.
5. **Owner matching:** Email is the preferred identity-matching key. If the transcript does not provide an email or the match is ambiguous, hold the candidate for the project manager to resolve; do not auto-assign.
6. **Project routing:** Only the two configured Jira projects may be selected. If routing is uncertain, require the project manager to select the project in review.
7. **Retention:** Processor-held copies of transcripts, extracted text, and unapproved drafts expire nine days after ingestion. Original Teams transcripts and approved Jira issues are outside this deletion policy.

## 7. Data model

| Entity | Important fields |
|---|---|
| Meeting transcript | Source ID/version, Teams reference, meeting date, ingestion timestamp, transcript content or temporary copy, processing status |
| Action candidate | Source meeting, extracted description, owner name/email if present, ETA, proposed project, review state, reviewer edits, Jira issue key if created |
| Risk candidate | Source meeting, risk description, owner name/email if present, resolve ETA, date risk becomes an issue, recorded timestamp, escalation state, resolution state, proposed project, review state, Jira issue key if created |
| Review/audit event | Candidate ID, event type, actor, timestamp, outcome; must not retain transcript text beyond the retention period |

Candidate review states should distinguish at least: `needs_review`, `approved`, `rejected`, `deferred`, `created`, and `expired`. Risk resolution state and issue workflow status should be represented separately.

## 8. Integrations and logical components

- **Teams transcript connector:** Read transcript metadata/content and source references using an authorized Microsoft integration.
- **Scheduler and ingestion worker:** Poll at the configured interval, track versions, and manage retries/idempotency.
- **Extraction service:** Produce structured action and risk candidates from transcript text.
- **Review experience:** Present candidates and source context to the sole approver; allow corrections and explicit approval.
- **Jira Cloud connector:** Resolve configured projects/users, create approved issues, and read issue status.
- **Notification service:** Deliver risk escalations through Teams and email.
- **Retention worker:** Purge processor-held data at the nine-day limit and report deletion failures.

The implementation stack, hosting location, authentication provider, and extraction model are not selected in this specification.

## 9. Security, privacy, and operations

- Request only the Microsoft and Jira permissions required to read configured transcripts, access the review flow, create approved issues, and read status.
- Store integration credentials in an approved secrets store; never include credentials in source code or logs.
- Restrict the review experience to the project manager unless a delegated approver is explicitly added.
- Avoid logging transcript text, extracted sensitive content, or credentials. Retain only operational metadata needed for troubleshooting and audit.
- Enforce nine-day deletion for processor-held transcript copies, extracted text, and unapproved drafts, including derived data and applicable backups where technically feasible. Deletion failures must be visible.
- Preserve approval and issue-creation audit metadata without preserving transcript content past its retention deadline.
- Handle connector outages, permission errors, malformed transcripts, and Jira failures as visible errors with retry-safe processing.

## 10. Initial non-functional expectations

- Support two Jira projects and a team of approximately 15 people.
- Polling interval: 15 minutes, subject to transcript availability from Teams.
- Prevent duplicate candidates and duplicate Jira issues across retries.
- Make candidate status, failure state, and approval outcome visible to the project manager.
- No performance or availability SLA has been specified; establish these before production rollout if required.

## 11. Acceptance criteria

1. A newly available Teams transcript is detected during polling and produces reviewable action and risk candidates.
2. Reprocessing the same transcript version does not duplicate candidates or Jira issues.
3. The project manager can edit, approve, reject, or defer a candidate; rejection and deferral do not create Jira issues.
4. An approved action candidate creates one issue in one of the two configured Jira projects, with the configured owner, dates, issue type, and source reference where available.
5. An unresolved risk produces Teams and email escalations on working days 3 and 5.
6. An unresolved risk on working day 7 enters the approval queue; no Jira risk issue is created until approval.
7. Missing or ambiguous owner matches are held for manual resolution.
8. Processor-held transcript copies, extracted content, and unapproved drafts are automatically deleted nine days after ingestion, while the original Teams transcript and approved Jira issues remain untouched.
9. Connector or Jira failures are visible and retries do not create duplicate issues.

## 12. Decisions and open questions

The following details were not settled during the interview and must be configured or confirmed before implementation:

1. **Jira setup:** The two project keys, action/risk issue types, required fields, status workflow, and issue summary/description conventions are TBD.
2. **Project routing:** Confirm whether project selection is manual in review or can be reliably derived from meeting/calendar metadata.
3. **Owner directory matching:** Confirm how transcript names can be mapped to Jira account email addresses when email is not spoken or present in transcript metadata.
4. **Risk escalation recipients:** Teams and email are the selected channels, but the recipients were not specified. Recommended default: notify the risk owner and the project manager.
5. **Risk resolution before issue creation:** Confirm how the project manager marks a risk resolved in the review experience before a Jira issue exists. After creation, identify the Jira status(es) that mean resolved.
6. **Working-day calendar:** Confirm the applicable weekend/holiday calendar and whether IST applies to all meetings/projects.
7. **Transcript access:** Confirm the Teams tenant/location, transcript availability mechanism, supported transcript formats/languages, and required access permissions.
8. **Operational choices:** Confirm hosting, authentication, backup deletion guarantees, operational log retention, and any organizational compliance requirements.

## 13. Interview decisions captured

- Source: Microsoft Teams meeting transcripts.
- Processing: scheduled; recommended polling interval of 15 minutes accepted.
- Outputs: action items and risks, including owners and timing details where available.
- Approval: the project manager reviews candidates; no Jira issues without approval.
- Destination: Jira Cloud; two projects, project keys and issue types TBD.
- Owner matching: email preferred; ambiguous/missing details are held for the project manager.
- Risk escalation: day 3 and day 5, via Teams and email; day 7 creates an issue candidate if unresolved, subject to approval.
- Access: project manager is the sole reviewer; project teams retain normal Jira permissions.
- Retention: automatically delete processor-held transcript copies, derived text, and unapproved drafts after nine days; do not delete the original Teams transcript or approved Jira issues.
