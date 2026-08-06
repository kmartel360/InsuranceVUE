# Android/Mobile: Handling 204 No Content Responses

## Problem

DELETE operations in the backend return HTTP **204 No Content** (standard RESTful behavior) with an empty response body. Some HTTP client libraries and mobile frameworks incorrectly treat `null` body as an error when checking `response.body() != null`.

## Symptoms

- DELETE operations succeed on the backend (resource is deleted)
- Android/mobile app shows "error code 204" to user
- Error logs show failed deletion despite successful database operation

## Root Cause

Incorrect response validation:

```kotlin
// ❌ WRONG - treats 204 as error
if (response.isSuccessful && response.body() != null) {
    Result.Success(response.body()!!)
} else {
    Result.Error("Failed to delete: ${response.code()}")
}
```

The condition `response.body() != null` fails for 204 responses because **204 explicitly means "success with no body"**.

## Solution

Check only `isSuccessful` and provide default response when body is null:

```kotlin
// ✅ CORRECT - handles 204 properly
if (response.isSuccessful) {
    // 204 No Content responses have null body, which is correct
    Result.Success(response.body() ?: MessageResponse(message = "Deleted successfully"))
} else {
    Result.Error("Failed to delete: ${response.code()}")
}
```

## Fixed Repositories (2026-01-15)

All DELETE methods in [androidapp/.../data/repository/Repositories.kt](../../androidapp/app/src/main/java/com/example/insurancemanagement/data/repository/Repositories.kt) were updated:

- `deleteClient()`
- `deleteContact()`
- `deletePolicy()`
- `deleteTodo()`
- `deleteBudget()`
- `deleteCommercialCoverage()`

## Backend Decision

**Keep 204 No Content** - This is the correct HTTP status code for successful DELETE operations with no response body. Changing to 200 OK with a JSON body would be:

- Less RESTful
- Less efficient (unnecessary serialization)
- Non-standard (violates HTTP spec best practices)

Client implementations should handle 204 correctly rather than forcing backend to return unnecessary data.

## Related

- [error-handling.md](error-handling.md)
- [API Overview](../api/overview.md)

## References

- [RFC 9110 Section 15.3.5](https://www.rfc-editor.org/rfc/rfc9110.html#status.204) - 204 No Content specification
- [REST API Design](https://restfulapi.net/http-status-204-no-content/) - When to use 204
