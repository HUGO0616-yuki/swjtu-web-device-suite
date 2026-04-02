# Join Project Flow Specification

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Requested project admin position: `requested_role = project_admin`

## ADDED Requirements

### Requirement: Join project menu placement
The system SHALL place the "Join Project" menu as the first item in the navigation.

#### Scenario: Join project visible to all users
- **WHEN** any logged-in user views the navigation
- **THEN** the system SHALL display "Join Project" as the first menu item

### Requirement: First-time user guidance
The system SHALL display guidance to first-time users about joining a project.

#### Scenario: New user sees guidance prompt
- **WHEN** user without any project membership logs in for the first time
- **THEN** the system SHALL display a prompt to join a project

#### Scenario: Guidance message content
- **WHEN** first-time user sees the guidance
- **THEN** the system SHALL show: "初次用户请进入加入项目板块，选择自己的所属团队，静候管理员审批"

### Requirement: Application includes position selection
The system SHALL require applicants to select a position when applying to join a project.

#### Scenario: Position options available
- **WHEN** user applies to join a project
- **THEN** the system SHALL provide options: "项目管理员（负责人）" and "团队成员"

#### Scenario: Position required for submission
- **WHEN** user submits application without selecting position
- **THEN** the system SHALL reject the submission with validation error

### Requirement: Project admin application routing
The system SHALL route project admin applications to super_admin for approval.

#### Scenario: Project admin application visible to super admin
- **WHEN** user applies for project_admin position
- **THEN** the system SHALL make application visible to super_admin and root_super_admin only

#### Scenario: Project admin cannot approve project admin applications
- **WHEN** project admin views applications
- **THEN** the system SHALL NOT show project_admin applications

#### Scenario: Super admin approves project admin application
- **WHEN** super_admin approves a project_admin application
- **THEN** the system SHALL grant the user project admin membership for that project

### Requirement: Team member application routing
The system SHALL allow project admin members to approve team member applications for their projects.

#### Scenario: Team member application visible to project admin
- **WHEN** user applies for team member position in a project
- **THEN** the system SHALL make application visible to that project's project admin members

#### Scenario: Project admin approves team member application
- **WHEN** project admin approves a team member application
- **THEN** the system SHALL add the user as member to the project

#### Scenario: Super admin can also approve team member applications
- **WHEN** super_admin views team member applications
- **THEN** the system SHALL allow super_admin to approve or reject

### Requirement: Application status tracking
The system SHALL track application status through the approval process.

#### Scenario: Initial status is pending
- **WHEN** user submits application
- **THEN** the system SHALL set status to pending

#### Scenario: Status updates on approval
- **WHEN** application is approved
- **THEN** the system SHALL set status to approved and grant access

#### Scenario: Status updates on rejection
- **WHEN** application is rejected
- **THEN** the system SHALL set status to rejected with reason

### Requirement: Duplicate application prevention
The system SHALL prevent users from applying to the same project multiple times with pending applications.

#### Scenario: Duplicate application rejected
- **WHEN** user with pending application to project submits another application
- **THEN** the system SHALL reject with message about existing application

#### Scenario: Re-application allowed after rejection
- **WHEN** user with rejected application to project submits new application
- **THEN** the system SHALL accept the new application

### Requirement: Application lists project details
The system SHALL display project information with the application form.

#### Scenario: Project list shown for selection
- **WHEN** user opens join project page
- **THEN** the system SHALL display list of available projects with basic info

#### Scenario: Project details available
- **WHEN** user selects a project to apply
- **THEN** the system SHALL show project name, description, and current member count

### Requirement: Application notification
The system SHALL notify relevant approvers when new applications are submitted.

#### Scenario: Project admin notified of member application
- **WHEN** user applies for team member position
- **THEN** the system SHALL notify the project's project admin members

#### Scenario: Super admin notified of project admin application
- **WHEN** user applies for project_admin position
- **THEN** the system SHALL notify all super_admin and root_super_admin
