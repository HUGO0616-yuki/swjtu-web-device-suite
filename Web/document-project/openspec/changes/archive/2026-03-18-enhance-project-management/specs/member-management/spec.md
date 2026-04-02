# Member Management Specification

## ADDED Requirements

### Requirement: User requests to join project

Regular users SHALL be able to submit requests to join specific projects with a reason statement.

#### Scenario: User submits join request

- **WHEN** user selects a project and submits join request with reason
- **THEN** system creates pending member request record
- **AND** system notifies super administrators

#### Scenario: User already member of project

- **WHEN** user attempts to request joining a project they are already member of
- **THEN** system rejects request with appropriate message

### Requirement: Super admin approves member request

Super administrators SHALL be able to approve pending member requests.

#### Scenario: Super admin approves request

- **WHEN** super admin approves a pending request
- **THEN** request status changes to approved
- **AND** user becomes project member
- **AND** system notifies user of approval

#### Scenario: Super admin rejects request

- **WHEN** super admin rejects a pending request with reason
- **THEN** request status changes to rejected
- **AND** system notifies user with rejection reason

### Requirement: View pending member requests

Super administrators SHALL be able to view all pending member requests.

#### Scenario: Super admin views request list

- **WHEN** super admin requests pending member requests
- **THEN** system returns all requests with user info, project name, reason, and submission time

### Requirement: Remove member from project

Super administrators SHALL be able to remove members from projects.

#### Scenario: Super admin removes member

- **WHEN** super admin removes a project member
- **THEN** member loses access to project documents immediately
- **AND** system logs the removal action

### Requirement: Move member between projects

Super administrators SHALL be able to move members from one project to another.

#### Scenario: Super admin moves member to different project

- **WHEN** super admin moves member from project A to project B
- **THEN** member is removed from project A
- **AND** member is added to project B
- **AND** system logs both actions

### Requirement: View project members

Users SHALL be able to view list of members in their projects.

#### Scenario: Member views project member list

- **WHEN** project member requests member list for their project
- **THEN** system returns list of members with names and join dates

#### Scenario: Non-member cannot view project members

- **WHEN** non-member attempts to view member list of a project
- **THEN** system returns 403 Forbidden error

### Requirement: Batch member operations

Super administrators SHALL be able to perform batch operations on member requests.

#### Scenario: Batch approve requests

- **WHEN** super admin selects multiple requests and clicks batch approve
- **THEN** all selected requests are approved
- **AND** all users become project members

### Requirement: Member role within project

Project members SHALL have role of either member or project_admin within a project.

#### Scenario: Promote member to project admin

- **WHEN** super admin promotes a member to project admin
- **THEN** member gains project admin privileges
- **AND** project admin can approve documents within project
