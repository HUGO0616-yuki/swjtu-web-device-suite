# Role Permission System Specification

## Terminology

- Global role code: `projects_admin`
- Project-local admin membership: `project_members.role = admin`
- Requested project admin position: `requested_role = project_admin`

## ADDED Requirements

### Requirement: Root Super Admin role exists
The system SHALL maintain exactly one `root_super_admin` role with the highest privileges.

#### Scenario: Root admin has full system access
- **WHEN** a user with `root_super_admin` role accesses any system function
- **THEN** the system SHALL grant access without restriction

#### Scenario: Root admin can manage super admin role
- **WHEN** root_super_admin grants or revokes `super_admin` role for a user
- **THEN** the system SHALL update the user's role accordingly

### Requirement: Deletion follows scoped authority
The system SHALL enforce deletion permissions based on resource scope and actor authority.

#### Scenario: Root admin can delete any document
- **WHEN** root_super_admin requests to delete a document
- **THEN** the system SHALL delete the document and its physical file

#### Scenario: Super admin can delete any document
- **WHEN** super_admin requests to delete a document
- **THEN** the system SHALL delete the document and its physical file

#### Scenario: Project admin can delete managed project document
- **WHEN** project admin requests to delete a document in a managed project
- **THEN** the system SHALL delete the document and its physical file

#### Scenario: Uploader can delete own draft document
- **WHEN** uploader requests to delete their own draft document
- **THEN** the system SHALL delete the document and its physical file

#### Scenario: Uploader cannot delete approved document
- **WHEN** uploader requests to delete their own approved document
- **THEN** the system SHALL reject the request with a permission error

#### Scenario: Regular member cannot delete others' documents
- **WHEN** regular member requests to delete another user's document
- **THEN** the system SHALL reject the request with a permission error

### Requirement: Super Admin role supports multiple instances
The system SHALL allow multiple users to have the `super_admin` role simultaneously.

#### Scenario: Multiple super admins can exist
- **WHEN** root_super_admin grants `super_admin` role to multiple users
- **THEN** the system SHALL allow all users to have `super_admin` privileges

#### Scenario: Super admin has global management access
- **WHEN** super_admin accesses any project or document
- **THEN** the system SHALL grant read and write access (except deletion)

#### Scenario: Super admin can approve project admin applications
- **WHEN** a user applies for project_admin role
- **THEN** super_admin SHALL be able to approve or reject the application

### Requirement: Project Admin manages assigned projects only
The system SHALL restrict project admin permissions to projects they are assigned to manage.

#### Scenario: Project admin can manage own project documents
- **WHEN** project admin accesses documents in their managed project
- **THEN** the system SHALL allow full management except deletion

#### Scenario: Project admin cannot access other projects
- **WHEN** project admin attempts to access a project they do not manage
- **THEN** the system SHALL deny access with a permission error

#### Scenario: Project admin can approve team member applications
- **WHEN** a user applies to join a project as a team member
- **THEN** the project's project admin members SHALL be able to approve or reject

#### Scenario: Project admin can remove team members
- **WHEN** project admin removes a regular member from their project
- **THEN** the system SHALL revoke the member's access to that project

#### Scenario: Project admin cannot manage other project admins
- **WHEN** project admin attempts to grant or revoke project admin privileges
- **THEN** the system SHALL reject the request with a permission error

### Requirement: Member has basic project access
The system SHALL provide `member` role with limited permissions for projects they belong to.

#### Scenario: Member can upload documents
- **WHEN** member uploads a document to their project
- **THEN** the system SHALL accept the upload and create pending approval record

#### Scenario: Member can view approved documents
- **WHEN** member views documents in their project
- **THEN** the system SHALL show only approved documents and their own pending/rejected documents

#### Scenario: Member can download approved documents
- **WHEN** member downloads a document from their project
- **THEN** the system SHALL allow download if the document is approved

#### Scenario: Member cannot view other members' pending documents
- **WHEN** member attempts to view another member's pending document
- **THEN** the system SHALL deny access

### Requirement: Role hierarchy and inheritance
The system SHALL implement role hierarchy where higher roles inherit permissions from lower roles.

#### Scenario: Project admin inherits member permissions
- **WHEN** project admin performs any action a member can do
- **THEN** the system SHALL grant access

#### Scenario: Super admin inherits project admin permissions
- **WHEN** super_admin performs any action a project admin can do
- **THEN** the system SHALL grant access

### Requirement: Role assignment requires appropriate authority
The system SHALL enforce role assignment rules based on the target role.

#### Scenario: Only root admin can assign super admin role
- **WHEN** any user other than root_super_admin attempts to grant super_admin role
- **THEN** the system SHALL reject the request

#### Scenario: Only super admin+ can assign project admin role
- **WHEN** super_admin or root_super_admin assigns projects_admin role
- **THEN** the system SHALL grant the role

#### Scenario: Project admin cannot assign project admin role
- **WHEN** project admin attempts to assign project admin privileges
- **THEN** the system SHALL reject the request
