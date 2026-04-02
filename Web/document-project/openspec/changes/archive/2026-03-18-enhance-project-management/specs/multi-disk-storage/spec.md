# Multi-Disk Storage Specification

## ADDED Requirements

### Requirement: Disk configuration management

Super administrators SHALL be able to configure storage disks in the system.

#### Scenario: Add new disk

- **WHEN** super admin adds disk with name and mount path
- **THEN** system creates disk configuration record
- **AND** system verifies mount path is accessible
- **AND** system records total available space

#### Scenario: Deactivate disk

- **WHEN** super admin deactivates a disk
- **THEN** disk cannot be assigned to new projects
- **AND** existing projects on disk continue to function

### Requirement: Project-disk binding

Each project SHALL be assigned to exactly one disk at creation time.

#### Scenario: Assign disk during project creation

- **WHEN** super admin creates project with disk assignment
- **THEN** system validates disk is active and has space
- **AND** system records disk assignment

#### Scenario: View available disks for assignment

- **WHEN** super admin creates new project
- **THEN** system shows list of active disks with available space
- **AND** system recommends disk with most free space

### Requirement: Document storage path

All documents of a project SHALL be stored under the assigned disk's mount path.

#### Scenario: Upload document to project

- **WHEN** user uploads document to project
- **THEN** system stores file at: {disk_mount}/projects/{project_id}/{year}/{month}/{day}/{filename}
- **AND** system records file path in database

#### Scenario: Same-project documents on same disk

- **WHEN** multiple documents uploaded to same project
- **THEN** all documents stored on project's assigned disk
- **AND** no cross-disk storage occurs

### Requirement: Storage space tracking

The system SHALL track used space per disk.

#### Scenario: Update disk usage after upload

- **WHEN** document is uploaded successfully
- **THEN** system increments disk's used_space by file size

#### Scenario: Update disk usage after delete

- **WHEN** document is deleted
- **THEN** system decrements disk's used_space by file size
- **AND** system removes physical file

### Requirement: Disk capacity warnings

The system SHALL provide warnings when disk space is low.

#### Scenario: Warning at 80% usage

- **WHEN** disk usage reaches 80%
- **THEN** system shows warning in dashboard
- **AND** system highlights disk in yellow

#### Scenario: Critical at 95% usage

- **WHEN** disk usage reaches 95%
- **THEN** system shows critical warning
- **AND** system highlights disk in red
- **AND** system sends notification to super admins

### Requirement: Project migration between disks

Super administrators SHALL be able to migrate projects to different disks.

#### Scenario: Migrate project to new disk

- **WHEN** super admin initiates project migration
- **THEN** system copies all documents to new disk
- **AND** system verifies all files copied successfully
- **AND** system updates disk usage for both disks
- **AND** system deletes files from old disk

#### Scenario: Migration rollback on failure

- **WHEN** migration fails midway
- **THEN** system rolls back to original state
- **AND** system logs error details

### Requirement: Disk health monitoring

The system SHALL monitor disk health and availability.

#### Scenario: Disk becomes unavailable

- **WHEN** system cannot access disk mount path
- **THEN** system marks disk as offline
- **AND** system sends alert to super admins
- **AND** system prevents uploads to affected projects

### Requirement: Default disk selection

The system SHALL have a default disk for initial configuration.

#### Scenario: System initialization

- **WHEN** system is first deployed
- **THEN** system has no disks configured
- **AND** super admin must configure at least one disk before creating projects
