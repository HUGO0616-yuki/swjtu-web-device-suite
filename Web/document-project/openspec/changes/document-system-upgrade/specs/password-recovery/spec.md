# Password Recovery Specification

## ADDED Requirements

### Requirement: Email-based password recovery
The system SHALL allow users to recover password via email verification.

#### Scenario: User requests email recovery
- **WHEN** user enters email on forgot password page
- **THEN** the system SHALL send verification code to that email if account exists

#### Scenario: Verification code validity
- **WHEN** verification code is sent
- **THEN** the code SHALL be valid for 15 minutes for regular users

#### Scenario: Admin verification code validity
- **WHEN** verification code is sent to admin account
- **THEN** the code SHALL be valid for 5 minutes only

#### Scenario: User resets password with code
- **WHEN** user enters valid verification code and new password
- **THEN** the system SHALL update the password

#### Scenario: Invalid code rejected
- **WHEN** user enters incorrect or expired verification code
- **THEN** the system SHALL reject with appropriate error message

### Requirement: Phone-based password recovery for admins
The system SHALL allow admin accounts to recover password via SMS verification.

#### Scenario: Admin requests SMS recovery
- **WHEN** admin enters phone number on forgot password page
- **THEN** the system SHALL send SMS verification code

#### Scenario: Phone number must be registered
- **WHEN** admin requests SMS recovery
- **THEN** the system SHALL verify phone number matches registered account

#### Scenario: SMS code validity
- **WHEN** SMS code is sent to admin
- **THEN** the code SHALL be valid for 5 minutes

#### Scenario: Regular user cannot use SMS recovery
- **WHEN** regular user attempts SMS recovery
- **THEN** the system SHALL indicate only email recovery is available

### Requirement: Password reset functionality
The system SHALL allow logged-in users to reset their password.

#### Scenario: User resets password while logged in
- **WHEN** user provides current password and new password
- **THEN** the system SHALL update password if current password is correct

#### Scenario: Current password verification
- **WHEN** user attempts password reset
- **THEN** the system SHALL verify current password before allowing change

#### Scenario: New password validation
- **WHEN** user sets new password
- **THEN** the system SHALL validate password meets security requirements

### Requirement: Password security requirements
The system SHALL enforce password security standards.

#### Scenario: Minimum length required
- **WHEN** user sets password
- **THEN** the system SHALL require minimum 8 characters

#### Scenario: Complexity requirements
- **WHEN** user sets password
- **THEN** the system SHALL require at least one uppercase, one lowercase, one number

#### Scenario: Password cannot reuse recent passwords
- **WHEN** user sets new password
- **THEN** the system SHALL reject if same as last 3 passwords

### Requirement: Verification code rate limiting
The system SHALL limit verification code requests to prevent abuse.

#### Scenario: Rate limit on code requests
- **WHEN** user requests verification code more than 3 times in 1 hour
- **THEN** the system SHALL temporarily block further requests

#### Scenario: Rate limit notification
- **WHEN** rate limit is exceeded
- **THEN** the system SHALL inform user when they can try again

### Requirement: Recovery attempt logging
The system SHALL log all password recovery attempts for security auditing.

#### Scenario: Log includes user and timestamp
- **WHEN** recovery attempt is made
- **THEN** the system SHALL log user identifier and timestamp

#### Scenario: Admin recovery logs more detailed
- **WHEN** admin account recovery is attempted
- **THEN** the system SHALL also log IP address and user agent

#### Scenario: Failed attempts logged
- **WHEN** recovery attempt fails
- **THEN** the system SHALL log the failure reason

### Requirement: Account lockout after failed attempts
The system SHALL temporarily lock accounts after multiple failed recovery attempts.

#### Scenario: Lockout after 5 failed attempts
- **WHEN** user fails verification 5 times within 15 minutes
- **THEN** the system SHALL lock account for 30 minutes

#### Scenario: Admin lockout more restrictive
- **WHEN** admin fails verification 3 times within 10 minutes
- **THEN** the system SHALL lock account for 60 minutes

#### Scenario: Lockout notification
- **WHEN** account is locked
- **THEN** the system SHALL notify user of lockout duration

### Requirement: Recovery notification
The system SHALL notify users when password is successfully changed.

#### Scenario: Email notification on password change
- **WHEN** password is successfully changed
- **THEN** the system SHALL send email notification to user

#### Scenario: Notification includes timestamp and IP
- **WHEN** notification is sent
- **THEN** the system SHALL include timestamp and IP address of change

### Requirement: Recovery link alternative
The system SHALL support password reset link as alternative to verification code.

#### Scenario: Reset link sent via email
- **WHEN** user requests reset link instead of code
- **THEN** the system SHALL send email with unique reset link

#### Scenario: Reset link single use
- **WHEN** reset link is used
- **THEN** the system SHALL invalidate the link for future use

#### Scenario: Reset link expiration
- **WHEN** reset link is generated
- **THEN** the link SHALL expire after validity period (15 min for users, 5 min for admins)
