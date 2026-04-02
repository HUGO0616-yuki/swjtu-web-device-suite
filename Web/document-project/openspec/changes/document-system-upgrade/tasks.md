# Document System Upgrade - Implementation Tasks

## 1. Database Schema Updates

- [x] 1.1 Create `folders` table migration (id, project_id, parent_id, name, path_key, target_count, cap_count, status, sort_order, created_by, timestamps)
- [x] 1.2 Create `approval_records` table migration (id, document_id, approver_id, action, reason, timestamps)
- [x] 1.3 Add `status` column to `documents` table (draft, pending_approval, approved, rejected)
- [x] 1.4 Add `folder_id` column to `documents` table
- [x] 1.5 Add `approved_at` timestamp to `documents` table
- [x] 1.6 Add `is_backed_up` and `backed_up_at` columns to `documents` table
- [x] 1.7 Add `requested_role` column to `member_requests` table (project_admin/member)
- [x] 1.8 Add `is_root` column to `users` table for root_super_admin identification
- [x] 1.9 Add `phone` column to `users` table for SMS recovery
- [x] 1.10 Create `password_reset_tokens` table migration
- [x] 1.11 Create `backup_disks` table for backup disk configuration
- [x] 1.12 Create system settings table for default backup disk and upload size limit

## 2. Role Permission System (Backend)

- [x] 2.1 Add `root_super_admin` role to roles table in shared_db
- [x] 2.2 Create `require_root_admin` dependency in shared-service
- [x] 2.3 Create `require_project_admin` dependency in document-service
- [x] 2.4 Update `RequireRole` class to support hierarchy check
- [x] 2.5 Add role grant/revoke API endpoints in shared-service
- [x] 2.6 Implement deletion permission check across all delete endpoints
- [x] 2.7 Update AuthClient in document-service to handle new roles
- [x] 2.8 Write unit tests for permission dependencies

## 3. Folder Hierarchy (Backend)

- [x] 3.1 Create `Folder` SQLAlchemy model in document-service
- [x] 3.2 Create `FolderSchema` for request/response validation
- [x] 3.3 Implement `GET /api/v1/projects/{id}/folders` - list project folders
- [x] 3.4 Implement `POST /api/v1/projects/{id}/folders` - create folder
- [x] 3.5 Implement `PUT /api/v1/folders/{id}` - update folder
- [x] 3.6 Implement `GET /api/v1/folders/{id}` - get folder details
- [x] 3.7 Implement `DELETE /api/v1/folders/{id}` - delete folder (root_admin only)
- [x] 3.8 Implement folder tree query with recursive CTE
- [x] 3.9 Implement folder capacity check logic
- [x] 3.10 Implement folder name uniqueness validation
- [x] 3.11 Write unit tests for folder service

## 4. Document Approval Workflow (Backend)

- [x] 4.1 Create `ApprovalRecord` SQLAlchemy model
- [x] 4.2 Add status field to Document model with state machine
- [x] 4.3 Implement `POST /api/v1/documents/{id}/submit` - submit for approval
- [x] 4.4 Implement `POST /api/v1/approvals/documents/{id}/approve` - approve document
- [x] 4.5 Implement `POST /api/v1/approvals/documents/{id}/reject` - reject document with reason
- [x] 4.6 Implement `GET /api/v1/documents/{id}/approval-history` - get approval records
- [x] 4.7 Update document list query with visibility rules
- [x] 4.8 Implement document resubmission with file replacement
- [x] 4.9 Add approval notification logic
- [x] 4.10 Write unit tests for approval workflow

## 5. Enhanced Upload (Backend)

- [x] 5.1 Create streaming upload endpoint with chunk writing
- [x] 5.2 Add configurable `MAX_UPLOAD_SIZE_MB` to config
- [x] 5.3 Implement file type validation by extension and MIME
- [x] 5.4 Update upload endpoint to require folder_id
- [x] 5.5 Implement batch upload with partial success handling
- [x] 5.6 Update document creation to set initial status to draft; create approval record on explicit submit
- [x] 5.7 Implement backup option integration in upload
- [x] 5.8 Update file storage path to include folder hierarchy
- [x] 5.9 Write unit tests for upload service

## 6. Join Project Flow (Backend)

- [x] 6.1 Update member request creation to include requested_role
- [x] 6.2 Implement role-based approval routing logic
- [x] 6.3 Update member request list to filter by role type
- [x] 6.4 Add first-time user detection API
- [x] 6.5 Implement project admin application approval (super_admin only)
- [x] 6.6 Implement team member application approval (project admin member or super_admin)
- [x] 6.7 Write unit tests for join project flow

## 7. Backup Center (Backend)

- [x] 7.1 Create backup disk management API (CRUD)
- [x] 7.2 Implement default backup disk configuration API
- [x] 7.3 Implement manual backup endpoint
- [x] 7.4 Implement automatic backup on upload
- [x] 7.5 Implement backup verification with checksum
- [x] 7.6 Create backup status query API
- [x] 7.7 Create backup history/logs API
- [x] 7.8 Write unit tests for backup service

## 8. Statistics Dashboard (Backend)

