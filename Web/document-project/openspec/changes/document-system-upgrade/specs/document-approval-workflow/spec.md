# Document Approval Workflow Specification

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Requested project admin position: `requested_role = project_admin`

## ADDED Requirements

### Requirement: Document status state machine
The system SHALL support four document statuses: draft, pending_approval, approved, rejected.

#### Scenario: Initial status is pending_approval
- **WHEN** document is uploaded
- **THEN** the system SHALL set status to pending_approval

#### Scenario: Approval transitions to approved
- **WHEN** approver approves a pending_approval document
- **THEN** the system SHALL transition status to approved

#### Scenario: Rejection transitions to rejected
- **WHEN** approver rejects a pending_approval document
- **THEN** the system SHALL transition status to rejected

#### Scenario: Resubmission transitions to pending_approval
- **WHEN** author resubmits a rejected document
- **THEN** the system SHALL transition status to pending_approval

### Requirement: Approval records are immutable
The system SHALL create a new approval record for each approval action without modifying existing records.

#### Scenario: Approval creates record
- **WHEN** approver approves or rejects a document
- **THEN** the system SHALL create a new approval_records entry

#### Scenario: Rejection includes reason
- **WHEN** approver rejects a document with a reason
- **THEN** the system SHALL store the reason in the approval record

#### Scenario: Multiple approval records preserved
- **WHEN** document is approved, rejected, and resubmitted
- **THEN** the system SHALL preserve all approval records in history

### Requirement: Document visibility by status
The system SHALL enforce visibility rules based on document status and user role.

#### Scenario: Author sees own pending documents
- **WHEN** author views their documents
- **THEN** the system SHALL show their documents regardless of status

#### Scenario: Project admin sees project pending documents
- **WHEN** project admin views project documents in a managed project
- **THEN** the system SHALL show all documents including pending_approval

#### Scenario: Member cannot see others' pending documents
- **WHEN** member views project documents
- **THEN** the system SHALL hide pending_approval documents from other users

#### Scenario: Approved documents visible to all members
- **WHEN** member views project documents
- **THEN** the system SHALL show all approved documents

#### Scenario: Rejected documents hidden from members
- **WHEN** member views project documents
- **THEN** the system SHALL NOT show rejected documents from other users

### Requirement: Author can modify pending documents
The system SHALL allow authors to modify their pending_approval or rejected documents.

#### Scenario: Author modifies pending document
- **WHEN** author updates a pending_approval document
- **THEN** the system SHALL allow the modification

#### Scenario: Author resubmits rejected document
- **WHEN** author modifies and resubmits a rejected document
- **THEN** the system SHALL create new approval record and set status to pending_approval

### Requirement: Project admin approval authority
The system SHALL allow project admin members to approve documents in their own projects only.

#### Scenario: Project admin approves own project document
- **WHEN** project admin approves a document in their managed project
- **THEN** the system SHALL transition document to approved status

#### Scenario: Project admin cannot approve other project document
- **WHEN** project admin attempts to approve a document in another project
- **THEN** the system SHALL reject the request

### Requirement: Super admin approval authority
The system SHALL allow super_admin and root_super_admin to approve any document.

#### Scenario: Super admin approves any document
- **WHEN** super_admin approves a document in any project
- **THEN** the system SHALL transition document to approved status

### Requirement: Approval includes file replacement
The system SHALL replace the current file when author uploads new version during approval.

#### Scenario: New file uploaded during pending state
- **WHEN** author uploads a new file for a pending_approval document
- **THEN** the system SHALL replace the old file

#### Scenario: New file uploaded during rejected state
- **WHEN** author uploads a new file for a rejected document and resubmits
- **THEN** the system SHALL replace the old file upon approval

### Requirement: Approval workflow tracks timestamps
The system SHALL record timestamps for each approval action.

#### Scenario: Approval record includes timestamp
- **WHEN** approval record is created
- **THEN** the system SHALL record created_at timestamp

#### Scenario: Document tracks approval date
- **WHEN** document is approved
- **THEN** the system SHALL update approved_at timestamp on the document

### Requirement: Notification on approval action
The system SHALL notify authors when their documents are approved or rejected.

#### Scenario: Author notified on approval
- **WHEN** document is approved
- **THEN** the system SHALL send notification to the author

#### Scenario: Author notified on rejection
- **WHEN** document is rejected
- **THEN** the system SHALL send notification to the author with reason
