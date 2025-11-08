import os
import pandas as pd
from typing import Any, Dict, List, Optional, Union
import inspect
import json
import re

from iam_api import (
    get_policy, get_groups, get_policies_list, get_bindings_tenant, get_environments_v2,
    get_environments_v1, get_bindings_global, get_bindings_account, get_users,
    get_user_groups, get_group_users, get_group_roles, get_policies_list_detailed,
    get_group_user_count, get_policies_api, get_group_policies, get_boundaries,
    get_group_policy_boundaries
)
from iam_logging_utils import get_function_logger, setBegin, get_log_dir
from iam_config import get_env_var


def sanitize_dataframe_for_excel(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sanitize DataFrame for Excel export by converting all list/dict columns to strings.
    Excel cannot serialize Python lists or dictionaries directly.

    Args:
        df (pd.DataFrame): Input DataFrame.

    Returns:
        pd.DataFrame: Sanitized DataFrame with all complex types converted to strings.
    """
    if df.empty:
        return df

    df_copy = df.copy()
    for col in df_copy.columns:
        # Check if any value in the column is a list or dict
        sample_values = df_copy[col].dropna().head(10)
        if len(sample_values) > 0:
            if any(isinstance(val, (list, dict)) for val in sample_values):
                # Convert lists/dicts to JSON strings
                df_copy[col] = df_copy[col].apply(
                    lambda x: json.dumps(x) if isinstance(x, (list, dict)) else x
                )
    return df_copy

def get_policies_permissions_list(
    GroupUUID: str,
    GroupName: str,
    GroupType: str,
    uuid: str
) -> List[Dict[str, Any]]:
    """
    Retrieves all policies permissions for global, account, and environment levels.
    Returns a normalized list of policy permissions.

    Args:
        GroupUUID (str): Group UUID.
        GroupName (str): Group name.
        GroupType (str): Group type (e.g., SAML, LOCAL).
        uuid (str): Account UUID.

    Returns:
        List[Dict[str, Any]]: List of normalized policy permissions.
    """
    log = get_function_logger("_main")
    setBegin(inspect.currentframe().f_code.co_name)
    logDetails = get_function_logger(inspect.currentframe().f_code.co_name)
    policy_list = get_policies_list(GroupUUID, GroupName, GroupType, uuid)
    policy_permission_list = []
    policy_list_flattened = []

    # Helper function to process a single policy (for parallel processing)
    def _process_policy(policy: Dict[str, Any]) -> tuple:
        """Process a single policy and return its permissions data."""
        policy_uuid = policy.get("uuid")
        local_permissions = []
        local_flattened = []

        try:
            details = get_policy(policy_uuid, uuid)
            if not details:
                log.warning(f"No details found for policy UUID: {policy_uuid}")
                return local_permissions, local_flattened

            detail = details[0]  # get_policy returns a list, take the first match
            if "statements" in detail:
                local_permissions.extend(detail['statements'])
                policy_info = {k: v for k, v in detail.items() if k != "statements"}
                for statement in detail.get("statements", []):
                    statement_info = {k: v for k, v in statement.items() if k != "permissions"}
                    for permission in statement.get("permissions", []):
                        row = {**policy_info, **statement_info, "permission": permission}
                        local_flattened.append({k: row[k] for k in ["uuid", "name", "description", "effect", "permission"] if k in row})
        except Exception as e:
            log.error(f"Error processing policy {policy_uuid}: {e}")

        return local_permissions, local_flattened

    # PERFORMANCE OPTIMIZATION: Process policies in parallel
    if len(policy_list) > 5:  # Only parallelize if we have more than 5 policies
        from concurrent.futures import ThreadPoolExecutor, as_completed
        max_workers = min(10, len(policy_list))
        log.info(f"Processing {len(policy_list)} policies with {max_workers} parallel workers...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_policy = {
                executor.submit(_process_policy, policy): policy
                for policy in policy_list
            }

            for future in as_completed(future_to_policy):
                policy = future_to_policy[future]
                try:
                    permissions, flattened = future.result()
                    policy_permission_list.extend(permissions)
                    policy_list_flattened.extend(flattened)
                except Exception as e:
                    log.error(f"Error processing policy {policy.get('uuid')}: {e}")
    else:
        # For small policy lists, process sequentially
        for policy in policy_list:
            permissions, flattened = _process_policy(policy)
            policy_permission_list.extend(permissions)
            policy_list_flattened.extend(flattened)

    if not policy_permission_list:
        log.warning("No policy permissions found.")
        return []

    df_policy_permission_list = pd.DataFrame(policy_permission_list)
    if df_policy_permission_list.empty or "permissions" not in df_policy_permission_list.columns:
        log.warning("No permissions to normalize.")
        return []

    # Normalize and pivot permissions for reporting
    df_permissions_normalized = df_policy_permission_list.explode("permissions")
    df_permissions_normalized = df_permissions_normalized.sort_values(by=["effect", "permissions"], ascending=[True, True])[["effect", "permissions"]]
    df_permissions = df_permissions_normalized.groupby(["effect", "permissions"], as_index=False).first()

    def clean_column_name(col):
        """Cleans column names for DataFrame compatibility."""
        col = col.strip()
        col = re.sub(r"[^\w]+", "_", col)
        col = re.sub(r"__+", "_", col)
        return col.lower()

    # Add effect columns for each policy
    for policy in policy_list_flattened:
        colName = clean_column_name(policy["name"])
        logDetails.info(f"{colName}  {policy['effect']}  {policy['permission']}")
        df_permissions.loc[
            (df_permissions["effect"] == policy["effect"]) & (df_permissions["permissions"] == policy["permission"]),
            colName
        ] = policy["effect"]

    df_permissions = df_permissions.fillna("")
    df_permissions = df_permissions.rename(columns={"effect": "Effect", "permissions": "Permissions"})
    df_permissions = df_permissions[["Effect", "Permissions"] + [col for col in df_permissions.columns if col not in ["Effect", "Permissions"]]]
    df_permissions = df_permissions.reset_index(drop=True)
    df_permissions = df_permissions.applymap(lambda x: x.strip() if isinstance(x, str) else x)
    dict_list = df_permissions.replace(r'^\s*$', None, regex=True).to_dict(orient="records")

    log.info(f"Successfully retrieved {inspect.currentframe().f_code.co_name}.")
    logDetails.info(json.dumps(dict_list, indent=4))

    return dict_list

def get_dataframe(
    function_name: str,
    json_data: Union[Dict[str, Any], List[Any]],
    uuid: Optional[str] = None,
    owner_type: Optional[str] = None
) -> pd.DataFrame:
    """
    Returns a pandas DataFrame based on the function name and JSON data.
    Handles flattening and normalization for various API responses.

    Args:
        function_name (str): Name of the function or API call.
        json_data (Union[Dict, List]): The JSON data to convert.
        uuid (Optional[str]): Account UUID for context.
        owner_type (Optional[str]): Owner type for context.

    Returns:
        pd.DataFrame: The resulting DataFrame, or empty DataFrame on error.
    """
    log = get_function_logger("_main")
    try:
        if json_data is None:
            log.warning("No data provided to  get_dataframe.")
            return pd.DataFrame()

        # Users
        if function_name == "get_users":
            try:
                df = pd.json_normalize(json_data["items"])
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_users.")
                    return df
                return df.sort_values(by="email", ascending=True)
            except Exception as e:
                log.error(f"Error processing get_users DataFrame: {e}")
                return pd.DataFrame()

        # Groups
        if function_name == "get_groups":
            try:
                df = pd.json_normalize(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_groups.")
                    return df
                return df.sort_values(
                    by=["owner", "name"], ascending=[False, True]
                )[
                    ["owner", "name", "uuid", "description", "group_user_count", "hidden", "createdAt", "updatedAt", "federatedAttributeValues"]
                ]
            except Exception as e:
                log.error(f"Error processing get_groups DataFrame: {e}")
                return pd.DataFrame()

        # User Groups
        if function_name == "get_user_groups":
            try:
                df = pd.json_normalize(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_user_groups.")
                    return df
                return df.sort_values(by=["email", "groupName"], ascending=True)
            except Exception as e:
                log.error(f"Error processing get_user_groups DataFrame: {e}")
                return pd.DataFrame()

        # Environments v1
        if function_name == "get_environments_v1":
            try:
                df_main = pd.DataFrame([json_data])
                df_bindings = df_main.explode("managementZoneResources")
                df_result = pd.json_normalize(df_bindings["managementZoneResources"])
                if df_result.empty:
                    log.warning("Resulting DataFrame is empty in get_environments_v1.")
                return df_result
            except Exception as e:
                log.error(f"pandas error in get_environments_v1: {e}")
                return pd.DataFrame()

        # Environments v2
        if function_name == "get_environments_v2":
            try:
                df_main = pd.DataFrame([json_data])
                df_bindings = df_main.explode("data")
                df_result = pd.json_normalize(df_bindings["data"])
                if df_result.empty:
                    log.warning("Resulting DataFrame is empty in get_environments_v2.")
                return df_result
            except Exception as e:
                log.error(f"pandas error in get_environments_v2: {e}")
                return pd.DataFrame()

        # Bindings Tenant
        if function_name == "get_bindings_tenant":
            try:
                df_main = pd.DataFrame([json_data])
                if "policyBindings" not in df_main.columns:
                    return df_main
                df_bindings = df_main.explode("policyBindings")
                for col in ["policy.name", "policy.description", "group.name", "group.description", "group.type", "group.user_count"]:
                    df_bindings[col] = None
                df_bindings_normalized = pd.json_normalize(df_bindings["policyBindings"])
                if df_bindings_normalized.empty:
                    log.warning("df_bindings_normalized is empty in get_bindings_tenant.")
                    return df_bindings_normalized
                if "groups" in df_bindings_normalized.columns:
                    df_bindings_normalized = df_bindings_normalized.explode("groups")
                drop_cols = [
                    "parameters.oauthScopes", "parameters.userId", "parameters.endDate",
                    "metadata.id", "metadata.createdBy", "metadata.requestId", "metadata.iam-deleteAfter"
                ]
                df_bindings_normalized = df_bindings_normalized.drop(
                    columns=[col for col in drop_cols if col in df_bindings_normalized.columns],
                    errors="ignore"
                )
                # --- Pre-cache all policies and groups to avoid redundant API calls ---
                policy_cache: Dict[str, Any] = {}
                groups_cache: Dict[str, Any] = {}

                # Pre-fetch all groups
                all_groups = get_groups(uuid, owner_type)
                for group in all_groups:
                    groups_cache[group["uuid"]] = group

                # Pre-fetch all unique policies needed for this bindings set
                unique_policy_uuids = df_bindings_normalized["policyUuid"].dropna().unique()
                log.info(f"Pre-fetching {len(unique_policy_uuids)} unique policies for bindings enrichment...")

                # PERFORMANCE OPTIMIZATION: Fetch policies in parallel
                from concurrent.futures import ThreadPoolExecutor, as_completed

                def _fetch_policy_for_cache(policy_uuid: str) -> tuple:
                    """Fetch a single policy for caching."""
                    try:
                        result = get_policy(policy_uuid, uuid)
                        return policy_uuid, result
                    except Exception as e:
                        log.error(f"Error fetching policy {policy_uuid}: {e}")
                        return policy_uuid, None

                if len(unique_policy_uuids) > 5:
                    max_workers = min(10, len(unique_policy_uuids))
                    log.info(f"Fetching policies with {max_workers} parallel workers...")

                    with ThreadPoolExecutor(max_workers=max_workers) as executor:
                        future_to_uuid = {
                            executor.submit(_fetch_policy_for_cache, policy_uuid): policy_uuid
                            for policy_uuid in unique_policy_uuids
                        }

                        for future in as_completed(future_to_uuid):
                            policy_uuid = future_to_uuid[future]
                            try:
                                fetched_uuid, result = future.result()
                                if result:
                                    policy_cache[fetched_uuid] = result
                            except Exception as e:
                                log.error(f"Error processing policy {policy_uuid}: {e}")
                else:
                    # Sequential for small policy sets
                    for policy_uuid in unique_policy_uuids:
                        _, result = _fetch_policy_for_cache(policy_uuid)
                        if result:
                            policy_cache[policy_uuid] = result

                log.info(f"Cached {len(policy_cache)} policies for enrichment")

                # Now enrich the DataFrame using the pre-populated cache (fast)
                for idx, row in df_bindings_normalized.iterrows():
                    PolicyUUID = row.get("policyUuid")
                    if not PolicyUUID:
                        log.warning(f"Missing policyUuid in row {idx}")
                        continue
                    # Policy enrichment from cache
                    try:
                        result = policy_cache.get(PolicyUUID)
                        if result:
                            for item in result:
                                df_bindings_normalized.at[idx, "policy.name"] = item.get("name")
                                df_bindings_normalized.at[idx, "policy.description"] = item.get("description")
                    except Exception as e:
                        log.error(f"Error enriching policy info for row {idx}: {e}")
                    # Groups enrichment from cache
                    try:
                        group_uuid = row.get("groups")
                        group_item = groups_cache.get(group_uuid)
                        if group_item:
                            df_bindings_normalized.at[idx, "group.name"] = group_item.get("name")
                            df_bindings_normalized.at[idx, "group.description"] = group_item.get("description")
                            df_bindings_normalized.at[idx, "group.type"] = group_item.get("owner")
                            df_bindings_normalized.at[idx, "group.user_count"] = group_item.get("group_user_count")
                    except Exception as e:
                        log.error(f"Error enriching group info for row {idx}: {e}")
                df_bindings_normalized["levelType"] = json_data.get("levelType")
                df_bindings_normalized["levelId"] = json_data.get("levelId")
                new_order = [
                    "policyUuid", "policy.name", "policy.description", "groups", "group.type",
                    "group.name", "group.description", "group.user_count", "levelType", "levelId"
                ]
                missing_cols = [col for col in new_order if col not in df_bindings_normalized.columns]
                for col in missing_cols:
                    df_bindings_normalized[col] = None
                if df_bindings_normalized.empty:
                    log.warning("df_bindings_normalized is empty after enrichment in get_bindings_tenant.")
                    return df_bindings_normalized
                return df_bindings_normalized[new_order]
            except Exception as e:
                log.error(f"Error processing get_bindings_tenant DataFrame: {e}")
                return pd.DataFrame()

        # Bindings Global
        if function_name == "get_bindings_global":
            try:
                df_main = pd.DataFrame([json_data])
                if "policyBindings" not in df_main.columns:
                    return df_main
                df_bindings = df_main.explode("policyBindings")
                df_bindings_normalized = pd.json_normalize(df_bindings["policyBindings"])
                if df_bindings_normalized.empty:
                    log.warning("df_bindings_normalized is empty in get_bindings_global.")
                    return df_bindings_normalized
                if "groups" in df_bindings.columns:
                    df_bindings_normalized = df_bindings_normalized.explode("groups")
                df_bindings_normalized["levelType"] = json_data.get("levelType")
                df_bindings_normalized["levelId"] = json_data.get("levelId")
                return df_bindings_normalized
            except Exception as e:
                log.error(f"pandas error in get_bindings_global: {e}")
                return pd.DataFrame()

        # Bindings Account
        if function_name == "get_bindings_account":
            try:
                df_main = pd.DataFrame([json_data])
                if "policyBindings" not in df_main.columns:
                    return df_main
                df_bindings = df_main.explode("policyBindings")
                df_bindings_normalized = pd.json_normalize(df_bindings["policyBindings"])
                if df_bindings_normalized.empty:
                    log.warning("df_bindings_normalized is empty in get_bindings_account.")
                    return df_bindings_normalized
                df_bindings_normalized = df_bindings_normalized.explode("groups")
                drop_cols = ["metadata.createdBy", "metadata.reason"]
                df_bindings_normalized = df_bindings_normalized.drop(
                    columns=[col for col in drop_cols if col in df_bindings_normalized.columns],
                    errors="ignore"
                )
                df_bindings_normalized["levelType"] = json_data.get("levelType")
                df_bindings_normalized["levelId"] = json_data.get("levelId")
                return df_bindings_normalized
            except Exception as e:
                log.error(f"pandas error in get_bindings_account: {e}")
                return pd.DataFrame()

        # Group Users
        if function_name == "get_group_users":
            try:
                df = pd.json_normalize(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_group_users.")
                    return df
                return df.sort_values(by="email", ascending=True)
            except Exception as e:
                log.error(f"pandas error in get_group_users: {e}")
                return pd.DataFrame()

        # Group Roles
        if function_name == "get_group_roles":
            try:
                df = pd.json_normalize(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_group_roles.")
                return df
            except Exception as e:
                log.error(f"pandas error in get_group_roles: {e}")
                return pd.DataFrame()

        # Policy
        if function_name == "get_policy":
            try:
                df_policy = pd.DataFrame(json_data)
                if df_policy.empty:
                    log.warning("df_policy is empty in get_policy.")
                    return df_policy
                df_statements = df_policy.explode("statements").reset_index(drop=True)
                if df_statements.empty:
                    log.warning("df_statements is empty after explode in get_policy.")
                    return df_statements
                df_statements = pd.json_normalize(df_statements["statements"])
                if df_statements.empty:
                    log.warning("df_statements is empty after normalize in get_policy.")
                    return df_statements
                df_statements_normalized = df_statements.explode("permissions")
                if df_statements_normalized.empty:
                    log.warning("df_statements_normalized is empty after explode in get_policy.")
                    return df_statements_normalized
                df_statements_normalized["conditions"] = df_statements_normalized["conditions"].apply(
                    lambda x: x if isinstance(x, list) else []
                )
                return df_statements_normalized
            except Exception as e:
                log.error(f"pandas error in get_policy: {e}")
                return pd.DataFrame()

        # Policies List
        if function_name == "get_policies_list":
            try:
                log.info(f"Processing policies list - input has {len(json_data)} items")
                # Use json_normalize to flatten nested structures (similar to boundaries)
                df = pd.json_normalize(json_data)
                log.info(f"After json_normalize: {len(df)} rows, columns: {list(df.columns)}")

                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_policies_list.")
                    return df

                # Drop columns that are complex nested structures or unnecessary for Excel viewing
                columns_to_drop = []

                # Drop statements column if it exists (too complex for Excel)
                if 'statements' in df.columns:
                    columns_to_drop.append('statements')
                    log.info("Found 'statements' column - marking for removal")

                # Drop other potential complex columns
                for col in df.columns:
                    # Skip already marked columns
                    if col in columns_to_drop:
                        continue
                    # Skip columns that are still complex lists/dicts after normalization
                    sample = df[col].dropna().head(1)
                    if len(sample) > 0:
                        val = sample.iloc[0]
                        if isinstance(val, (list, dict)):
                            columns_to_drop.append(col)
                            log.info(f"Found complex column '{col}' with type {type(val).__name__} - marking for removal")

                if columns_to_drop:
                    log.info(f"Dropping {len(columns_to_drop)} complex columns from policies: {columns_to_drop}")
                    df = df.drop(columns=columns_to_drop, errors='ignore')
                    log.info(f"After dropping columns: {len(df)} rows, columns: {list(df.columns)}")
                else:
                    log.info("No complex columns found to drop")

                # Sort by name if available
                if "name" in df.columns:
                    df = df.sort_values(by="name", ascending=True)

                return df
            except Exception as e:
                log.error(f"pandas error in get_policies_list: {e}")
                import traceback
                log.error(f"Traceback: {traceback.format_exc()}")
                return pd.DataFrame()

        # Policies List Detailed - shows full policy configuration
        if function_name == "get_policies_list_detailed":
            try:
                log.info(f"Processing detailed policies list - input has {len(json_data)} items")
                # Use json_normalize to flatten nested structures
                df = pd.json_normalize(json_data)
                log.info(f"After json_normalize: {len(df)} rows, columns: {list(df.columns)}")

                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_policies_list_detailed.")
                    return df

                # Convert statements (policy configuration) to readable JSON string
                if 'statements' in df.columns:
                    df['statements'] = df['statements'].apply(
                        lambda x: json.dumps(x, indent=2) if isinstance(x, (list, dict)) else x
                    )
                    log.info("Converted 'statements' column to JSON strings")

                # Convert any other complex columns to JSON strings
                for col in df.columns:
                    if col == 'statements':  # Already handled
                        continue
                    sample = df[col].dropna().head(1)
                    if len(sample) > 0:
                        val = sample.iloc[0]
                        if isinstance(val, (list, dict)):
                            df[col] = df[col].apply(
                                lambda x: json.dumps(x, indent=2) if isinstance(x, (list, dict)) else x
                            )
                            log.info(f"Converted complex column '{col}' to JSON strings")

                # Drop unwanted columns that are added by get_policies_api but not relevant for detailed policy view
                columns_to_drop = ['GroupUUID', 'GroupName', 'GroupType']
                for col in columns_to_drop:
                    if col in df.columns:
                        df = df.drop(columns=[col])
                        log.info(f"Dropped unwanted column: {col}")

                # Sort by name if available
                if "name" in df.columns:
                    df = df.sort_values(by="name", ascending=True)

                log.info(f"Final columns for policies_list_detailed: {list(df.columns)}")
                return df
            except Exception as e:
                log.error(f"pandas error in get_policies_list_detailed: {e}")
                import traceback
                log.error(f"Traceback: {traceback.format_exc()}")
                return pd.DataFrame()

        # Policies Permissions List
        if function_name == "get_policies_permissions_list":
            try:
                df = pd.DataFrame(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_policies_permissions_list.")
                return df
            except Exception as e:
                log.error(f"pandas error in get_policies_permissions_list: {e}")
                return pd.DataFrame()

        # Group Policies
        if function_name == "get_group_policies":
            try:
                df = pd.DataFrame(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_group_policies.")
                    return df
                return df.sort_values(
                    by=["GroupType", "GroupName", "LevelType", "LevelID", "name"],
                    ascending=[False, True, True, True, True]
                )[
                    ["GroupType", "GroupName", "GroupUUID", "group_user_count", "LevelType", "LevelID", "name", "uuid", "description", "tags"]
                ]
            except Exception as e:
                log.error(f"pandas error sorting/selecting columns in get_group_policies: {e}")
                return df

        # Boundaries
        if function_name == "get_boundaries":
            try:
                df = pd.json_normalize(json_data)
                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_boundaries.")
                    return df
                # Sort by name if available
                if "name" in df.columns:
                    return df.sort_values(by="name", ascending=True)
                return df
            except Exception as e:
                log.error(f"pandas error in get_boundaries: {e}")
                return pd.DataFrame()

        # Group Policy Boundaries Mapping
        if function_name == "get_group_policy_boundaries":
            try:
                # Create DataFrame from the flat structure
                df = pd.DataFrame(json_data)

                if df.empty:
                    log.warning("Resulting DataFrame is empty in get_group_policy_boundaries.")
                    return df

                # DEBUG: Log what we have
                log.info(f"group_policy_boundaries DataFrame has {len(df)} rows, columns: {list(df.columns)}")
                log.info(f"uuid parameter: {uuid}")

                # PERFORMANCE OPTIMIZATION: Pre-fetch all policies once and cache them
                if 'policy_uuid' in df.columns and uuid:
                    log.info("Enriching group_policy_boundaries with policy names...")
                    policy_cache: Dict[str, str] = {}

                    # Pre-fetch all policies to avoid N+1 queries
                    try:
                        from iam_api import get_policies_list_detailed
                        log.info("Calling get_policies_list_detailed...")
                        all_policies = get_policies_list_detailed(uuid)
                        log.info(f"get_policies_list_detailed returned {len(all_policies) if all_policies else 0} policies")
                        if all_policies:
                            for policy in all_policies:
                                policy_uuid = policy.get('uuid')
                                policy_name = policy.get('name', '')
                                if policy_uuid:
                                    policy_cache[policy_uuid] = policy_name
                            log.info(f"Pre-cached {len(policy_cache)} policy names for enrichment")
                        else:
                            log.warning("get_policies_list_detailed returned None or empty list")
                    except Exception as e:
                        log.error(f"Error pre-fetching policies: {e}")
                        import traceback
                        log.error(f"Traceback: {traceback.format_exc()}")

                    def get_policy_name(policy_uuid):
                        if not policy_uuid:
                            return ''
                        # Check cache first (should hit most of the time now)
                        if policy_uuid in policy_cache:
                            return policy_cache[policy_uuid]
                        # Fallback to individual lookup if not in cache
                        try:
                            policy_data = get_policy(policy_uuid, uuid)
                            if policy_data and len(policy_data) > 0:
                                name = policy_data[0].get('name', '')
                                policy_cache[policy_uuid] = name
                                return name
                        except Exception as e:
                            log.debug(f"Error fetching policy name for {policy_uuid}: {e}")
                        return ''

                    df['policy_name'] = df['policy_uuid'].apply(get_policy_name)

                # Enrich with boundary names
                if 'boundaries' in df.columns and uuid:
                    log.info("Enriching group_policy_boundaries with boundary names...")
                    boundary_cache: Dict[str, str] = {}

                    # Get all boundaries once for efficient lookup
                    try:
                        log.info("Calling get_boundaries...")
                        all_boundaries = get_boundaries(uuid)
                        log.info(f"get_boundaries returned {len(all_boundaries) if all_boundaries else 0} boundaries")
                        if all_boundaries:
                            for boundary in all_boundaries:
                                boundary_cache[boundary.get('uuid', '')] = boundary.get('name', '')
                            log.info(f"Cached {len(boundary_cache)} boundaries for name lookup")
                            log.debug(f"Boundary cache keys (first 5): {list(boundary_cache.keys())[:5]}")
                        else:
                            log.warning("get_boundaries returned None or empty list")
                    except Exception as e:
                        log.error(f"Error fetching boundaries for enrichment: {e}")
                        import traceback
                        log.error(f"Traceback: {traceback.format_exc()}")

                    def get_boundary_names(boundary_uuids):
                        if not boundary_uuids or not isinstance(boundary_uuids, list):
                            return ''
                        names = []
                        for b_uuid in boundary_uuids:
                            name = boundary_cache.get(b_uuid, None)
                            if name is None:
                                # DEBUG: Log when boundary is not found
                                log.debug(f"Boundary UUID not found in cache: {b_uuid}")
                                name = b_uuid  # Fall back to UUID
                            names.append(name)
                        return ', '.join(names)

                    df['boundaries_names'] = df['boundaries'].apply(get_boundary_names)
                    df['boundaries_uuids'] = df['boundaries'].apply(
                        lambda x: ', '.join(x) if isinstance(x, list) and x else ''
                    )
                    # Drop the original boundaries column to avoid Excel serialization issues
                    df = df.drop(columns=['boundaries'])
                elif 'boundaries' in df.columns:
                    # No uuid provided, just convert to string
                    df['boundaries_uuids'] = df['boundaries'].apply(
                        lambda x: ', '.join(x) if isinstance(x, list) and x else ''
                    )
                    df = df.drop(columns=['boundaries'])

                # Sort by group, then policy, then level
                sort_cols = []
                if 'group_name' in df.columns:
                    sort_cols.append('group_name')
                if 'policy_uuid' in df.columns:
                    sort_cols.append('policy_uuid')
                if 'level_type' in df.columns:
                    sort_cols.append('level_type')

                if sort_cols:
                    return df.sort_values(by=sort_cols, ascending=True)
                return df
            except Exception as e:
                log.error(f"pandas error in get_group_policy_boundaries: {e}")
                import traceback
                log.error(f"Full traceback: {traceback.format_exc()}")
                # Fallback to simpler structure
                log.warning("Falling back to simpler DataFrame without enrichment due to error above")
                try:
                    df = pd.DataFrame(json_data)
                    # Drop boundaries column if it exists to prevent Excel issues
                    if 'boundaries' in df.columns:
                        df = df.drop(columns=['boundaries'])
                    return df
                except Exception as e2:
                    log.error(f"pandas error in get_group_policy_boundaries fallback: {e2}")
                    return pd.DataFrame()

        # Fallback: try to create a DataFrame from the data
        try:
            if isinstance(json_data, list):
                df = pd.DataFrame(json_data)
            else:
                df = pd.DataFrame([json_data])
            if df.empty:
                log.warning("Resulting DataFrame is empty in fallback case.")
            return df
        except Exception as e:
            log.error(f"Error in fallback DataFrame creation: {e}")
            return pd.DataFrame()

    except Exception as e:
        log.error(f"Error in  get_dataframe for function '{function_name}': {e}")
        return pd.DataFrame()

def  process_call(args, log) -> None:
    """
    Handles the main logic for processing a CLI/API call, including dispatching the call,
    handling Excel export, and using the correct log directory.

    Args:
        args: Parsed CLI arguments (argparse.Namespace).
        log: Logger instance for logging.

    Returns:
        None
    """
    log = get_function_logger("_main")    
    uuid = get_env_var("DT_UUID")
    if not uuid:
        log.error("UUID is required but not set.")
        return

    log_dir = get_log_dir()  # Use the logging utility to get the log directory

    # Special handling for tenant bindings export
    if args.call == "get_bindings_tenant":
        json_data = get_bindings_tenant(getattr(args, "tenant", ""), uuid)
        if not json_data:
            log.error(f"No tenant bindings found for tenant: {getattr(args, 'tenant', '')}")
            return
        if args.excel:
            # Collect DataFrames for each tenant and merge
            dfs = [get_dataframe(args.call, item, uuid, getattr(args, "owner", "")) for item in json_data]
            dfs = [df for df in dfs if df is not None and not df.empty]
            if not dfs:
                log.warning("No non-empty DataFrames to write for get_bindings_tenant.")
                return
            df_merged = pd.concat(dfs, ignore_index=True)
            if df_merged.empty:
                log.warning("Merged DataFrame is empty for get_bindings_tenant.")
                return
            # Sanitize DataFrame to prevent Excel serialization errors with lists/dicts
            df_merged = sanitize_dataframe_for_excel(df_merged)
            # Write to Excel in the correct log directory
            df_merged.to_excel(os.path.join(log_dir, "get_bindings_tenant.xlsx"), sheet_name="PolicyBindings", index=False)
        return

    # Special handling for "get_all" call, writing multiple sheets to Excel
    if args.call == "get_all":
        with pd.ExcelWriter(os.path.join(log_dir, "get_all.xlsx")) as writer:
            def write_sheet(sheet_name, func, *func_args, function_name=None):
                """
                Helper function to write a DataFrame to a sheet in the Excel writer.

                Args:
                    sheet_name: Name of the Excel sheet
                    func: Function to call to get data
                    *func_args: Arguments to pass to func
                    function_name: Optional override for function name (used when func is a lambda)
                """
                try:
                    json_data = func(*func_args) if func_args else func()
                    # Use provided function_name if available, otherwise try func.__name__
                    fn_name = function_name if function_name else func.__name__
                    df = get_dataframe(fn_name, json_data, uuid, getattr(args, "owner", ""))
                    if df is None or df.empty:
                        log.warning(f"Skipping sheet '{sheet_name}' because DataFrame is empty.")
                        return
                    # Sanitize DataFrame to prevent Excel serialization errors with lists/dicts
                    df = sanitize_dataframe_for_excel(df)
                    df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
                except Exception as e:
                    log.error(f"Error writing sheet '{sheet_name}': {e}")

            # Write various sheets, handling user/group/policy data
            write_sheet("environments", lambda: get_environments_v2(uuid))
            write_sheet("managementZones", lambda: get_environments_v1(uuid))
            write_sheet("bindings_global", lambda: get_bindings_global(uuid))
            json_data = get_bindings_tenant(getattr(args, "tenant", ""), uuid)
            if not json_data:
                log.error(f"No tenant bindings found for tenant: {getattr(args, 'tenant', '')}")
            else:
                dfs = [get_dataframe("get_bindings_tenant", item, uuid, getattr(args, "owner", "")) for item in json_data]
                dfs = [df for df in dfs if df is not None and not df.empty]
                if not dfs:
                    log.warning("No non-empty DataFrames to write for bindings_tenant.")
                else:
                    df_merged = pd.concat(dfs, ignore_index=True)
                    if not df_merged.empty:
                        try:
                            df_merged = sanitize_dataframe_for_excel(df_merged)
                            df_merged.to_excel(writer, sheet_name="bindings_tenant", index=False)
                        except Exception as e:
                            log.error(f"Error writing 'bindings_tenant' sheet: {e}")
                    else:
                        log.warning("Merged DataFrame is empty for bindings_tenant.")
            write_sheet("bindings_account", lambda: get_bindings_account(uuid))
            if getattr(args, "noUsers", False):
                log.info("Skipping user-related sheets as --noUsers is set.")
            else:
                write_sheet("users", lambda: get_users(uuid))
                write_sheet("user_groups", lambda: get_user_groups(uuid, getattr(args, "owner", ""), getattr(args, "userEmail", "")))
            write_sheet("groups", lambda: get_groups(uuid, getattr(args, "owner", "")))
            if getattr(args, "noUsers", False): 
                log.info("Skipping group user and role sheets as --noUsers is set.")
            else:
                write_sheet("group_users", lambda: get_group_users(uuid, getattr(args, "owner", "")))
            write_sheet("group_roles", lambda: get_group_roles(uuid, getattr(args, "owner", "")))
            write_sheet("group_policies", lambda: get_group_policies(uuid, getattr(args, "owner", ""), getattr(args, "groupUuid", ""), getattr(args, "groupName", "")))

            # Fetch detailed policies from all levels (global, account, environment)
            json_data = get_policies_list_detailed(uuid)
            if json_data:
                try:
                    df = get_dataframe("get_policies_list_detailed", json_data, uuid, getattr(args, "owner", ""))
                    if df is not None and not df.empty:
                        # Don't call sanitize_dataframe_for_excel - we already converted to JSON strings
                        df.to_excel(writer, sheet_name="policies_list_detailed", index=False)
                    else:
                        log.warning("Skipping 'policies_list_detailed' sheet because DataFrame is empty.")
                except Exception as e:
                    log.error(f"Error writing 'policies_list_detailed' sheet: {e}")
            # Fetch policies_permissions_list (now fast due to parallelization)
            log.info("Fetching policies permissions list (all policies)...")
            json_data = get_policies_permissions_list(getattr(args, "groupUuid", ""), getattr(args, "groupName", ""), getattr(args, "owner", ""), uuid)
            if json_data:
                try:
                    df = get_dataframe("get_policies_permissions_list", json_data, uuid, getattr(args, "owner", ""))
                    if df is not None and not df.empty:
                        df = sanitize_dataframe_for_excel(df)
                        df.to_excel(writer, sheet_name="policies_permissions", index=False)
                        log.info(f"Successfully wrote 'policies_permissions' sheet with {len(df)} rows.")
                    else:
                        log.warning("Skipping 'policies_permissions' sheet because DataFrame is empty.")
                except Exception as e:
                    log.error(f"Error writing 'policies_permissions' sheet: {e}")

            # Add boundary sheets
            write_sheet("boundaries", lambda: get_boundaries(uuid), function_name="get_boundaries")
            write_sheet("group_policy_boundaries", lambda: get_group_policy_boundaries(uuid, getattr(args, "owner", "")), function_name="get_group_policy_boundaries")
        return

    # For all other API calls, dispatch and handle Excel export if requested
    json_data = dispatch_call(args, log)
    if args.excel:
        try:
            df = get_dataframe(args.call, json_data, uuid, getattr(args, "owner", ""))
            if df is None or df.empty:
                log.warning(f"Not writing Excel file for '{args.call}' because DataFrame is empty.")
                return
            # Sanitize DataFrame to prevent Excel serialization errors with lists/dicts
            df = sanitize_dataframe_for_excel(df)
            excel_file = os.path.join(log_dir, f"{args.call}.xlsx")
            sheet_name = "PolicyBindings" if "bindings" in args.call else None
            if sheet_name:
                df.to_excel(excel_file, sheet_name=sheet_name, index=False)
            else:
                df.to_excel(excel_file, index=False)
        except Exception as e:
            log.error(f"Failed to write Excel file {args.call}: {e}")

def dispatch_call(args, log):
    """
    Dispatches the API call based on CLI arguments.
    Dynamically extracts arguments from args to avoid NameError and improve robustness.

    Args:
        args (argparse.Namespace): Parsed CLI arguments.
        log (logging.Logger): Logger instance for logging.

    Returns:
        Any: The result of the dispatched API call, or None if unknown call.
    """
    uuid = getattr(args, "uuid", None) or get_env_var("DT_UUID")

    # Helper to safely extract argument or return None
    def arg(name):
        return getattr(args, name, None)

    call_map = {
        "get_environments_v1": lambda: get_environments_v1(uuid),
        "get_environments_v2": lambda: get_environments_v2(uuid),
        "get_bindings_account": lambda: get_bindings_account(uuid),
        "get_bindings_global": lambda: get_bindings_global(uuid),
        "get_bindings_tenant": lambda: get_bindings_tenant(arg("tenant"), uuid),
        "get_users": lambda: get_users(uuid),
        "get_user_groups": lambda: get_user_groups(uuid, arg("owner_type"), arg("userEmail")),
        "get_groups": lambda: get_groups(uuid, arg("owner_type")),
        "get_group_users": lambda: get_group_users(uuid, arg("owner_type")),
        "get_group_roles": lambda: get_group_roles(uuid, arg("owner_type")),
        "get_group_user_count": lambda: get_group_user_count(uuid, arg("group_uuid")),
        "get_policy": lambda: get_policy(arg("policyuuid"), uuid),
        "get_policies": lambda: (
            get_policies_list_detailed(uuid)
            if not arg("leveltype")
            else get_policies_api(
                arg("policyuuid"),
                arg("leveltype"),
                arg("levelid"),
                arg("categories"),
                arg("groupuuid"),
                arg("group"),
                arg("owner_type"),
                uuid
            )
        ),
        "get_policies_list": lambda: get_policies_list(arg("groupuuid"), arg("group"), arg("owner_type"), uuid),
        "get_group_policies": lambda: get_group_policies(uuid, arg("owner_type"), arg("groupuuid"), arg("group")),
        "get_policies_list_detailed": lambda: get_policies_list_detailed(uuid),
        "get_policies_permissions_list": lambda: get_policies_permissions_list(arg("groupuuid"), arg("group"), arg("owner_type"), uuid),
        "get_boundaries": lambda: get_boundaries(uuid),
        "get_group_policy_boundaries": lambda: get_group_policy_boundaries(uuid, arg("owner_type")),
    }

    func = call_map.get(args.call)
    if func:
        result = func()
        log.info(f"Result for {args.call}: {result}")
        return result
    else:
        log.error(f"Unknown call: {args.call}")
        return None
    
