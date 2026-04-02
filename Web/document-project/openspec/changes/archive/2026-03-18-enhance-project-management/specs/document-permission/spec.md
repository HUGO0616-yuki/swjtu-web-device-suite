# Document Permission Specification

## MODIFIED Requirements

### Requirement: Project-based document access control

Document access SHALL be controlled based on project membership instead of category permissions.

#### Scenario: Member accesses project document

- **WHEN** project member requests to view document in their project
- **THEN** system allows access
- **AND** system logs view action

#### Scenario: Non-member cannot access document

- **WHEN** non-member attempts to access document from project they don't belong to
- **THEN** system returns 403 Forbidden error

### Requirement: Super admin full access

Super administrators SHALL have access to all documents across all projects.

#### Scenario: Super admin accesses any document

- **WHEN** super admin requests document from any project
- **THEN** system allows access regardless of project membership

## ADDED Requirements

### Requirement: Project isolation

Documents from different projects SHALL be completely isolated from each other.

#### Scenario: User cannot search across projects

- **WHEN** project member searches for documents
- **THEN** search results only include documents from their projects

#### Scenario: API enforces project isolation

- **WHEN** API request attempts to access document from unauthorized project
- **THEN** system returns 403 error without revealing document existence

### Requirement: Document upload permission

Only project members can upload documents to their project.

#### Scenario: Member uploads to own project

- **WHEN** project member uploads document to their project
- **THEN** system accepts upload
- **AND** document is associated with project

#### Scenario: Non-member cannot upload

- **WHEN** non-member attempts to upload to project
- **THEN** system returns 403 Forbidden error

### Requirement: Document download permission

Project members can download documents from their projects.

#### Scenario: Member downloads project document

- **WHEN** project member downloads document from their project
- **THEN** system returns file
- **AND** system increments download count

### Requirement: Document delete permission

Document deletion SHALL be restricted to:
- Super administrators (any document)
- Project admins (documents in their project)
- Document uploader (their own documents)

#### Scenario: Uploader deletes own document

- **WHEN** document uploader deletes their own document
- **THEN** system removes document
- **AND** system logs deletion

#### Scenario: Member cannot delete others' documents

- **WHEN** regular member attempts to delete document uploaded by another member
- **THEN** system returns 403 Forbidden error

### Requirement: Document visibility within project

All project members SHALL be able to see all documents within their project.

#### Scenario: List all project documents

- **WHEN** project member requests document list
- **THEN** system returns all documents in project
- **AND** documents are not filtered by uploader

## REMOVED Requirements

### Requirement: Category-based permissions

**Reason**: Replaced by project-based permission system for better team isolation

**Migration**: Existing category permissions will be migrated to project-level permissions. Documents will inherit permissions from their assigned project instead of category.
