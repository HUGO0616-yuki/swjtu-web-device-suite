# Backup Center Specification

## ADDED Requirements

### Requirement: Backup center access restriction
The system SHALL restrict backup center access to super_admin and root_super_admin roles only.

#### Scenario: Super admin can access backup center
- **WHEN** super_admin navigates to backup center
- **THEN** the system SHALL grant access

#### Scenario: Project admin cannot access backup center
- **WHEN** project admin attempts to access backup center
- **THEN** the system SHALL deny access

#### Scenario: Member cannot access backup center
- **WHEN** member attempts to access backup center
- **THEN** the system SHALL deny access

### Requirement: Default backup disk configuration
The system SHALL allow root_super_admin to configure a global default backup disk.

#### Scenario: Default backup disk set
- **WHEN** root_super_admin configures default backup disk
- **THEN** the system SHALL save the disk and directory path

#### Scenario: Default backup disk displayed
- **WHEN** admin views backup settings
- **THEN** the system SHALL show current default backup disk

### Requirement: Automatic backup on upload
The system SHALL automatically backup files when backup option is selected during upload.

#### Scenario: Backup created on upload
- **WHEN** user uploads with backup option enabled
- **THEN** the system SHALL copy file to default backup disk

#### Scenario: Backup uses default disk
- **WHEN** backup is triggered during upload
- **THEN** the system SHALL use the globally configured default backup disk

#### Scenario: Backup directory structured by project
- **WHEN** backup is created
- **THEN** the system SHALL organize backup by project and folder structure

### Requirement: Manual backup for any file
The system SHALL allow super_admin and root_super_admin to manually backup any approved file.

#### Scenario: Manual backup initiated
- **WHEN** admin selects a document and clicks backup
- **THEN** the system SHALL copy the file to backup disk

#### Scenario: Manual backup shows status
- **WHEN** manual backup is in progress
- **THEN** the system SHALL display backup status

#### Scenario: Backup overwrites existing backup
- **WHEN** file has existing backup and admin triggers new backup
- **THEN** the system SHALL overwrite the previous backup

### Requirement: Backup status tracking
The system SHALL track backup status for each document.

#### Scenario: Backup status displayed
- **WHEN** admin views document list
- **THEN** the system SHALL indicate whether each document is backed up

#### Scenario: Backup timestamp recorded
- **WHEN** backup completes
- **THEN** the system SHALL record backup timestamp

### Requirement: Backup center displays statistics
The system SHALL display backup statistics in the backup center.

#### Scenario: Total backup count shown
- **WHEN** admin views backup center
- **THEN** the system SHALL display total number of backed up documents

#### Scenario: Backup disk usage shown
- **WHEN** admin views backup center
- **THEN** the system SHALL display disk usage for backup disks

#### Scenario: Unbacked documents listed
- **WHEN** admin views backup center
- **THEN** the system SHALL provide list of documents not yet backed up

### Requirement: Backup preserves file integrity
The system SHALL verify file integrity after backup.

#### Scenario: Backup verification
- **WHEN** backup completes
- **THEN** the system SHALL verify file size and checksum match original

#### Scenario: Backup failure notification
- **WHEN** backup verification fails
- **THEN** the system SHALL log error and notify admin

### Requirement: Backup disk management
The system SHALL allow root_super_admin to manage backup disk configurations.

#### Scenario: Add backup disk
- **WHEN** root_super_admin adds a new backup disk
- **THEN** the system SHALL register the disk for backup operations

#### Scenario: Remove backup disk
- **WHEN** root_super_admin removes a backup disk
- **THEN** the system SHALL prevent new backups to that disk while preserving existing data

#### Scenario: Set disk as default
- **WHEN** root_super_admin sets a disk as default
- **THEN** the system SHALL use that disk for automatic backups

### Requirement: Backup history
The system SHALL maintain backup history for audit purposes.

#### Scenario: Backup log created
- **WHEN** backup is performed
- **THEN** the system SHALL create log entry with timestamp, user, and file info

#### Scenario: Backup history viewable
- **WHEN** admin views backup history
- **THEN** the system SHALL display list of past backup operations
