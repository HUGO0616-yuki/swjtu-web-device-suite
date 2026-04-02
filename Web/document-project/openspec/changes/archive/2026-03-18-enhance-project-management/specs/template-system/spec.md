# Template System Specification

## ADDED Requirements

### Requirement: Create document template

Super administrators SHALL be able to create document templates (document types) for projects.

#### Scenario: Super admin creates template

- **WHEN** super admin creates a new document template with name and description
- **THEN** system creates template record associated with the project
- **AND** template is marked as optional or required

### Requirement: Define template fields

Super administrators SHALL be able to define custom fields for each document template.

#### Scenario: Add text field to template

- **WHEN** super admin adds a text field named "摘要" to template
- **THEN** system creates field record with field_type="text"
- **AND** field can be marked as required or optional

#### Scenario: Add multiple field types

- **WHEN** super admin adds fields of different types (text, number, date, select)
- **THEN** system stores field with appropriate type
- **AND** select fields include options array

### Requirement: Field types support

The template system SHALL support the following field types:
- text: Single line text input
- textarea: Multi-line text input
- number: Numeric input
- date: Date picker
- select: Dropdown selection with predefined options

#### Scenario: Create select field with options

- **WHEN** super admin creates select field with options ["选项1", "选项2", "选项3"]
- **THEN** system stores field with type "select" and options array

### Requirement: Field ordering

Template fields SHALL have a defined display order.

#### Scenario: Reorder template fields

- **WHEN** super admin changes field order
- **THEN** system updates sort_order for affected fields
- **AND** fields display in new order on upload form

### Requirement: Template requirements tracking

The system SHALL track which required templates have documents uploaded.

#### Scenario: Check template completion

- **WHEN** viewing project statistics
- **THEN** system shows which required templates have documents
- **AND** system shows completion percentage

### Requirement: Apply template on document upload

When uploading documents to a project, users SHALL fill in fields defined by the selected template.

#### Scenario: Upload with template

- **WHEN** user uploads document and selects a template
- **THEN** system presents form with all template fields
- **AND** required fields must be filled before submission

#### Scenario: Submit without required field

- **WHEN** user submits upload form without filling required field
- **THEN** system rejects submission with validation error
- **AND** system highlights missing required fields

### Requirement: Update template

Super administrators SHALL be able to modify existing templates.

#### Scenario: Add field to existing template

- **WHEN** super admin adds new field to template
- **THEN** new field appears on subsequent uploads
- **AND** existing documents retain their original field values

### Requirement: Delete template

Super administrators SHALL be able to delete templates that have no associated documents.

#### Scenario: Delete unused template

- **WHEN** super admin deletes template with no documents
- **THEN** system removes template and all its fields

#### Scenario: Cannot delete template with documents

- **WHEN** super admin attempts to delete template with existing documents
- **THEN** system rejects deletion with error
- **AND** system shows document count using template

### Requirement: Template inheritance across projects

Super administrators SHALL be able to copy templates between projects.

#### Scenario: Copy template to another project

- **WHEN** super admin copies template from project A to project B
- **THEN** system creates duplicate template in project B
- **AND** all fields are copied with same structure
