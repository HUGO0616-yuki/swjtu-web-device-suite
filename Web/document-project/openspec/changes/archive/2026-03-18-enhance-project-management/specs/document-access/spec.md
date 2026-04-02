# Document Access Specification

## MODIFIED Requirements

### Requirement: Document list by project

Document list SHALL be filtered by user's project membership.

#### Scenario: Member views document list

- **WHEN** project member requests document list
- **THEN** system returns only documents from their projects
- **AND** documents from other projects are not visible

#### Scenario: Super admin views document list

- **WHEN** super admin requests document list
- **THEN** system returns all documents
- **AND** system can filter by project

### Requirement: Document detail access

Document detail page SHALL be accessible only to project members.

#### Scenario: Member views document detail

- **WHEN** project member opens document detail
- **THEN** system shows all document information
- **AND** system shows template field values

#### Scenario: Non-member blocked from detail

- **WHEN** non-member attempts to access document detail
- **THEN** system returns 403 error
- **AND** system does not reveal document existence

## ADDED Requirements

### Requirement: Project filter in document list

Users SHALL be able to filter documents by project.

#### Scenario: Filter by single project

- **WHEN** user selects project filter
- **THEN** document list shows only documents from selected project

### Requirement: Document search within project

Search SHALL be scoped to user's accessible projects.

#### Scenario: Search within projects

- **WHEN** user searches for documents
- **THEN** search results include only documents from their projects
- **AND** search covers document title, description, and field values

### Requirement: Document download tracking

System SHALL track download count per document.

#### Scenario: Download increments counter

- **WHEN** user downloads document
- **THEN** system increments download_count
- **AND** system logs download action with user and timestamp

### Requirement: Document view tracking

System SHALL track view count per document.

#### Scenario: View increments counter

- **WHEN** user views document detail
- **THEN** system increments view_count
- **AND** system logs view action

### Requirement: Favorites scoped to user

Favorites SHALL be private to each user.

#### Scenario: User favorites document

- **WHEN** user adds document to favorites
- **THEN** document appears in user's favorite list
- **AND** other users cannot see this favorite

### Requirement: Document versioning within project

Document versions SHALL be maintained within the same project.

#### Scenario: Upload new version

- **WHEN** user uploads new version of existing document
- **THEN** new version is stored in same project
- **AND** version history is accessible

### Requirement: Access log visibility

Users SHALL be able to view access logs for documents they can access.

#### Scenario: View document access log

- **WHEN** user views document detail
- **THEN** system shows access log (views, downloads) for that document
- **AND** log entries show timestamp and user (for super admin) or just count (for regular users)
