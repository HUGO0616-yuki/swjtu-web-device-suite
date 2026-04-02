## ADDED Requirements

### Requirement: Consistent Error Message Language
All error messages exposed to users SHALL be in Chinese.

#### Scenario: Resource not found error
- **WHEN** a requested resource does not exist
- **THEN** the error message SHALL be "请求的资源不存在"

#### Scenario: Permission denied error
- **WHEN** user lacks permission for an action
- **THEN** the error message SHALL be "您没有权限执行此操作"

#### Scenario: Validation error
- **WHEN** input validation fails
- **THEN** the error message SHALL describe the validation issue in Chinese

### Requirement: Standard Error Codes
All error responses SHALL include a string error code from a predefined set.

#### Scenario: Not found error code
- **WHEN** a resource is not found
- **THEN** `error.code` SHALL be "NOT_FOUND"

#### Scenario: Forbidden error code
- **WHEN** user lacks permission
- **THEN** `error.code` SHALL be "FORBIDDEN"

#### Scenario: Validation error code
- **WHEN** input validation fails
- **THEN** `error.code` SHALL be "VALIDATION_ERROR"

#### Scenario: Unauthorized error code
- **WHEN** authentication is required but missing/invalid
- **THEN** `error.code` SHALL be "UNAUTHORIZED"

#### Scenario: Server error code
- **WHEN** an unexpected server error occurs
- **THEN** `error.code` SHALL be "INTERNAL_ERROR"

### Requirement: HTTP Status Code Consistency
HTTP status codes SHALL accurately reflect the error type.

#### Scenario: 404 for not found
- **WHEN** a resource is not found
- **THEN** HTTP status SHALL be 404

#### Scenario: 403 for forbidden
- **WHEN** user lacks permission
- **THEN** HTTP status SHALL be 403

#### Scenario: 401 for unauthorized
- **WHEN** authentication fails
- **THEN** HTTP status SHALL be 401

#### Scenario: 400 for validation errors
- **WHEN** input validation fails
- **THEN** HTTP status SHALL be 400

#### Scenario: 500 for server errors
- **WHEN** an unexpected error occurs
- **THEN** HTTP status SHALL be 500

### Requirement: Frontend Error Display
The frontend SHALL display error messages in a user-friendly manner using Element Plus message components.

#### Scenario: Error displayed with ElMessage
- **WHEN** an API error occurs
- **THEN** the error message SHALL be displayed using `ElMessage.error()`

#### Scenario: No console.log in production
- **WHEN** handling errors
- **THEN** error details SHALL be logged using proper logging, not `console.log`

### Requirement: Error Response Utility
Backend services SHALL provide a centralized error response utility for consistent error formatting.

#### Scenario: Error utility returns standard format
- **WHEN** using the error utility
- **THEN** it SHALL return the standard envelope with `success: false` and populated `error` field
