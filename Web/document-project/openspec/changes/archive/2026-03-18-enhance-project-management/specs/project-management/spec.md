# Project Management Specification

## ADDED Requirements

### Requirement: Create project with disk allocation

Super administrators SHALL be able to create new projects with name, description, and assigned storage disk.

#### Scenario: Super admin creates project successfully

- **WHEN** super admin submits project creation form with valid data
- **THEN** system creates new project record with assigned disk
- **AND** system returns project ID and confirmation

#### Scenario: Non-admin cannot create project

- **WHEN** non-super-admin user attempts to create project
- **THEN** system returns 403 Forbidden error

### Requirement: Project must have assigned storage disk

Every project SHALL be assigned to exactly one storage disk at creation time.

#### Scenario: Project created without disk assignment

- **WHEN** super admin attempts to create project without selecting disk
- **THEN** system rejects creation with validation error

### Requirement: List all projects

Super administrators SHALL be able to view all projects with their status and disk assignment.

#### Scenario: Super admin views project list

- **WHEN** super admin requests project list
- **THEN** system returns all projects with pagination
- **AND** each project shows name, disk, member count, document count

### Requirement: Update project information

Super administrators SHALL be able to update project name, description, and status.

#### Scenario: Super admin updates project name

- **WHEN** super admin submits updated project name
- **THEN** system updates project record
- **AND** system logs the change

### Requirement: Delete project with confirmation

Super administrators SHALL be able to delete projects only after explicit confirmation.

#### Scenario: Super admin deletes empty project

- **WHEN** super admin confirms project deletion
- **AND** project has no documents
- **THEN** system deletes project and all associated data
- **AND** system returns success confirmation

#### Scenario: Cannot delete project with documents

- **WHEN** super admin attempts to delete project with existing documents
- **THEN** system rejects deletion with error message
- **AND** system shows document count in project

### Requirement: Project status management

Projects SHALL have status of active, archived, or suspended.

#### Scenario: Archive project

- **WHEN** super admin archives a project
- **THEN** project status changes to archived
- **AND** members can no longer upload documents
- **AND** members can still view and download existing documents

### Requirement: View project details

Users SHALL be able to view project details including members, templates, and statistics.

#### Scenario: View project detail as member

- **WHEN** project member views project detail
- **THEN** system shows project info, templates, and member list
- **AND** system does not show disk assignment info

#### Scenario: View project detail as super admin

- **WHEN** super admin views project detail
- **THEN** system shows all project info including disk and storage usage
