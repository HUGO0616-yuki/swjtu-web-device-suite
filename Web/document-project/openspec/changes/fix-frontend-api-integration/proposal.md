## Why

The frontend displays multiple "Not Found" errors and interaction issues when navigating between modules. Users see pop-ups claiming content cannot be found, despite the content being visible. This is caused by inconsistencies between frontend response handling patterns and backend API response formats - the frontend uses fallback patterns (`response.items || response.data || []`) indicating uncertainty about expected response structures, while backend endpoints return inconsistent formats (some with envelopes, some without).

## What Changes

- Standardize all API response formats to use a consistent envelope structure
- Fix frontend response handling to properly parse standardized responses
- Unify error message handling and display
- Ensure all list endpoints return consistent pagination metadata
- Remove fallback patterns in favor of explicit response parsing

## Capabilities

### New Capabilities

- `api-response-standard`: Standardized API response envelope format with success/data/error/meta structure for all endpoints
- `error-handling-unified`: Unified error handling with consistent Chinese error messages and proper HTTP status codes

### Modified Capabilities

- `document-api`: Document CRUD endpoints will use standardized response envelope
- `project-api`: Project management endpoints will use standardized response envelope
- `member-api`: Member management endpoints will use standardized response envelope
- `auth-api`: Authentication endpoints will use standardized response envelope

## Impact

**Frontend:**
- `frontend/document-ui/src/api/index.ts` - Update response interceptors
- `frontend/document-ui/src/api/*.ts` - Update all API modules
- `frontend/document-ui/src/views/` - Update response parsing in all views

**Backend:**
- `backend/document-service/app/api/v1/*.py` - Standardize all endpoint responses
- `backend/shared-service/app/api/v1/*.py` - Standardize auth/user endpoint responses
- New response wrapper utility in both services

**Breaking Changes:**
- **BREAKING**: All API response formats will change - existing clients must update response parsing
