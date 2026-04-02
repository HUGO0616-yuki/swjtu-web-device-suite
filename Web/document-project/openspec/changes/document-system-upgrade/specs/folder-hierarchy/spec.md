# Folder Hierarchy Specification

## ADDED Requirements

### Requirement: Folders belong to projects
The system SHALL associate each folder with exactly one project.

#### Scenario: Folder created in project
- **WHEN** authorized user creates a folder
- **THEN** the system SHALL associate the folder with the specified project_id

#### Scenario: Folder inherits project access
- **WHEN** user accesses a folder
- **THEN** the system SHALL check project membership for authorization

### Requirement: Folders support hierarchical structure
The system SHALL allow folders to have parent folders, forming a tree structure within each project.

#### Scenario: Root folder has no parent
- **WHEN** user creates a folder without specifying parent
- **THEN** the system SHALL create a root-level folder (parent_id = NULL)

#### Scenario: Subfolder references parent
- **WHEN** user creates a folder with a parent folder
- **THEN** the system SHALL set parent_id to reference the parent folder

#### Scenario: Circular reference prevention
- **WHEN** user attempts to set a folder's parent to itself or its descendant
- **THEN** the system SHALL reject the request

### Requirement: Folder names are unique per parent
The system SHALL enforce unique folder names within the same parent folder.

#### Scenario: Duplicate name rejected
- **WHEN** user creates a folder with same name as sibling folder
- **THEN** the system SHALL reject the request with a validation error

#### Scenario: Same name allowed in different parents
- **WHEN** user creates folders with same name under different parent folders
- **THEN** the system SHALL allow both folders

### Requirement: Folders have target and capacity quotas
The system SHALL track target_count and cap_count for each folder.

#### Scenario: Target count defaults to zero
- **WHEN** folder is created without target_count
- **THEN** the system SHALL set target_count to 0

#### Scenario: Capacity must exceed target
- **WHEN** user creates or updates folder
- **THEN** the system SHALL require cap_count > target_count

#### Scenario: Capacity reduction blocked if files exist
- **WHEN** user reduces cap_count below current file count
- **THEN** the system SHALL reject the update

### Requirement: Folder tracks document counts
The system SHALL maintain current_total_count and current_approved_count for each folder.

#### Scenario: Counts updated on document creation
- **WHEN** document is uploaded to a folder
- **THEN** the system SHALL increment current_total_count

#### Scenario: Counts updated on approval
- **WHEN** document is approved
- **THEN** the system SHALL increment current_approved_count

#### Scenario: Counts updated on rejection
- **WHEN** document is rejected and removed
- **THEN** the system SHALL decrement current_total_count

### Requirement: Folder prevents upload when at capacity
The system SHALL reject uploads to folders that have reached cap_count.

#### Scenario: Upload blocked at capacity
- **WHEN** user uploads to folder where current_total_count >= cap_count
- **THEN** the system SHALL reject the upload with capacity error

#### Scenario: Upload allowed below capacity
- **WHEN** user uploads to folder where current_total_count < cap_count
- **THEN** the system SHALL accept the upload

### Requirement: Folder path is auto-generated
The system SHALL generate path_key for physical storage without user input.

#### Scenario: Path key generated on creation
- **WHEN** folder is created
- **THEN** the system SHALL generate path_key from folder name and hierarchy

#### Scenario: Path includes parent path
- **WHEN** subfolder is created
- **THEN** path_key SHALL include parent's path_key prefix

### Requirement: Folder deletion restricted
The system SHALL allow folder deletion only by root_super_admin.

#### Scenario: Root admin can delete folder
- **WHEN** root_super_admin deletes a folder
- **THEN** the system SHALL delete the folder and all subfolders

#### Scenario: Other roles cannot delete folder
- **WHEN** any user other than root_super_admin attempts to delete a folder
- **THEN** the system SHALL reject the request

#### Scenario: Non-empty folder deletion warning
- **WHEN** root_super_admin deletes a folder containing documents
- **THEN** the system SHALL require confirmation or reject with warning

### Requirement: Folder sort order
The system SHALL support custom sort order for folders.

#### Scenario: Folders displayed in sort order
- **WHEN** user views folder list
- **THEN** the system SHALL display folders ordered by sort_order field

#### Scenario: Default sort order
- **WHEN** folder is created without sort_order
- **THEN** the system SHALL set sort_order to 0

### Requirement: Folder status management
The system SHALL support folder status (active/archived).

#### Scenario: Active folders are accessible
- **WHEN** user accesses an active folder
- **THEN** the system SHALL allow normal operations

#### Scenario: Archived folders are read-only
- **WHEN** user attempts to upload to an archived folder
- **THEN** the system SHALL reject the upload

#### Scenario: Archived folders visible to admins
- **WHEN** admin views folder list
- **THEN** the system SHALL include archived folders with status indicator
