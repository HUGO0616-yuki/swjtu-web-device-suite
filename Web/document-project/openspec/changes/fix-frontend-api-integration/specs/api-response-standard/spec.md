## ADDED Requirements

### Requirement: Standard Response Envelope Structure
All API endpoints SHALL return responses in a standardized envelope format with `success`, `data`, `error`, and `meta` fields.

#### Scenario: Successful single item response
- **WHEN** a GET request for a single resource succeeds
- **THEN** the response SHALL contain `success: true`, `data` with the resource object, `error: null`, and `meta: null`

#### Scenario: Successful list response with pagination
- **WHEN** a GET request for a list of resources succeeds
- **THEN** the response SHALL contain `success: true`, `data` with an array of items, `error: null`, and `meta` with `total`, `page`, and `page_size`

#### Scenario: Successful creation response
- **WHEN** a POST request creates a resource successfully
- **THEN** the response SHALL contain `success: true`, `data` with the created resource, `error: null`, and `meta: null`

### Requirement: Response Data Field
The `data` field SHALL contain the response payload on success and SHALL be `null` on error.

#### Scenario: Data contains single object
- **WHEN** requesting a single resource
- **THEN** `data` SHALL be an object containing the resource fields

#### Scenario: Data contains array
- **WHEN** requesting a list of resources
- **THEN** `data` SHALL be an array of resource objects

#### Scenario: Data is null on error
- **WHEN** an error occurs
- **THEN** `data` SHALL be `null`

### Requirement: Response Error Field
The `error` field SHALL be `null` on success and SHALL contain `code` and `message` on error.

#### Scenario: Error is null on success
- **WHEN** the request succeeds
- **THEN** `error` SHALL be `null`

#### Scenario: Error contains code and message
- **WHEN** an error occurs
- **THEN** `error` SHALL be an object with `code` (string) and `message` (string in Chinese)

### Requirement: Response Meta Field for Pagination
The `meta` field SHALL contain pagination metadata for list endpoints and SHALL be `null` for non-paginated responses.

#### Scenario: Meta contains pagination info
- **WHEN** returning a paginated list
- **THEN** `meta` SHALL contain `total` (number), `page` (number), and `page_size` (number)

#### Scenario: Meta is null for single item
- **WHEN** returning a single item
- **THEN** `meta` SHALL be `null`

### Requirement: Frontend Response Parsing
The frontend SHALL parse responses using the standardized envelope structure without fallback patterns.

#### Scenario: Frontend accesses data directly
- **WHEN** frontend receives a successful response
- **THEN** it SHALL access `response.data` directly without `||` fallback chains

#### Scenario: Frontend checks success flag
- **WHEN** frontend receives any response
- **THEN** it SHALL check `response.success` to determine outcome

#### Scenario: Frontend displays error message
- **WHEN** frontend receives an error response
- **THEN** it SHALL display `response.error.message` to the user
