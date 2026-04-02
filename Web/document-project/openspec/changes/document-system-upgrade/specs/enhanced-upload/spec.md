# Enhanced Upload Specification

## ADDED Requirements

### Requirement: Upload requires project and folder selection
The system SHALL require users to select both project and target folder for uploads.

#### Scenario: Project selection required
- **WHEN** user initiates upload without selecting project
- **THEN** the system SHALL prompt for project selection

#### Scenario: Folder selection required
- **WHEN** user initiates upload without selecting folder
- **THEN** the system SHALL prompt for folder selection

#### Scenario: Folder list filtered by project
- **WHEN** user selects a project
- **THEN** the system SHALL display only folders belonging to that project

### Requirement: Single file upload support
The system SHALL support uploading individual files.

#### Scenario: Single file upload succeeds
- **WHEN** user uploads a single valid file
- **THEN** the system SHALL create a document record and approval record

#### Scenario: Single file upload shows progress
- **WHEN** file is being uploaded
- **THEN** the system SHALL display upload progress percentage

### Requirement: Multiple file batch upload support
The system SHALL support uploading multiple files in a single batch.

#### Scenario: Batch upload creates individual records
- **WHEN** user uploads multiple files
- **THEN** the system SHALL create a separate document record for each file

#### Scenario: Batch upload to same folder
- **WHEN** user uploads multiple files
- **THEN** all files SHALL be associated with the same project and folder

#### Scenario: Partial success handling
- **WHEN** some files in batch fail to upload
- **THEN** the system SHALL successfully process valid files and report failures separately

#### Scenario: Batch upload does not rollback on failure
- **WHEN** one file in batch fails
- **THEN** the system SHALL NOT rollback successfully uploaded files

### Requirement: Extended file type support
The system SHALL support the following file types:
- Office documents (doc, docx, xls, xlsx, ppt, pptx)
- PDF files
- Image files (jpg, jpeg, png, gif, bmp, webp)
- Text files (txt)
- Video files (mp4, mov, avi, mkv, webm)
- Archive files (zip, rar, 7z, tar, gz)
- CAD files (dwg, dxf, dgn, rvt)

#### Scenario: Supported file type accepted
- **WHEN** user uploads a file with supported extension
- **THEN** the system SHALL accept the upload

#### Scenario: Unsupported file type rejected
- **WHEN** user uploads a file with unsupported extension
- **THEN** the system SHALL reject with list of supported types

#### Scenario: File type validated by extension
- **WHEN** user uploads a file
- **THEN** the system SHALL validate file type by extension and MIME type

### Requirement: Configurable upload size limit
The system SHALL support configurable maximum upload size instead of hardcoded limit.

#### Scenario: Default size limit applied
- **WHEN** file exceeds configured MAX_UPLOAD_SIZE_MB
- **THEN** the system SHALL reject with size limit error

#### Scenario: Size limit configurable
- **WHEN** administrator sets MAX_UPLOAD_SIZE_MB to 500, 2048, or 10240
- **THEN** the system SHALL enforce the configured limit

#### Scenario: Size limit displayed to user
- **WHEN** user views upload interface
- **THEN** the system SHALL display current maximum file size

### Requirement: Streaming upload implementation
The system SHALL implement streaming upload to avoid loading entire file into memory.

#### Scenario: Large file streamed to disk
- **WHEN** large file is uploaded
- **THEN** the system SHALL write file to disk in chunks without full memory load

#### Scenario: Memory usage remains stable
- **WHEN** files of varying sizes are uploaded
- **THEN** the system memory usage SHALL remain within acceptable bounds

### Requirement: Upload creates draft document
The system SHALL create a draft document when upload completes, and approval records SHALL only be created when the author explicitly submits for approval.

#### Scenario: Upload creates draft only
- **WHEN** document upload completes
- **THEN** the system SHALL create a document record with status `draft`
- **AND** the system SHALL NOT create an approval_records entry yet

#### Scenario: Approval record created on submit
- **WHEN** author submits a draft document for approval
- **THEN** the system SHALL create an approval_records entry
- **AND** the system SHALL set document status to pending_approval

### Requirement: Backup option on upload
The system SHALL allow users to indicate backup preference during upload.

#### Scenario: Backup checkbox available
- **WHEN** user uploads file
- **THEN** the system SHALL display a backup checkbox option

#### Scenario: Backup option disabled for non-admin users
- **WHEN** regular member uploads file
- **THEN** the system SHALL NOT allow selection of backup disk

#### Scenario: Default backup policy applied
- **WHEN** user checks backup option
- **THEN** the system SHALL use the global default backup disk configured by admin

### Requirement: Upload preserves file metadata
The system SHALL extract and store file metadata during upload.

#### Scenario: Original filename preserved
- **WHEN** file is uploaded
- **THEN** the system SHALL store the original filename

#### Scenario: File size recorded
- **WHEN** file is uploaded
- **THEN** the system SHALL record the file size in bytes

#### Scenario: Upload timestamp recorded
- **WHEN** file is uploaded
- **THEN** the system SHALL record upload timestamp
