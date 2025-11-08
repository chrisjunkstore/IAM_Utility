import os
import time
import json
import requests
import inspect
from urllib.parse import urlencode
from typing import Optional, Dict, Any

from iam_logging_utils import get_function_logger, setBegin
from iam_config import get_env_var

# Token cache to avoid unnecessary requests
_token_cache: Dict[str, Any] = {"headers": None, "fetched_at": 0.0, "expires_in": 300}

def get_header(force_refresh: bool = False) -> Optional[Dict[str, str]]:
    """
    Retrieves an OAuth2 access token and returns headers for API requests.
    Caches the token and refreshes it every 5 minutes or if force_refresh is True.
    Returns None on error.

    Args:
        force_refresh (bool): If True, forces a token refresh.

    Returns:
        Optional[Dict[str, str]]: Headers including the Authorization token, or None on error.
    """
    global _token_cache
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)

    uuid = get_env_var("DT_UUID")
    client_id = get_env_var("DT_CLIENT_ID")
    client_secret = get_env_var("DT_CLIENT_SECRET")

    # Validate required environment variables
    missing_vars = []
    if not uuid:
        missing_vars.append("DT_UUID")
    if not client_id:
        missing_vars.append("DT_CLIENT_ID")
    if not client_secret:
        missing_vars.append("DT_CLIENT_SECRET")
    if missing_vars:
        log.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        return None

    # Read-only scopes for auditing and reporting
    scope = (
        "account-idm-read iam:users:read iam:groups:read "
        "account-env-read iam-policies-management iam:policies:read "
        "iam:bindings:read iam:boundaries:read iam:effective-permissions:read "
        "iam:service-users:use iam:limits:read"
    )

    now = time.time()
    # Check if token is still valid
    # Use a conservative buffer: refresh if less than 10% of token lifetime remains OR less than 60s
    # This prevents race conditions where token expires during a long-running operation
    if not force_refresh and _token_cache["headers"] is not None:
        time_elapsed = now - _token_cache["fetched_at"]
        expires_in = _token_cache["expires_in"]
        buffer_time = max(60, expires_in * 0.1)  # 10% of lifetime or 60s, whichever is larger

        if time_elapsed < (expires_in - buffer_time):
            log.debug(f"Using cached token (age: {int(time_elapsed)}s, expires in: {int(expires_in - time_elapsed)}s)")
            return _token_cache["headers"]
        else:
            log.info(f"Token expiring soon (age: {int(time_elapsed)}s, lifetime: {expires_in}s), refreshing...")

    # Prepare OAuth2 token request
    token_url = "https://sso.dynatrace.com/sso/oauth2/token"
    body = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": scope,
        "resource": f"urn:dtaccount:{uuid}"
    }
    try:
        encoded_body = urlencode(body)
        log.info("Requesting access token...")
        response = requests.post(
            token_url,
            data=encoded_body,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        response.raise_for_status()
        token_data = response.json()

        access_token = token_data.get("access_token")
        expires_in = int(token_data.get("expires_in", 300))  # Use API expiry if available

        if not access_token:
            log.error(f"Access token not found in response: {token_data}")
            return None

        # Log granted scopes for debugging
        granted_scopes = token_data.get("scope", "")
        log.info(f"Token granted with scopes: {granted_scopes}")

        # Optionally print the token for debugging (controlled by env var)
        if os.environ.get("DT_VIEW_TOKEN", "0").lower() in ("1", "true", "yes"):
            print(f"Access Token: {access_token}")
            print(f"BODY: {body}")
            print(f"Granted Scopes: {granted_scopes}")
        log.info("Successfully retrieved access token.")

        # Update cache with new token and metadata
        _token_cache["headers"] = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json"
        }
        _token_cache["fetched_at"] = now
        _token_cache["expires_in"] = expires_in

        return _token_cache["headers"]

    except requests.exceptions.RequestException as e:
        log.error(f"HTTP error while requesting access token: {e}")
        return None
    except json.JSONDecodeError:
        log.error("Failed to parse JSON response for access token.")
        return None
    except Exception as e:
        log.error(f"Unexpected error while retrieving access token: {e}")
        return None

def clear_token_cache():
    """
    Clears the cached OAuth token. Useful for testing or forced refresh.
    """
    global _token_cache
    _token_cache = {"headers": None, "fetched_at": 0.0, "expires_in": 300}


def api_request_with_retry(
    method: str,
    url: str,
    max_retries: int = 2,
    **kwargs
) -> requests.Response:
    """
    Makes an API request with automatic retry on authentication failures.

    Automatically refreshes OAuth token and retries on 401/403 errors.
    This handles cases where the token expires mid-execution.

    Args:
        method (str): HTTP method (GET, POST, etc.)
        url (str): Request URL
        max_retries (int): Maximum number of retry attempts (default: 2)
        **kwargs: Additional arguments to pass to requests (params, data, etc.)

    Returns:
        requests.Response: The HTTP response object

    Raises:
        requests.exceptions.HTTPError: If request fails after all retries
    """
    log = get_function_logger("_main")

    # Ensure headers are in kwargs
    if 'headers' not in kwargs:
        kwargs['headers'] = get_header()

    for attempt in range(max_retries + 1):
        try:
            response = requests.request(method, url, **kwargs)

            # Check for auth errors
            if response.status_code in (401, 403) and attempt < max_retries:
                log.warning(f"Received {response.status_code} error, refreshing token and retrying (attempt {attempt + 1}/{max_retries})...")

                # Force refresh the token
                new_headers = get_header(force_refresh=True)
                if new_headers:
                    kwargs['headers'] = new_headers
                    continue  # Retry with new token
                else:
                    log.error("Failed to refresh OAuth token")
                    response.raise_for_status()  # Raise the original error

            # If not an auth error, or we're out of retries, return/raise
            response.raise_for_status()
            return response

        except requests.exceptions.HTTPError as e:
            # If it's the last attempt, raise the error
            if attempt >= max_retries:
                raise
            # Otherwise, log and continue to retry
            log.warning(f"HTTP error on attempt {attempt + 1}: {e}")

    # Should never reach here, but just in case
    raise requests.exceptions.HTTPError(f"Failed after {max_retries + 1} attempts")
