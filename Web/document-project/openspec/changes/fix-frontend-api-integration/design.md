## Context

The document management system has two backend services (document-service on port 8003, shared-service on port 8011) and a Vue 3 frontend. Currently:

**Backend Issues:**
- No consistent response envelope across endpoints
- Some endpoints return raw Pydantic models, others return dicts
- Pagination metadata varies between endpoints
- Error messages are inconsistent (some English, some Chinese)

**Frontend Issues:**
- Uses fallback patterns: `response.items || response.data || []`
- Cannot reliably distinguish between success/failure responses
- Displays generic error messages without context
- Shows "Not Found" pop-ups even when data exists

## Goals / Non-Goals

**Goals:**
- Implement a standardized API response envelope for all endpoints
- Unify error handling with consistent Chinese error messages
- Update frontend to properly parse standardized responses
- Remove uncertainty in response handling (no more fallback patterns)

**Non-Goals:**
- Changing API endpoints URLs or HTTP methods
- Modifying business logic or data models
- Adding new features or endpoints
- Performance optimization (out of scope)

## Decisions

### 1. Response Envelope Structure

**Decision:** Use a standard envelope with `success`, `data`, `error`, and `meta` fields.

```typescript
interface ApiResponse<T> {
  success: boolean;
  data: T | null;
  error: { code: string; message: string } | null;
  meta?: {
    total: number;
    page: number;
    pageSize: number;
  };
}
```

**Rationale:** This structure is explicit and self-documenting. The `success` flag eliminates ambiguity. `data` is null on error, `error` is null on success.

**Alternatives Considered:**
- HTTP status codes only (rejected: loses detail, frontend already sees status)
- Nested `data` in all responses (rejected: inconsistent with current patterns)

### 2. Backend Implementation Strategy

**Decision:** Create a response utility module in each service with helper functions.

```python
# backend/*/app/core/response.py
def success(data: Any, meta: Optional[dict] = None) -> dict:
    return {"success": True, "data": data, "error": None, "meta": meta}

def error(code: str, message: str) -> dict:
    return {"success": False, "data": None, "error": {"code": code, "message": message}}
```

**Rationale:** Centralized response creation ensures consistency. Easy to modify in one place.

**Alternatives Considered:**
- Middleware wrapper (rejected: harder to control per-endpoint)
- Pydantic response model (rejected: overkill for simple wrapper)

### 3. Error Code Strategy

**Decision:** Use string error codes with Chinese messages.

```python
ERROR_CODES = {
    "NOT_FOUND": "资源不存在",
    "FORBIDDEN": "您没有权限执行此操作",
    "VALIDATION_ERROR": "请求参数无效",
    # ...
}
```

**Rationale:** String codes are self-documenting. Chinese messages match the user base.

### 4. Frontend Response Parsing

**Decision:** Update axios interceptors to unwrap the envelope and throw on `success: false`.

```typescript
// interceptor
if (!response.data.success) {
  throw new ApiError(response.data.error.code, response.data.error.message);
}
return response.data.data; // unwrap
```

**Rationale:** Views don't need to check `success` - they just use the data or catch errors.

**Alternatives Considered:**
- Keep envelope in views (rejected: adds boilerplate)
- Two interceptors for different patterns (rejected: complexity)

### 5. Migration Strategy

**Decision:** Update backend first, then frontend. Deploy together.

**Rationale:** Breaking change requires coordinated deployment. Backend change is mechanical.

## Risks / Trade-offs

**Risk: Breaking existing API clients** → Mitigation: This is an internal system with single frontend client. Deploy together.

**Risk: Missing edge cases in migration** → Mitigation: Implement response utility first, then update endpoints incrementally with testing.

**Risk: Error code explosion** → Mitigation: Define a fixed set of error codes upfront. Use `UNKNOWN_ERROR` for edge cases.

**Trade-off:** Adds response wrapper overhead to every endpoint → Acceptable for consistency benefits.

## Open Questions

1. Should internal API (`/internal/*`) use the same envelope? **Decision: No, internal APIs can stay minimal.**
2. Should we version the envelope structure? **Decision: No need yet, add if structure changes.**
