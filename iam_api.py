import requests
import json
import inspect
from typing import Any, Dict, Optional, List, Union
from concurrent.futures import ThreadPoolExecutor, as_completed

from iam_auth import get_header
from iam_logging_utils import get_function_logger, setBegin

# --- In-memory Caches ---
_policy_cache: Dict[tuple, List[Dict[str, Any]]] = {}
_groups_cache: Dict[tuple, List[Dict[str, Any]]] = {}
_boundaries_cache: Dict[str, List[Dict[str, Any]]] = {}  # Cache boundaries by account UUID

# --- Utility Functions ---


def safe_json(response):
    """
    Safely parse a requests.Response object as JSON.

    Args:
        response (requests.Response): The HTTP response object to parse.

    Returns:
        dict: The parsed JSON object if successful, otherwise an empty dict.
    """
    try:
        return response.json()
    except Exception:
        return {}

def log_api_response(log, logDetails, label, data):
    """
    Log API response data at both info and debug/detail levels.

    Args:
        log (logging.Logger): Logger for general info.
        logDetails (logging.Logger): Logger for detailed/debug info.
        label (str): Description of the API call or data.
        data (Any): The data to log (usually dict or list).

    Returns:
        None
    """
    log.info(f"Successfully retrieved {label}.")
    if isinstance(data, (dict, list)):
        try:
            logDetails.info(json.dumps(data, indent=4))
        except Exception:
            logDetails.info(str(data))
    else:
        logDetails.info(str(data))

# --- API Functions ---

def get_environments_v1(uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve environments (v1) for a given account UUID.

    Args:
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: The environments data as a dictionary, or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)    
    try:
        url = f"https://api.dynatrace.com/env/v1/accounts/{uuid}/environments"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_environments_v1 is not a dict.")
            return None
        log_api_response(log, logDetails, "environments v1", data)
        return data
    except Exception as e:
        log.error(f"Error fetching environments v1: {e}")
        return None

def get_environments_v2(uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve environments (v2) for a given account UUID.

    Args:
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: The environments data as a dictionary, or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)    
    try:
        url = f"https://api.dynatrace.com/env/v2/accounts/{uuid}/environments"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_environments_v2 is not a dict.")
            return None
        log_api_response(log, logDetails, "environments v2", data)
        return data
    except Exception as e:
        log.error(f"Error fetching environments v2: {e}")
        return None

def get_bindings_account(uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve account-level policy bindings for a given account UUID.

    Args:
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: The account bindings data as a dictionary, or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)    
    try:
        url = f"https://api.dynatrace.com/iam/v1/repo/account/{uuid}/bindings"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_bindings_account is not a dict.")
            return None
        log_api_response(log, logDetails, "account bindings", data)
        return data
    except Exception as e:
        log.error(f"Error fetching account bindings: {e}")
        return None

def get_bindings_global(uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve global-level policy bindings.

    Args:
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: The global bindings data as a dictionary, or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)    
    try:
        url = "https://api.dynatrace.com/iam/v1/repo/global/global/bindings"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_bindings_global is not a dict.")
            return None
        log_api_response(log, logDetails, "global bindings", data)
        return data
    except Exception as e:
        log.error(f"Error fetching global bindings: {e}")
        return None

def _fetch_tenant_bindings(env: Dict[str, Any], uuid: str) -> Optional[Dict[str, Any]]:
    """
    Helper function to fetch bindings for a single tenant (for parallel processing).

    Args:
        env (Dict[str, Any]): Environment dictionary containing 'id' and 'name'.
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: Bindings result with TENANT and TENANTNAME added, or None on error.
    """
    log = get_function_logger("_main")
    tenant_id = env['id']
    tenant_name = env.get("name", "")
    log.info(f"Processing tenant: {tenant_id} ({tenant_name})")
    api_url = f"https://api.dynatrace.com/iam/v1/repo/environment/{tenant_id}/bindings"
    try:
        response = requests.get(api_url, headers=get_header())
        response.raise_for_status()
        result = safe_json(response)
        if result is None or not isinstance(result, dict):
            log.error(f"API response for tenant {tenant_id} is None or not a dict.")
            return None
        if "policyBindings" in result:
            for item in result["policyBindings"]:
                item["TENANT"] = tenant_id
                item["TENANTNAME"] = tenant_name
            log.info(f"Successfully retrieved bindings for tenant {tenant_id}.")
            return result
        else:
            log.warning(f"No 'policyBindings' found in bindings response for tenant {tenant_id}.")
            return None
    except requests.exceptions.RequestException as e:
        log.error(f"Error fetching bindings for tenant {tenant_id}: {e}")
        return None
    except json.JSONDecodeError:
        log.error(f"Failed to parse JSON output for tenant {tenant_id}.")
        return None


