# Project Management Module Specification

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Requested project admin position: `requested_role = project_admin`

## ADDED Requirements

### Requirement: Project management module visibility
The system SHALL show the project management module only to users with project admin permissions, `super_admin`, or `root_super_admin`.

#### Scenario: Project admin sees management module
- **WHEN** a user manages at least one project
- **THEN** the system SHALL display the project management menu item

#### Scenario: Member does not see management module
- **WHEN** member logs into the system
- **THEN** the system SHALL NOT display the project management menu item

#### Scenario: Super admin sees management module
- **WHEN** super_admin logs into the system
- **THEN** the system SHALL display the project management menu item

### Requirement: Project document management tab
The system SHALL provide a project document management interface within the project management module.

#### Scenario: Project admin views project documents
- **WHEN** project admin opens project document management
- **THEN** the system SHALL display all documents in their managed projects with status

#### Scenario: Project admin filters pending documents
- **WHEN** project admin filters documents by pending_approval status
- **THEN** the system SHALL show only documents awaiting approval

#### Scenario: Super admin views all project documents
- **WHEN** super_admin opens project document management
- **THEN** the system SHALL display all documents across all projects

### Requirement: Folder management tab
The system SHALL provide a folder management interface for creating and maintaining project folder structures.

#### Scenario: Project admin creates folder
- **WHEN** project admin creates a new folder in their project
- **THEN** the system SHALL create the folder with specified name, parent, and quotas

#### Scenario: Project admin modifies folder quotas
- **WHEN** project admin updates target_count or cap_count for a folder
- **THEN** the system SHALL update the folder if cap_count >= current file count

#### Scenario: Project admin cannot modify other project folders
- **WHEN** project admin attempts to modify a folder in another project
- **THEN** the system SHALL reject the request

#### Scenario: Super admin can modify any project folder
- **WHEN** super_admin modifies a folder in any project
- **THEN** the system SHALL accept the modification

### Requirement: Team management tab
The system SHALL provide a team management interface for managing project members.

#### Scenario: Project admin views team members
- **WHEN** project admin opens team management
- **THEN** the system SHALL display all members of their managed projects

#### Scenario: Project admin approves member request
- **WHEN** project admin approves a team member application for their project
- **THEN** the system SHALL add the user as a member to the project

#### Scenario: Project admin removes team member
- **WHEN** project admin removes a regular member from their project
- **THEN** the system SHALL revoke the member's project access

#### Scenario: Project admin cannot remove other project admins
- **WHEN** project admin attempts to remove another project admin
- **THEN** the system SHALL reject the request

### Requirement: Project scope restriction
The system SHALL restrict project admin views to only their managed projects.

#### Scenario: Project admin sees only assigned projects
- **WHEN** project admin views project management module
- **THEN** the system SHALL show only projects where they have project admin membership

#### Scenario: Super admin sees all projects
- **WHEN** super_admin views project management module
- **THEN** the system SHALL show all projects in the system

### Requirement: Project progress display
The system SHALL display project progress based on folder document counts.

#### Scenario: Project progress calculated from folders
- **WHEN** user views project in management module
- **THEN** the system SHALL display progress as (total approved / total target) percentage

#### Scenario: Folder list shows individual progress
- **WHEN** user views folder list in project
- **THEN** the system SHALL display each folder's progress and capacity usage
