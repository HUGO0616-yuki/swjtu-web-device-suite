# Statistics Dashboard Specification

## ADDED Requirements

### Requirement: Statistics dashboard access restriction
The system SHALL restrict statistics dashboard access to super_admin and root_super_admin roles only.

#### Scenario: Super admin can access statistics
- **WHEN** super_admin navigates to statistics dashboard
- **THEN** the system SHALL grant access

#### Scenario: Project admin cannot access statistics
- **WHEN** project admin attempts to access statistics dashboard
- **THEN** the system SHALL deny access

### Requirement: Global progress display
The system SHALL display overall system progress as a percentage.

#### Scenario: Global progress calculated
- **WHEN** admin views statistics dashboard
- **THEN** the system SHALL display: (total approved files / total target count) percentage

#### Scenario: Global progress breakdown
- **WHEN** admin views global progress
- **THEN** the system SHALL show numerator and denominator values

### Requirement: Project-level progress display
The system SHALL display progress for each individual project.

#### Scenario: Project progress list
- **WHEN** admin views statistics dashboard
- **THEN** the system SHALL list all projects with their individual progress

#### Scenario: Project progress calculation
- **WHEN** project progress is displayed
- **THEN** the system SHALL calculate as: (project approved files / project target count) percentage

#### Scenario: Projects sorted by progress
- **WHEN** project list is displayed
- **THEN** the system SHALL allow sorting by progress percentage

### Requirement: Folder-level progress display
The system SHALL display hierarchical folder progress within each project.

#### Scenario: Folder tree with progress
- **WHEN** admin expands a project
- **THEN** the system SHALL show folder tree with progress for each folder

#### Scenario: Folder progress calculation
- **WHEN** folder progress is displayed
- **THEN** the system SHALL calculate as: (folder approved files / folder target count) percentage

#### Scenario: Nested folder support
- **WHEN** folder has subfolders
- **THEN** the system SHALL display subfolder progress indented under parent

### Requirement: Capacity utilization display
The system SHALL display folder capacity usage alongside progress.

#### Scenario: Capacity percentage shown
- **WHEN** folder statistics are displayed
- **THEN** the system SHALL show: (current file count / cap_count) percentage

#### Scenario: Capacity warning indicator
- **WHEN** folder capacity exceeds 80%
- **THEN** the system SHALL display warning indicator

#### Scenario: Capacity critical indicator
- **WHEN** folder capacity exceeds 95%
- **THEN** the system SHALL display critical indicator

### Requirement: Pending approval count display
The system SHALL display count of documents pending approval.

#### Scenario: Global pending count
- **WHEN** admin views statistics dashboard
- **THEN** the system SHALL display total pending approval documents

#### Scenario: Project pending count
- **WHEN** admin views project details
- **THEN** the system SHALL display pending approval count for that project

#### Scenario: Folder pending count
- **WHEN** admin views folder details
- **THEN** the system SHALL display pending approval count for that folder

### Requirement: Rejected document count display
The system SHALL display count of rejected documents.

#### Scenario: Global rejected count
- **WHEN** admin views statistics dashboard
- **THEN** the system SHALL display total rejected documents

#### Scenario: Project rejected count
- **WHEN** admin views project details
- **THEN** the system SHALL display rejected count for that project

### Requirement: Backed up document count display
The system SHALL display count of documents that have been backed up.

#### Scenario: Global backup count
- **WHEN** admin views statistics dashboard
- **THEN** the system SHALL display total backed up documents

#### Scenario: Backup percentage
- **WHEN** backup statistics are displayed
- **THEN** the system SHALL show: (backed up / total approved) percentage

### Requirement: Visual progress representation
The system SHALL display progress using visual elements.

#### Scenario: Progress bar display
- **WHEN** progress is shown
- **THEN** the system SHALL display a progress bar with percentage

#### Scenario: Color coding by progress level
- **WHEN** progress bar is displayed
- **THEN** the system SHALL use green for >=80%, yellow for 50-79%, red for <50%

### Requirement: Statistics data refresh
The system SHALL provide real-time or near-real-time statistics.

#### Scenario: Statistics auto-refresh
- **WHEN** admin views dashboard
- **THEN** the system SHALL refresh statistics at configurable interval

#### Scenario: Manual refresh option
- **WHEN** admin clicks refresh button
- **THEN** the system SHALL immediately recalculate and display updated statistics

### Requirement: Statistics export
The system SHALL allow exporting statistics data.

#### Scenario: Export to CSV
- **WHEN** admin clicks export button
- **THEN** the system SHALL generate CSV file with statistics data

#### Scenario: Export includes all levels
- **WHEN** export is generated
- **THEN** the file SHALL include global, project, and folder level statistics

### Requirement: Date range filtering
The system SHALL allow filtering statistics by date range.

#### Scenario: Filter by upload date
- **WHEN** admin selects date range
- **THEN** the system SHALL show statistics for documents uploaded in that range

#### Scenario: Filter by approval date
- **WHEN** admin selects date range
- **THEN** the system SHALL show statistics for documents approved in that range