- [x] 8.1 Implement global statistics API (total approved/total target)
- [x] 8.2 Implement project-level statistics API
- [x] 8.3 Implement folder-level statistics API with tree structure
- [x] 8.4 Implement pending/rejected/backup counts API
- [x] 8.5 Implement capacity utilization calculation
- [x] 8.6 Implement statistics export to CSV
- [x] 8.7 Add date range filtering to statistics
- [x] 8.8 Write unit tests for statistics service

## 9. Password Recovery (Backend)

- [x] 9.1 Create verification code generation and storage (Redis)
- [x] 9.2 Implement `POST /api/v1/auth/forgot-password` - send code
- [x] 9.3 Implement `POST /api/v1/auth/verify-code` - verify code
- [x] 9.4 Implement `POST /api/v1/auth/reset-password` - reset with code
- [x] 9.5 Implement `POST /api/v1/auth/change-password` - logged-in reset
- [x] 9.6 Add SMS integration for admin accounts
- [x] 9.7 Implement rate limiting for code requests
- [x] 9.8 Implement account lockout after failed attempts
- [x] 9.9 Add recovery attempt logging
- [x] 9.10 Write unit tests for password recovery

## 10. Frontend - Role & Permission Updates
- [x] 10.1 Update auth store with new role checks (isRootAdmin, isProjectAdmin)
- [x] 10.2 Update role directive to support root_super_admin
- [x] 10.3 Update router guards for new permission rules
- [x] 10.4 Add role management UI for root_super_admin
- [x] 10.5 Update navigation menu visibility based on roles

## 11. Frontend - Project Management Module

- [x] 11.1 Create ProjectManagement.vue layout with tabs
- [x] 11.2 Create ProjectDocs.vue - project document management tab
- [x] 11.3 Create FolderManagement.vue - folder management tab
- [x] 11.4 Create TeamManagement.vue - team management tab
- [x] 11.5 Implement folder tree component with drag support
- [x] 11.6 Implement folder creation/edit form with quota fields
- [x] 11.7 Implement member list with approval actions
- [x] 11.8 Add project/folder API services

## 12. Frontend - Folder Hierarchy

- [x] 12.1 Create folder store (Pinia) for tree state
- [x] 12.2 Update upload form to include folder selection
- [x] 12.3 Update document list to show folder path
- [x] 12.4 Implement folder breadcrumb navigation
- [x] 12.5 Add folder capacity indicator component

## 13. Frontend - Document Approval
- [x] 13.1 Update document list with status badges
- [x] 13.2 Create approval dialog component
- [x] 13.3 Create rejection dialog with reason input
- [x] 13.4 Create approval history component
- [x] 13.5 Update document detail with resubmit functionality
- [x] 13.6 Add document visibility filtering

## 14. Frontend - Join Project Updates

- [x] 14.1 Update JoinProject.vue with position selection
- [x] 14.2 Add first-time user guidance modal
- [x] 14.3 Update navigation to put Join Project first
- [x] 14.4 Add application status display

## 15. Frontend - Enhanced Upload

- [x] 15.1 Update Upload.vue with project/folder selection
- [x] 15.2 Implement multi-file upload UI
- [x] 15.3 Add upload progress bar component
- [x] 15.4 Add backup option checkbox
- [x] 15.5 Implement partial success/failure display

## 16. Frontend - Backup Center

- [x] 16.1 Create BackupCenter.vue page
- [x] 16.2 Create backup disk management component
- [x] 16.3 Create backup status list component
- [x] 16.4 Add manual backup action to document list
- [x] 16.5 Add backup statistics display

## 17. Frontend - Statistics Dashboard

- [x] 17.1 Create Statistics.vue page
- [x] 17.2 Create progress bar components with color coding
- [x] 17.3 Create project statistics card component
- [x] 17.4 Create folder tree with progress display
- [x] 17.5 Add export functionality
- [x] 17.6 Add date range filter

## 18. Frontend - Password Recovery

- [x] 18.1 Create ForgotPassword.vue page
- [x] 18.2 Create ResetPassword.vue page
- [x] 18.3 Add phone recovery option for admins
- [x] 18.4 Create ChangePassword dialog in settings
- [x] 18.5 Add verification code input component

## 19. Testing & Quality

- [x] 19.1 Write integration tests for role permissions
- [x] 19.2 Write integration tests for folder operations
- [x] 19.3 Write integration tests for approval workflow
- [x] 19.4 Write integration tests for upload flow
- [x] 19.5 Write E2E tests for critical user journeys
- [x] 19.6 Run security audit on new endpoints
- [x] 19.7 Performance test for large file uploads
- [x] 19.8 Performance test for statistics calculations

## 20. Deployment & Migration

- [x] 20.1 Create database migration scripts
- [x] 20.2 Create data migration for existing documents (default folder)
- [x] 20.3 Update docker-compose.yml if needed
- [x] 20.4 Update environment variables documentation
- [x] 20.5 Create rollback scripts
- [x] 20.6 Deploy to staging environment
- [x] 20.7 Run smoke tests on staging
- [x] 20.8 Deploy to production