def get_bindings_tenant(tenant: str, uuid: str) -> List[Dict[str, Any]]:
    """
    Retrieve environment/tenant-level policy bindings for all or a specific tenant.
    Uses parallel processing for improved performance.

    Args:
        tenant (str): Tenant ID or name. If empty, retrieves all tenants.
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of binding dicts, one per tenant.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    try:
        responses = []
        api_response = get_environments_v2(uuid)
        if api_response is None or not isinstance(api_response, dict):
            log.error("API response for get_environments_v2 in get_bindings_tenant is None or not a dict.")
            return []

        # Filter environments based on tenant parameter
        envs_to_process = [
            env for env in api_response.get('data', [])
            if not tenant or tenant == env['id']
        ]

        if not envs_to_process:
            log.warning(f"No environments found matching tenant filter: {tenant}")
            return []

        # PERFORMANCE OPTIMIZATION: Process tenants in parallel
        max_workers = min(10, len(envs_to_process))
        log.info(f"Processing {len(envs_to_process)} tenants with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_env = {
                executor.submit(_fetch_tenant_bindings, env, uuid): env
                for env in envs_to_process
            }

            for future in as_completed(future_to_env):
                env = future_to_env[future]
                try:
                    result = future.result()
                    if result:
                        responses.append(result)
                        log.info(f"Completed processing tenant: {env.get('name')} ({env['id']})")
                except Exception as e:
                    log.error(f"Error processing tenant {env.get('name')} ({env['id']}): {e}")

        if not responses:
            log.warning("No tenant bindings retrieved.")
            return []
        log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
        log.info(f"Total tenant bindings found: {len(responses)}")
        log_api_response(log, logDetails, "all tenant bindings", responses)
        return responses
    except Exception as e:
        log.error(f"Error in get_bindings_tenant: {e}")
        return []

def get_users(uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve all users for a given account UUID.

    Args:
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: The users data as a dictionary, or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    try:
        url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/users"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_users is not a dict.")
            return None
        log_api_response(log, logDetails, "users", data)
        return data
    except Exception as e:
        log.error(f"Error fetching users: {e}")
        return None

def _fetch_user_groups(user_item: Dict[str, Any], uuid: str, owner_type: str) -> List[Dict[str, Any]]:
    """
    Helper function to fetch groups for a single user (for parallel processing).

    Args:
        user_item (Dict[str, Any]): User item containing email.
        uuid (str): Account UUID.
        owner_type (str): Owner type filter (e.g., SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of group dictionaries for this user.
    """
    log = get_function_logger("_main")
    user_email = user_item.get("email", "")
    data_list = []

    try:
        api_url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/users/{user_email}"
        response = requests.get(api_url, headers=get_header())
        response.raise_for_status()
        result = safe_json(response)
        if result is None or not isinstance(result, dict):
            log.error(f"API response for user {user_email} is None or not a dict.")
            return data_list

        for grp in result.get("groups", []):
            not_type = {"SAML": "LOCAL", "LOCAL": "SAML"}.get(owner_type, "")
            if not_type and grp.get("owner") == not_type:
                continue
            data_list.append({
                "email": user_item.get("email"),
                "uid": result.get("uid"),
                "emergencyContact": result.get("emergencyContact"),
                "userStatus": result.get("userStatus"),
                "groupName": grp.get("groupName"),
                "uuid": grp.get("uuid"),
                "owner": grp.get("owner"),
                "description": grp.get("description"),
                "hidden": grp.get("hidden"),
                "createdAt": grp.get("createdAt"),
                "updatedAt": grp.get("updatedAt"),
            })
        log.info(f"Retrieved {len(data_list)} groups for user {user_email}")
        return data_list
    except requests.exceptions.RequestException as e:
        log.error(f"Error fetching groups for user {user_email}: {e}")
        return data_list
    except json.JSONDecodeError:
        log.error(f"Failed to parse JSON output for user {user_email}.")
        return data_list


def get_user_groups(uuid: str, owner_type: str, arg_userEmail: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieves user groups for a specific user or all users.
    Filters by owner_type if provided. Uses parallel processing for improved performance.

    Args:
        uuid (str): Account UUID.
        owner_type (str): Owner type filter (e.g., SAML, LOCAL).
        arg_userEmail (Optional[str]): Specific user email to filter. If None, retrieves all users.

    Returns:
        List[Dict[str, Any]]: List of user group dictionaries.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    try:
        data_list = []
        api_response = get_users(uuid)
        if api_response is None or not isinstance(api_response, dict) or "items" not in api_response:
            log.warning("No users found in API response.")
            return data_list

        # Filter users based on arg_userEmail parameter
        users_to_process = [
            item for item in api_response["items"]
            if not arg_userEmail or arg_userEmail == item.get("email", "")
        ]

        if not users_to_process:
            log.warning(f"No users found matching filter: {arg_userEmail}")
            return data_list

        # PERFORMANCE OPTIMIZATION: Process users in parallel
        max_workers = min(10, len(users_to_process))
        log.info(f"Processing {len(users_to_process)} users with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_user = {
                executor.submit(_fetch_user_groups, user_item, uuid, owner_type): user_item
                for user_item in users_to_process
            }

            for future in as_completed(future_to_user):
                user_item = future_to_user[future]
                try:
                    user_groups = future.result()
                    data_list.extend(user_groups)
                    log.info(f"Completed processing user: {user_item.get('email')}")
                except Exception as e:
                    log.error(f"Error processing user {user_item.get('email')}: {e}")

        log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
        log.info(f"Total user groups found: {len(data_list)}")
        log_api_response(log, logDetails, "all user groups", data_list)
        return data_list
    except Exception as e:
        log.error(f"Error in get_user_groups: {e}")
        return []

def get_groups(uuid: str, owner_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieves groups for the given uuid and owner_type.
    Uses in-memory cache to avoid redundant API calls.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Owner type filter (e.g., SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of group dictionaries.
    """
    cache_key = (uuid, owner_type)
    if cache_key in _groups_cache:
        return _groups_cache[cache_key]

    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    try:
        url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/groups"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)
        if not isinstance(data, dict):
            log.error("API response for get_groups is not a dict.")
            return []
        groups = data.get("items", [])
        not_type = {"SAML": "LOCAL", "LOCAL": "SAML"}.get(owner_type, "")
        filtered_groups = []
        for item in groups:
            if not_type and item.get('owner') == not_type:
                continue
            filtered_groups.append(item)

        # PERFORMANCE OPTIMIZATION: Fetch user counts in parallel
        if filtered_groups:
            max_workers = min(10, len(filtered_groups))
            log.info(f"Fetching user counts for {len(filtered_groups)} groups with {max_workers} parallel workers...")

            # Helper function to fetch user count for a single group
            def _fetch_user_count(group):
                group_uuid = group["uuid"]
                try:
                    count = get_group_user_count(uuid, group_uuid)
                    return group_uuid, count
                except Exception as e:
                    log.error(f"Error fetching user count for group {group_uuid}: {e}")
                    return group_uuid, 0

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_group = {
                    executor.submit(_fetch_user_count, group): group
                    for group in filtered_groups
                }

                # Collect results
                user_counts = {}
                for future in as_completed(future_to_group):
                    try:
                        group_uuid, count = future.result()
                        user_counts[group_uuid] = count
                    except Exception as e:
                        log.error(f"Error processing user count future: {e}")

            # Add user counts to groups
            for group in filtered_groups:
                group["group_user_count"] = user_counts.get(group["uuid"], 0)

        log.info(f"Total groups after filtering: {len(filtered_groups)}")
        _groups_cache[cache_key] = filtered_groups
        return filtered_groups
    except Exception as e:
        log.error(f"Error fetching groups: {e}")
        return []

def _fetch_group_users(group: Dict[str, Any], uuid: str) -> List[Dict[str, Any]]:
    """
    Helper function to fetch users for a single group (for parallel processing).

    Args:
        group (Dict[str, Any]): Group dictionary containing uuid, name, and owner.
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of user dictionaries for this group.
    """
    log = get_function_logger("_main")
    group_uuid = group['uuid']
    group_name = group["name"]
    owner = group["owner"]
    data_list = []

    try:
        api_url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/groups/{group_uuid}/users"
        response = requests.get(api_url, headers=get_header())
        response.raise_for_status()
        result = safe_json(response)
        if result is None or not isinstance(result, dict):
            log.error(f"API response for group {group_uuid} is None or not a dict.")
            return data_list

        if "items" in result:
            for item in result["items"]:
                item["GROUPUUID"] = group_uuid
                item["GROUPNAME"] = group_name
                item["GROUPTYPE"] = owner
                data_list.append(item)
            log.info(f"Retrieved {len(result['items'])} users for group {group_name} ({group_uuid}).")
        else:
            log.warning(f"No users found for group {group_name} ({group_uuid}).")
        return data_list
    except requests.exceptions.RequestException as e:
        log.error(f"Error fetching users for group {group_name} ({group_uuid}): {e}")
        return data_list
    except json.JSONDecodeError:
        log.error(f"Failed to parse JSON output for group {group_name} ({group_uuid}).")
        return data_list


def get_group_users(uuid: str, owner_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieves all users for each group, filtered by TYPE if specified.
    Uses parallel processing for improved performance.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Owner type filter (e.g., SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of user dictionaries for each group.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    try:
        data_list = []
        group_list = get_groups(uuid, owner_type)
        if group_list is None or not isinstance(group_list, list):
            log.error("group_list is None or not a list in get_group_users.")
            return []

        # Filter groups based on owner_type
        groups_to_process = [
            group for group in group_list
            if not owner_type or owner_type == group['owner']
        ]

        if not groups_to_process:
            log.warning(f"No groups found matching owner_type filter: {owner_type}")
            return []

        # PERFORMANCE OPTIMIZATION: Process groups in parallel
        max_workers = min(10, len(groups_to_process))
        log.info(f"Processing {len(groups_to_process)} groups with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_group = {
                executor.submit(_fetch_group_users, group, uuid): group
                for group in groups_to_process
            }

            for future in as_completed(future_to_group):
                group = future_to_group[future]
                try:
                    group_users = future.result()
                    data_list.extend(group_users)
                    log.info(f"Completed processing group: {group.get('name')} ({group['uuid']})")
                except Exception as e:
                    log.error(f"Error processing group {group.get('name')} ({group['uuid']}): {e}")

        log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
        log.info(f"Total users retrieved across all groups: {len(data_list)}")
        log_api_response(log, logDetails, "all group users", data_list)
        return data_list
    except Exception as e:
        log.error(f"Error in get_group_users: {e}")
        return []

def get_group_policies(uuid: str, owner_type: Optional[str], groupuuid: Optional[str], group: Optional[str]) -> List[Dict[str, Any]]:
    """
    Retrieves all policies for each group, enriches with group user count and policy details.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Owner type filter (e.g., SAML, LOCAL).
        groupuuid (Optional[str]): Specific group UUID to filter.
        group (Optional[str]): Group name filter (unused in this function).

    Returns:
        List[Dict[str, Any]]: List of enriched policy dictionaries for the group(s).
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    policy_list = []
    group_list = get_groups(uuid, owner_type)
    for group_obj in group_list:
        # Filter by groupuuid and owner_type if provided
        if not groupuuid or groupuuid == group_obj['uuid']:
            if not owner_type or owner_type == group_obj['owner']:
                group_uuid = group_obj['uuid']
                group_name = group_obj["name"]
                group_type = group_obj["owner"]
                group_user_count = group_obj.get("group_user_count", 0)
                # Get policies for this group
                policies = get_policies_list(group_uuid, group_name, group_type, uuid)
                if policies:
                    for policy in policies:
                        policy["group_user_count"] = group_user_count
                        policy_list.append(policy)

    # Enrich each policy with name, description, and tags from get_policy
    for policy in policy_list:
        policy_uuid = policy.get("uuid")
        details = get_policy(policy_uuid, uuid)
        if details:
            detail = details[0]  # get_policy returns a list, take the first match
            policy["name"] = detail.get("name")
            policy["description"] = detail.get("description")
            policy["tags"] = detail.get("tags")

    log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
    log.info(f"Total group policies found: {len(policy_list)}")
    return policy_list

def _fetch_group_roles(group: Dict[str, Any], uuid: str) -> List[Dict[str, Any]]:
    """
    Helper function to fetch roles for a single group (for parallel processing).

    Args:
        group (Dict[str, Any]): Group dictionary containing uuid and name.
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of role dictionaries for this group.
    """
    log = get_function_logger("_main")
    group_uuid = group.get("uuid")
    group_name = group.get("name")
    role_list = []

    log.info(f"Processing group: {group_name} ({group_uuid})")
    api_url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/groups/{group_uuid}/permissions"
    try:
        response = requests.get(api_url, headers=get_header())
        response.raise_for_status()
        result = safe_json(response)
        group_base = {
            "group_uuid": group_uuid,
            "group_name": group_name,
            "description": result.get("name"),
            "group_type": result.get("owner")
        }
        if "permissions" in result and isinstance(result["permissions"], list):
            if result["permissions"]:
                for item in result["permissions"]:
                    merged = {**group_base, **item}
                    role_list.append(merged)
            else:
                role_list.append(group_base)
            log.info(f"Retrieved {len(result['permissions'])} roles for group {group_name} ({group_uuid}).")
        else:
            log.warning(f"No roles found for group {group_name} ({group_uuid}).")
            role_list.append(result)
        return role_list
    except requests.exceptions.RequestException as e:
        log.error(f"Error fetching roles for group {group_name} ({group_uuid}): {e}")
        return role_list
    except json.JSONDecodeError:
        log.error(f"Failed to parse JSON output for group {group_name} ({group_uuid}).")
        return role_list


def get_group_roles(uuid: str, owner_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieves roles for each group via API.
    Uses parallel processing for improved performance.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Owner type filter (e.g., SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of role dictionaries for each group.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    role_list = []
    try:
        group_list = get_groups(uuid, owner_type)
        if not group_list:
            log.warning("No groups found to process in get_group_roles.")
            return []

        # Filter groups based on owner_type
        groups_to_process = [
            group for group in group_list
            if not owner_type or owner_type == group.get('owner')
        ]

        if not groups_to_process:
            log.warning(f"No groups found matching owner_type filter: {owner_type}")
            return []

        # PERFORMANCE OPTIMIZATION: Process groups in parallel
        max_workers = min(10, len(groups_to_process))
        log.info(f"Processing {len(groups_to_process)} groups with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_group = {
                executor.submit(_fetch_group_roles, group, uuid): group
                for group in groups_to_process
            }

            for future in as_completed(future_to_group):
                group = future_to_group[future]
                try:
                    group_roles = future.result()
                    role_list.extend(group_roles)
                    log.info(f"Completed processing group: {group.get('name')} ({group.get('uuid')})")
                except Exception as e:
                    log.error(f"Error processing group {group.get('name')} ({group.get('uuid')}): {e}")

        log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
        log.info(f"Total group roles found: {len(role_list)}")
        log_api_response(log, logDetails, "all group roles", role_list)
        return role_list
    except Exception as e:
        log.error(f"Error in get_group_roles: {e}")
        return []

def get_group_user_count(uuid: str, group_uuid: str) -> int:
    """
    Retrieve the user count for a specific group.

    Args:
        uuid (str): Account UUID.
        group_uuid (str): Group UUID.

    Returns:
        int: The number of users in the group, or 0 on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    try:
        url = f"https://api.dynatrace.com/iam/v1/accounts/{uuid}/groups/{group_uuid}/users"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        result = safe_json(response)
        return result.get("count", 0)
    except Exception as e:
        log.error(f"Error fetching user count for group {group_uuid}: {e}")
        return 0

# -------------------------------
def get_policies_api(
    PolicyUUID: str,
    LevelType: str,
    LevelID: str,
    Categories: str,
    GroupUUID: str,
    GroupName: str,
    GroupType: str,
    uuid: str
) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Retrieves policies or policy bindings from Dynatrace IAM API.
    Handles different query types and response structures.

    Args:
        PolicyUUID (str): The policy UUID.
        LevelType (str): The level type (global, account, environment).
        LevelID (str): The level ID.
        Categories (str): Policy categories.
        GroupUUID (str): Group UUID.
        GroupName (str): Group name.
        GroupType (str): Group type.
        uuid (str): Account UUID.

    Returns:
        Union[List[Dict[str, Any]], Dict[str, Any]]: A list of policy dictionaries or a single policy dictionary.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)

    # Build query string based on provided arguments
    newResult = []
    if GroupUUID:
        Querystring = f"bindings/groups/{GroupUUID}"
    elif PolicyUUID:
        Querystring = f"policies/{PolicyUUID}"
    elif Categories:
        Querystring = f"policies?categories={Categories}"
    else:
        Querystring = "policies"

    api_url = f"https://api.dynatrace.com/iam/v1/repo/{LevelType}/{LevelID}/{Querystring}"
    logDetails.info(f"API URL: {api_url}")

    try:
        response = requests.get(api_url, headers=get_header())
        if response.status_code == 404:
            log.warning(f"Resource not found (404) for {LevelType}/{LevelID}/{Querystring}")
            return []
        response.raise_for_status()
        result = response.json()
        log.info(f"Successfully retrieved get_policies details for {LevelType}/{LevelID}/{Querystring}")
        logDetails.info(json.dumps(response.json(), indent=4))
        if not result:
            log.warning(f"No policies found in the response for {LevelType}/{LevelID}/{Querystring}")
            return []

        # Handle different response structures
        if "policyUuids" in result:
            for item in result["policyUuids"]:
                if item:
                    newResult.append({
                        "uuid": item,
                        "LevelType": LevelType,
                        "LevelID": LevelID,
                        "GroupUUID": GroupUUID,
                        "GroupName": GroupName,
                        "GroupType": GroupType,
                    })
            logDetails.info(json.dumps(newResult, indent=4))
            return newResult

        elif "policies" in result:
            for item in result["policies"]:
                item["LevelType"] = LevelType
                item["LevelID"] = LevelID
                item["GroupUUID"] = GroupUUID
                item["GroupName"] = GroupName
                item["GroupType"] = GroupType
            logDetails.info(json.dumps(result["policies"], indent=4))
            return result["policies"]

        # Single policy object
        for key in ["LevelType", "LevelID", "GroupUUID", "GroupName", "GroupType"]:
            result[key] = locals()[key]
        logDetails.info(json.dumps(result, indent=4))
        return result

    except requests.exceptions.RequestException as e:
        log.error(f"Error fetching policy details: {e}")
        return []
    
# -------------------------------
_policy_cache = {}
def get_policy(PolicyUUID: str, uuid: str) -> List[Dict[str, Any]]:
    """
    Retrieves a policy by UUID, searching global, account, and environment levels.
    Uses in-memory cache to avoid redundant API calls.

    Args:
        PolicyUUID (str): The policy UUID.
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of policy dictionaries found at any level.
    """
    cache_key = (PolicyUUID, uuid)
    if cache_key in _policy_cache:
        return _policy_cache[cache_key]

    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    policy_list = []
    # Try global level
    result = get_policies_api(PolicyUUID=PolicyUUID, LevelType="global", LevelID="global", Categories="", GroupUUID="", GroupName="", GroupType="", uuid=uuid)
    logDetails.info("Policy search (global): %s", json.dumps(result, indent=4))
    if isinstance(result, dict) and "uuid" in result:
        policy_list.append(result)
        log.info("Policy found at global level.")
        _policy_cache[cache_key] = policy_list
        return policy_list

    # Try account level
    result = get_policies_api(PolicyUUID, "account", uuid, "", "", "", "", uuid=uuid)
    logDetails.info("Policy search (account): %s", json.dumps(result, indent=4))
    if isinstance(result, dict) and "uuid" in result:
        policy_list.append(result)
        log.info("Policy found at account level.")
        _policy_cache[cache_key] = policy_list
        return policy_list

    # Try environment level
    api_response = get_environments_v2(uuid)
    for env in api_response.get('data', []):
        level_id = env['id']
        result = get_policies_api(PolicyUUID, "environment", level_id, "", "", "", "", uuid=uuid)
        logDetails.info("Policy search (environment: %s): %s", level_id, json.dumps(result, indent=4))
        if isinstance(result, dict) and "uuid" in result:
            policy_list.append(result)
            log.info(f"Policy found at environment level: {level_id}")
            break  # Stop after first found

    if policy_list:
        log.info(f"Successfully retrieved policy: {PolicyUUID}")
        logDetails.info("Successfully retrieved policy: %s %s", PolicyUUID, json.dumps(policy_list, indent=4))
    else:
        log.warning("Policy not found at any level for UUID: %s", PolicyUUID)

    _policy_cache[cache_key] = policy_list
    return policy_list

# -------------------------------
def get_policies_list(
    GroupUUID: str,
    GroupName: str,
    GroupType: str,
    uuid: str,
    categories: str = ""
) -> List[Dict[str, Any]]:
    """
    Retrieves all policies for global, account, and environment levels.

    Args:
        GroupUUID (str): Group UUID.
        GroupName (str): Group name.
        GroupType (str): Group type.
        uuid (str): Account UUID.
        categories (str, optional): Policy categories.

    Returns:
        List[Dict[str, Any]]: A combined list of policy dictionaries.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    policy_list = []

    # Helper to fetch and extend policy_list
    def fetch_and_extend(level_type, level_id):
        result = get_policies_api( "", level_type, level_id, categories, GroupUUID, GroupName, GroupType, uuid)
        if result:
            policy_list.extend(result)

    # Global level
    fetch_and_extend("global", "global")

    # Account level
    fetch_and_extend("account", uuid)

    # Environment level
    api_response = get_environments_v2(uuid)
    for env in api_response.get('data', []):
        fetch_and_extend("environment", env['id'])

    log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
    log.info(f"Total policies: {len(policy_list)}")
    # Only log the full JSON if needed, as it can be large
    logDetails.info(json.dumps(policy_list, indent=4))

    return policy_list

# -------------------------------
def get_policies_list_detailed(uuid: str) -> List[Dict[str, Any]]:
    """
    Retrieves all detailed policies with full configuration (statements) for global, account, and environment levels.

    Args:
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: A combined list of detailed policy dictionaries with statements.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    policy_list_basic = []

    # Helper to fetch and extend basic policy list for a given level
    def fetch_and_extend(level_type, level_id):
        result = get_policies_api( "", level_type, level_id, "DATA_ACCESS,DYNATRACE_ACCESS,CUSTOM", "", "", "", uuid)
        if result:
            policy_list_basic.extend(result)

    # Global level
    fetch_and_extend("global", "global")

    # Account level
    fetch_and_extend("account", uuid)

    # Environment level
    api_response = get_environments_v2(uuid)
    for env in api_response.get('data', []):
        fetch_and_extend("environment", env['id'])

    log.info(f"Found {len(policy_list_basic)} policies, now fetching full details...")

    # Now fetch full details (with statements) for each policy
    detailed_policies = []

    # Helper function to fetch detailed policy (for parallel processing)
    def _fetch_policy_detail(policy: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Fetch full details for a single policy."""
        policy_uuid = policy.get("uuid")
        try:
            details = get_policy(policy_uuid, uuid)
            if details and len(details) > 0:
                # get_policy returns a list, take the first match
                detailed_policy = details[0]
                # Add level information from the basic policy
                detailed_policy["LevelType"] = policy.get("LevelType")
                detailed_policy["LevelID"] = policy.get("LevelID")
                return detailed_policy
            else:
                log.warning(f"No details found for policy UUID: {policy_uuid}")
                return None
        except Exception as e:
            log.error(f"Error fetching details for policy {policy_uuid}: {e}")
            return None

    # PERFORMANCE OPTIMIZATION: Fetch policy details in parallel
    if len(policy_list_basic) > 5:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        max_workers = min(10, len(policy_list_basic))
        log.info(f"Fetching full details for {len(policy_list_basic)} policies with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_policy = {
                executor.submit(_fetch_policy_detail, policy): policy
                for policy in policy_list_basic
            }

            for future in as_completed(future_to_policy):
                policy = future_to_policy[future]
                try:
                    detailed = future.result()
                    if detailed:
                        detailed_policies.append(detailed)
                except Exception as e:
                    log.error(f"Error processing policy {policy.get('uuid')}: {e}")
    else:
        # For small policy lists, process sequentially
        for policy in policy_list_basic:
            detailed = _fetch_policy_detail(policy)
            if detailed:
                detailed_policies.append(detailed)

    log.info(f"Successfully retrieved {len(detailed_policies)} detailed policies with full configuration.")

    # Remove unwanted fields that were added by get_policies_api but aren't relevant for detailed policy view
    fields_to_remove = ['GroupUUID', 'GroupName', 'GroupType']
    for policy in detailed_policies:
        for field in fields_to_remove:
            policy.pop(field, None)

    logDetails.info(json.dumps(detailed_policies, indent=4))

    return detailed_policies

# -------------------------------
# Boundary Functions
# -------------------------------

def get_boundaries(uuid: str) -> List[Dict[str, Any]]:
    """
    Retrieve all policy boundaries for a given account UUID.
    Uses global cache to avoid redundant API calls.

    Args:
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of boundary dictionaries.
    """
    global _boundaries_cache

    # Check cache first
    if uuid in _boundaries_cache:
        log = get_function_logger("_main")
        log.info(f"Returning {len(_boundaries_cache[uuid])} cached boundaries for account {uuid}")
        return _boundaries_cache[uuid]

    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)

    try:
        all_boundaries = []
        page = 1
        size = 100

        while True:
            url = f"https://api.dynatrace.com/iam/v1/repo/account/{uuid}/boundaries"
            params = {"page": page, "size": size}

            log.info(f"Fetching boundaries page {page}...")
            logDetails.info(f"Request URL: {url}")
            logDetails.info(f"Request params: {params}")

            response = requests.get(url, headers=get_header(), params=params)

            log.info(f"Response status code: {response.status_code}")
            logDetails.info(f"Response headers: {dict(response.headers)}")

            response.raise_for_status()
            data = safe_json(response)

            # Log the raw response structure for debugging
            logDetails.info(f"Response data type: {type(data)}")
            if isinstance(data, dict):
                logDetails.info(f"Response keys: {list(data.keys())}")
                logDetails.info(f"Full response: {json.dumps(data, indent=2)}")

            if not isinstance(data, dict):
                log.error("API response for get_boundaries is not a dict.")
                logDetails.error(f"Unexpected response type: {type(data)}")
                return all_boundaries

            # Try multiple possible field names
            boundaries = data.get("content", data.get("boundaries", data.get("items", data.get("data", []))))

            if not boundaries:
                log.info(f"No boundaries found on page {page}.")
                logDetails.info(f"Available keys in response: {list(data.keys())}")
                if page == 1:
                    # On first page, log more details
                    log.info(f"Response contains {len(data)} top-level keys: {list(data.keys())}")
                break

            all_boundaries.extend(boundaries)
            log_api_response(log, logDetails, f"boundaries page {page}", boundaries)

            # Check if there are more pages
            total_count = data.get("count", data.get("totalCount", 0))
            log.info(f"Retrieved {len(all_boundaries)} of {total_count} total boundaries")

            if len(all_boundaries) >= total_count:
                break

            page += 1

        log.info(f"Successfully retrieved {len(all_boundaries)} total boundaries.")
        if len(all_boundaries) == 0:
            log.info("No boundaries are configured in this account (this is normal - boundaries are optional)")

        # Cache the results for future use
        _boundaries_cache[uuid] = all_boundaries
        log.info(f"Cached {len(all_boundaries)} boundaries for account {uuid}")

        return all_boundaries

    except Exception as e:
        log.error(f"Error fetching boundaries: {e}")
        logDetails.exception("Full exception details:")
        # Don't cache errors - return empty list
        return []

def get_boundary_details(uuid: str, boundary_uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve detailed information about a specific policy boundary.

    Args:
        uuid (str): Account UUID.
        boundary_uuid (str): Policy boundary UUID.

    Returns:
        Optional[Dict[str, Any]]: Boundary details or None on error.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)

    try:
        url = f"https://api.dynatrace.com/iam/v1/repo/account/{uuid}/boundaries/{boundary_uuid}"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)

        if not isinstance(data, dict):
            log.error(f"API response for boundary {boundary_uuid} is not a dict.")
            return None

        log_api_response(log, logDetails, f"boundary {boundary_uuid}", data)
        return data

    except Exception as e:
        log.error(f"Error fetching boundary {boundary_uuid}: {e}")
        return None

def get_group_policy_boundaries(uuid: str, owner_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieve Group -> Policy -> Boundary mappings by analyzing policy bindings.

    This function gets bindings directly for each group at all levels and extracts
    policy and boundary information from those bindings.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Owner type filter (e.g., SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of mappings with group, policy, and boundary information.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)

    try:
        mappings = []

        # Get all groups
        groups = get_groups(uuid, owner_type)
        log.info(f"Processing {len(groups)} groups for boundary mappings")
        logDetails.info(f"Total groups to process: {len(groups)}")

        # PERFORMANCE OPTIMIZATION: Fetch environments once before the loop
        levels_to_check = [
            ("global", "global"),
            ("account", uuid),
        ]

        # Add all environments
        try:
            env_response = get_environments_v2(uuid)
            if env_response and 'data' in env_response:
                for env in env_response['data']:
                    levels_to_check.append(("environment", env['id']))
                log.info(f"Will check {len(levels_to_check)} levels (global, account, {len(env_response['data'])} environments)")
        except Exception as e:
            log.error(f"Error getting environments: {e}")

        # PERFORMANCE OPTIMIZATION: Process groups in parallel using ThreadPoolExecutor
        # Use max 10 workers to avoid overwhelming the API while still getting significant speedup
        max_workers = min(10, len(groups))
        log.info(f"Processing groups with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all group processing tasks
            future_to_group = {
                executor.submit(_process_group_bindings, group, levels_to_check, uuid): group
                for group in groups
            }

            # Collect results as they complete
            for future in as_completed(future_to_group):
                group = future_to_group[future]
                try:
                    group_mappings = future.result()
                    mappings.extend(group_mappings)
                    log.info(f"Completed processing group: {group.get('name')} ({len(group_mappings)} mappings)")
                except Exception as e:
                    log.error(f"Error processing group {group.get('name')}: {e}")

        log.info(f"Successfully retrieved {len(mappings)} group-policy-boundary mappings.")
        logDetails.info(f"Mappings summary: {len([m for m in mappings if m['boundary_count'] > 0])} with boundaries, {len([m for m in mappings if m['boundary_count'] == 0])} without")
        return mappings

    except Exception as e:
        log.error(f"Error in get_group_policy_boundaries: {e}")
        logDetails.exception("Full exception:")
        return []

def get_binding_details(level_type: str, level_id: str, group_uuid: str, uuid: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve detailed policy binding information for a specific group at a specific level.
    This includes boundary information.

    Args:
        level_type (str): Level type (global, account, environment).
        level_id (str): Level ID.
        group_uuid (str): Group UUID.
        uuid (str): Account UUID.

    Returns:
        Optional[Dict[str, Any]]: Binding details including boundaries, or None on error.
    """
    log = get_function_logger("_main")

    try:
        # Use the bindings endpoint with groupUuid query parameter to get full binding details including boundaries
        url = f"https://api.dynatrace.com/iam/v1/repo/{level_type}/{level_id}/bindings?groupUuid={group_uuid}"
        response = requests.get(url, headers=get_header())
        response.raise_for_status()
        data = safe_json(response)

        if not isinstance(data, dict):
            log.error(f"API response for binding details is not a dict.")
            return None

        return data

    except Exception as e:
        log.debug(f"Error or no bindings for group {group_uuid} at {level_type}/{level_id}: {e}")
        return None


def _process_group_bindings(group: Dict[str, Any], levels_to_check: List[tuple], uuid: str) -> List[Dict[str, Any]]:
    """
    Helper function to process bindings for a single group across all levels.
    Designed to be called in parallel via ThreadPoolExecutor.

    Args:
        group (Dict[str, Any]): Group dictionary with uuid, name, owner.
        levels_to_check (List[tuple]): List of (level_type, level_id) tuples.
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of mappings for this group.
    """
    log = get_function_logger("_main")
    logDetails = get_function_logger("get_group_policy_boundaries")

    group_uuid = group.get('uuid')
    group_name = group.get('name')
    group_owner = group.get('owner')
    mappings = []

    logDetails.info(f"=" * 60)
    logDetails.info(f"Group: {group_name} ({group_uuid}) - Owner: {group_owner}")

    # Check each level for bindings
    for level_type, level_id in levels_to_check:
        try:
            logDetails.info(f"Checking {level_type} level (ID: {level_id})...")

            # Get binding details directly
            binding = get_binding_details(level_type, level_id, group_uuid, uuid)

            if not binding:
                logDetails.info(f"  No bindings found at {level_type}/{level_id}")
                continue

            logDetails.info(f"  Binding retrieved! Keys: {list(binding.keys())}")

            # Extract policy bindings
            policy_bindings = binding.get('policyBindings', [])
            logDetails.info(f"  Found {len(policy_bindings)} total policy binding(s) at this level")

            # Filter for bindings that include our group UUID
            # Each policyBinding has a 'groups' array - we need to check if our group is in it
            group_policy_bindings = [pb for pb in policy_bindings if group_uuid in pb.get('groups', [])]
            logDetails.info(f"  Found {len(group_policy_bindings)} policy binding(s) for this group")

            # Process each policy binding for this group
            for pb in group_policy_bindings:
                policy_uuid = pb.get('policyUuid')
                boundaries = pb.get('boundaries', [])

                logDetails.info(f"    Policy: {policy_uuid}, Boundaries: {len(boundaries)}")
                if boundaries:
                    logDetails.info(f"    Boundary UUIDs: {boundaries}")

                # Create mapping entry (even if no boundaries, to show all policy assignments)
                mapping = {
                    'group_uuid': group_uuid,
                    'group_name': group_name,
                    'group_owner': group_owner,
                    'policy_uuid': policy_uuid,
                    'level_type': level_type,
                    'level_id': level_id,
                    'boundary_count': len(boundaries),
                    'boundaries': boundaries
                }
                mappings.append(mapping)

                if boundaries:
                    log.info(f"  Group {group_name}: Found policy {policy_uuid} with {len(boundaries)} boundary/ies at {level_type} level")

        except Exception as e:
            log.error(f"Error processing {level_type} bindings for group {group_uuid}: {e}")
            logDetails.exception("Full exception:")

    return mappings

