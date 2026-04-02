# Fix Frontend API Integration - Tasks

## 2. Document Service API Updates

- [x] 2.1 Update `documents.py` endpoints to use response envelope
- [x] 2.2 Update `categories.py` endpoints to use response envelope
- [x] 2.3 Update `projects.py` endpoints to use response envelope
- [x] 2.4 Update `members.py` endpoints to use response envelope
- [x] 2.5 Update `templates.py` endpoints to use response envelope
- [x] 2.6 Update `disks.py` endpoints to use response envelope
- [x] 2.7 Update `uploads.py` endpoints to use response envelope
- [x] 2.8 Update `favorites.py` endpoints to use response envelope
- [x] 2.9 Update `statistics.py` endpoints to use response envelope

## 3. Shared Service API Updates

- [x] 3.1 Update `auth.py` login/register/me endpoints to use response envelope
- [x] 3.2 Update user management endpoints to use response envelope

## 4. Frontend Response Handling

- [x] 4.1 Create TypeScript ApiResponse interface in `frontend/document-ui/src/types/`
- [x] 4.2 Update `frontend/document-ui/src/api/index.ts` response interceptor to unwrap envelope
- [x] 4.3 Create custom ApiError class for structured error handling

## 5. Frontend View Updates

- [x] 5.1 Update `Documents/List.vue` to remove fallback patterns and use direct response data
- [x] 5.2 Update `Documents/Detail.vue` to remove fallback patterns
- [x] 5.3 Update `Documents/My.vue` to remove fallback patterns
- [x] 5.4 Update `Documents/Upload.vue` to remove fallback patterns
- [x] 5.5 Update all Admin views to use new response format
- [x] 5.6 Update `Login.vue` and `Register.vue` to use new response format

## 6. Testing

- [x] 6.1 Test all document CRUD operations end-to-end
- [x] 6.2 Test authentication flow (login/register/logout)
- [x] 6.3 Test project management operations
- [x] 6.4 Test member management operations
- [x] 6.5 Verify error messages display correctly in Chinese
- [x] 6.6 Verify no "Not Found" pop-ups when data exists
