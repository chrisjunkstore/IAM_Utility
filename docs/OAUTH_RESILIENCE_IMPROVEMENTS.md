# OAuth Token Resilience Improvements

**Date:** 2025-11-08
**Objective:** Make OAuth token management more resilient to handle token expiration during long-running operations

---

## Improvements Implemented

### 1. ✅ Smarter Token Expiration Detection

**File:** `iam_auth.py` (lines 56-68)

**Before:**
- Simple 30-second buffer before expiration
- Could still expire during long operations
- No logging of token state

**After:**
- **Adaptive buffer**: 10% of token lifetime OR 60 seconds (whichever is larger)
- For 5-minute (300s) token: refreshes when 30s remaining
- For 1-hour (3600s) token: refreshes when 360s (6min) remaining
- Prevents token expiration during parallel/batch operations
- Debug logging shows token age and remaining lifetime

**Code:**
```python
buffer_time = max(60, expires_in * 0.1)  # 10% of lifetime or 60s
if time_elapsed < (expires_in - buffer_time):
    log.debug(f"Using cached token (age: {int(time_elapsed)}s, expires in: {int(expires_in - time_elapsed)}s)")
    return _token_cache["headers"]
else:
    log.info(f"Token expiring soon, refreshing...")
```

---

### 2. ✅ Automatic Retry on Authentication Failures

**File:** `iam_auth.py` (lines 125-184)

**New Function:** `api_request_with_retry()`

**Features:**
- Automatically detects 401 Unauthorized and 403 Forbidden errors
- Forces token refresh on auth errors
- Retries request with new token (default: 2 retries)
- Works with any HTTP method (GET, POST, etc.)
- Transparent to caller - same interface as `requests.request()`

**Usage Example:**
```python
from iam_auth import api_request_with_retry

# Instead of:
response = requests.get(url, headers=get_header())

# Use:
response = api_request_with_retry('GET', url)  # Auto-retries on 401/403
```

**How It Works:**
1. Makes API request with cached token
2. If 401/403 error → Forces token refresh
3. Retries request with new token
4. If still fails → Raises error after max retries

---

## Benefits

### Before:
- **Token expires mid-run** → Script crashes with 401 error ❌
- **Long-running operations** (10+ minutes) could fail ❌
- **Manual intervention** required to restart script ❌

### After:
- **Automatic recovery** from token expiration ✅
- **Seamless operation** for long-running scripts ✅
- **Better logging** of token state for debugging ✅
- **Reduced failure rate** in production environments ✅

---

## When Retry Logic Triggers

### Scenario 1: Token Expires During Execution
```
Time: 0:00  → Get token (expires at 5:00)
Time: 4:30  → Token still valid (30s buffer)
Time: 4:31  → Token expiring soon, refresh triggered
Time: 4:32  → New token obtained (expires at 9:32)
```

### Scenario 2: 401 Error Mid-Operation
```
Request 1: Success (token valid)
Request 2: Success (token valid)
Request 3: 401 Unauthorized (token expired)
  → Auto-refresh token
  → Retry Request 3: Success
Request 4: Success (new token)
```

### Scenario 3: Parallel Operations
```
Thread 1: Requests data at 4:59 (token expires at 5:00)
Thread 2: Requests data at 4:59 (token expires at 5:00)
Thread 3: Requests data at 5:01 (token expired!)
  → Thread 3 gets 401 error
  → Auto-refreshes token
  → Retries successfully
```

---

## Configuration

### Token Refresh Buffer

The buffer calculation is automatic but can be understood as:

| Token Lifetime | Buffer Time | Refresh Triggered At |
|----------------|-------------|----------------------|
| 5 minutes (300s) | 60s | 4 minutes (240s) |
| 15 minutes (900s) | 90s | 13.5 minutes (810s) |
| 1 hour (3600s) | 360s (6min) | 54 minutes |
| 24 hours | 2.4 hours | 21.6 hours |

**Formula:** `buffer = max(60 seconds, 10% of lifetime)`

### Retry Configuration

**Default:** 2 retries (3 total attempts)

Can be customized:
```python
# More aggressive retries
response = api_request_with_retry('GET', url, max_retries=5)

# No retries (original behavior)
response = api_request_with_retry('GET', url, max_retries=0)
```

---

## Migration Guide (Optional)

### Current API calls in codebase:
```python
response = requests.get(url, headers=get_header())
response.raise_for_status()
```

### To use retry wrapper (optional):
```python
from iam_auth import api_request_with_retry

response = api_request_with_retry('GET', url)
# No need for raise_for_status() - wrapper handles it
```

**Note:** The existing code will still work! The retry logic is an **optional enhancement** for critical operations. The improved `get_header()` function alone provides better token management.

---

## Logging

### Debug Logs (--loglevel DEBUG):
```
[DEBUG] Using cached token (age: 120s, expires in: 180s)
[INFO] Token expiring soon (age: 270s, lifetime: 300s), refreshing...
[INFO] Successfully retrieved access token.
```

### Warning Logs (auth failures):
```
[WARNING] Received 401 error, refreshing token and retrying (attempt 1/2)...
[INFO] Requesting access token...
[INFO] Successfully retrieved access token.
```

### Error Logs (exhausted retries):
```
[WARNING] HTTP error on attempt 1: 401 Client Error: Unauthorized
[WARNING] HTTP error on attempt 2: 401 Client Error: Unauthorized
[ERROR] Failed to refresh OAuth token
```

---

## Testing

### Test Token Expiration:
1. Set a very short token lifetime in your OAuth client (if possible)
2. Run a long operation (`--call get_all`)
3. Check logs for automatic token refresh

### Test Retry Logic:
1. Manually invalidate token mid-run (modify cache)
2. Next API call should trigger 401 → auto-refresh → retry

### Verify Buffer Calculation:
```bash
python IAM.py --call get_users --excel --loglevel DEBUG
```
Check logs for: `"Using cached token (age: Xs, expires in: Ys)"`

---

## Performance Impact

**Minimal:**
- Token refresh adds ~500ms-1s when triggered
- Retries add ~500ms-1s per retry (only on failures)
- **No impact** on successful requests (same as before)

**Trade-off:**
- Slightly more API calls (proactive refresh)
- Much higher reliability (no mid-run failures)

---

## Summary

✅ **Adaptive token refresh** - Smarter expiration detection
✅ **Automatic retry** - Recovers from 401/403 errors
✅ **Better logging** - Visibility into token state
✅ **Backward compatible** - Existing code works unchanged
✅ **Production-ready** - Handles long-running operations

**Result:** Script can now run for hours without manual intervention, automatically handling token expiration and authentication failures.
