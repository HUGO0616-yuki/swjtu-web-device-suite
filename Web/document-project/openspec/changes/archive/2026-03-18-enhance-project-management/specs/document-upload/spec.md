# Document Upload Specification

## MODIFIED Requirements

### Requirement: Upload with project and template

Document upload SHALL require project selection and template selection.

#### Scenario: Upload with complete form

- **WHEN** user uploads document with project, template, and all required fields
- **THEN** system saves document with project association
- **AND** system saves template field values
- **AND** system stores file on project's assigned disk

#### Scenario: Upload without project selection

- **WHEN** user attempts upload without selecting project
- **THEN** system rejects with validation error
- **AND** system prompts project selection

### Requirement: Template field validation

All required template fields SHALL be validated during upload.

#### Scenario: Missing required field

- **WHEN** user submits upload without filling required field
- **THEN** system rejects with validation error
- **AND** system highlights missing fields

## ADDED Requirements

### Requirement: Project selection in upload

Users SHALL select which project to upload document to.

#### Scenario: Show available projects

- **WHEN** user opens upload page
- **THEN** system shows dropdown of projects user is member of

#### Scenario: User with no projects

- **WHEN** user with no project membership opens upload page
- **THEN** system shows message directing to join a project first
- **AND** upload form is disabled

### Requirement: Template selection in upload

After selecting project, users SHALL select document template.

#### Scenario: Show project templates

- **WHEN** user selects project
- **THEN** system shows templates defined for that project
- **AND** required templates are marked with indicator

### Requirement: Dynamic form generation

Upload form SHALL be dynamically generated based on selected template.

#### Scenario: Load template fields

- **WHEN** user selects template
- **THEN** system loads and displays all template fields
- **AND** field types match template definition
- **AND** required fields are marked

### Requirement: Field value storage

Template field values SHALL be stored with document metadata.

#### Scenario: Save field values

- **WHEN** document upload completes
- **THEN** system saves field values in document metadata
- **AND** field values can be searched and displayed

### Requirement: File storage on project disk

Uploaded files SHALL be stored on the project's assigned disk.

#### Scenario: Store file on correct disk

- **WHEN** upload completes
- **THEN** file is stored at {disk_path}/projects/{project_id}/{date}/{filename}
- **AND** file path is recorded in database

### Requirement: Upload progress indication

Upload process SHALL show progress to user.

#### Scenario: Show upload progress

- **WHEN** file is being uploaded
- **THEN** system shows progress bar
- **AND** system shows percentage complete

### Requirement: Duplicate file handling

System SHALL handle duplicate filenames appropriately.

#### Scenario: Same filename upload

- **WHEN** user uploads file with same name as existing file
- **THEN** system appends timestamp to filename
- **AND** original file is not overwritten
