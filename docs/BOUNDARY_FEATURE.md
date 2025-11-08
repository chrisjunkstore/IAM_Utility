# Policy Boundary Feature Documentation

## Overview

The IAM_Utility has been enhanced with policy boundary auditing capabilities. This feature allows you to:

1. **List all policy boundaries** configured in your Dynatrace account
2. **Map Groups → Policies → Boundaries** to understand which groups have which policies with which boundaries applied

## What are Policy Boundaries?

Policy boundaries in Dynatrace IAM act as constraints on policies when they are assigned to groups. They limit the scope of permissions granted by a policy, providing an additional layer of access control.

For more information, see: https://docs.dynatrace.com/docs/manage/identity-access-management/permission-management/manage-user-permissions-policies/iam-policy-boundaries

## New API Functions

### In `iam_api.py`:

#### `get_boundaries(uuid: str)`
Retrieves all policy boundaries for an account.
- **Parameters**: Account UUID
- **Returns**: List of boundary dictionaries
- **API Endpoint**: `GET /iam/v1/repo/account/{accountId}/boundaries`
- **Supports pagination**: Yes (automatic)

#### `get_boundary_details(uuid: str, boundary_uuid: str)`
Retrieves detailed information about a specific boundary.
- **Parameters**: Account UUID, Boundary UUID
- **Returns**: Boundary details dictionary
- **API Endpoint**: `GET /iam/v1/repo/account/{accountId}/boundaries/{policyBoundaryUuid}`

#### `get_group_policy_boundaries(uuid: str, owner_type: Optional[str])`
Creates comprehensive Group → Policy → Boundary mappings.
- **Parameters**: Account UUID, optional owner type filter (SAML/LOCAL)
- **Returns**: List of mapping dictionaries with:
  - `group_uuid`, `group_name`, `group_owner`
  - `policy_uuid`
  - `level_type`, `level_id` (global/account/environment)
  - `boundary_count`
  - `boundaries` (list of boundary objects)
- **How it works**: Iterates through all groups, queries policy bindings at all levels (global, account, environment), and extracts boundary information from each binding

#### `get_binding_details(level_type: str, level_id: str, group_uuid: str, uuid: str)`
Helper function to retrieve detailed policy binding information including boundaries.
- **API Endpoint**: `GET /iam/v1/repo/{levelType}/{levelId}/bindings/groups/{groupUuid}`

### In `iam_data_utils.py`:

#### DataFrame Converters
Added handlers in `get_dataframe()` for:
- **`get_boundaries`**: Normalizes boundary data and sorts by name
- **`get_group_policy_boundaries`**:
  - Uses `pd.json_normalize()` to flatten nested boundary structures
  - Handles cases with no boundaries gracefully
  - Converts boundary lists to readable strings when needed
  - Sorts by group_name → policy_uuid → level_type

#### Excel Export Integration
Added to `get_all` export:
- **`boundaries` sheet**: All configured boundaries
- **`group_policy_boundaries` sheet**: Complete mapping of groups, policies, and their boundaries

## Usage Examples

### 1. Get All Data (Recommended)

```bash
python IAM.py --call get_all --excel
```

This will create a `get_all.xlsx` file with **two new sheets**:
- **`boundaries`**: All policy boundaries in your account
- **`group_policy_boundaries`**: Group → Policy → Boundary mappings

### 2. Get Only Boundaries

```bash
python IAM.py --call get_boundaries --excel
```

Creates `get_boundaries.xlsx` with all boundary configurations.

### 3. Get Only Group-Policy-Boundary Mappings

```bash
python IAM.py --call get_group_policy_boundaries --excel
```

Creates `group_policy_boundaries.xlsx` with the complete mapping.

### 4. Filter by Owner Type

```bash
python IAM.py --call get_group_policy_boundaries --owner SAML --excel
```

Only shows mappings for SAML-managed groups.

### 5. Export to JSON

```bash
python IAM.py --call get_boundaries --json
python IAM.py --call get_group_policy_boundaries --json
```

## Output File Locations

All outputs are created in timestamped directories:
```
IAM_Utility/logs/YYYYMMDD_HHMMSS/
├── get_all.xlsx                      # Includes boundaries + group_policy_boundaries sheets
├── get_boundaries.xlsx               # Standalone boundaries export
├── group_policy_boundaries.xlsx      # Standalone mappings export
├── _main.log                         # Main execution log
├── get_boundaries.log                # Boundary API call logs
└── get_group_policy_boundaries.log   # Mapping generation logs
```

## Data Structure

### Boundaries Sheet Columns
- `uuid`: Boundary identifier
- `name`: Boundary name
- `description`: Boundary description
- Other boundary-specific fields from the API

### Group-Policy-Boundaries Sheet Columns
- `group_uuid`: Group identifier
- `group_name`: Group name
- `group_owner`: SAML or LOCAL
- `policy_uuid`: Policy identifier
- `level_type`: global, account, or environment
- `level_id`: The specific level identifier
- `boundary_count`: Number of boundaries applied
- `boundary_*`: Expanded boundary fields (if boundaries exist)
- `boundaries_list`: Comma-separated boundary names (if boundaries are collapsed)

## Technical Notes

### API Endpoints Used
```
GET /iam/v1/repo/account/{accountId}/boundaries
GET /iam/v1/repo/account/{accountId}/boundaries/{policyBoundaryUuid}
GET /iam/v1/repo/{levelType}/{levelId}/bindings?groupUuid={groupUuid}
```

**Note:** The bindings endpoint must use the query parameter format (`?groupUuid=`) to receive the full `policyBindings` structure including boundary information. The path-based endpoint (`/bindings/groups/{groupUuid}`) only returns policy UUIDs without boundary details.

### OAuth Scopes Required
The existing scopes in `iam_auth.py` already include:
- `iam:bindings:read` - Read policy bindings (includes boundaries)
- `iam:policies:read` - Read policy information

No additional scopes are needed for boundary functionality.

### Performance Considerations

The `get_group_policy_boundaries` function:
- Iterates through ALL groups in the account
- For each group, queries bindings at 3 levels: global, account, and N environments
- Can make hundreds of API calls for large accounts

**Recommendations**:
- Use the `--owner` filter to limit scope (SAML or LOCAL only)
- Results are logged, so you can review progress in real-time
- Consider running during off-peak hours for very large accounts

### Error Handling

- If a group has no bindings at a level, it's logged as debug and skipped
- If API calls fail, errors are logged but processing continues
- Empty results return valid empty DataFrames (no crashes)

## Example Workflow

### Audit Scenario
You want to understand which groups have policies with boundary restrictions:

1. **Export everything**:
   ```bash
   python IAM.py --call get_all --excel
   ```

2. **Open** `logs/YYYYMMDD_HHMMSS/get_all.xlsx`

3. **Review sheets**:
   - **`boundaries`**: See what boundaries exist and their configurations
   - **`group_policy_boundaries`**: See which groups have policies with boundaries
   - **`groups`**: Cross-reference group details
   - **`group_policies`**: Compare with non-boundary policy assignments

4. **Filter in Excel**:
   - Filter `group_policy_boundaries` by `boundary_count > 0` to find restricted policies
   - Sort by `group_name` to see all policies for each group
   - Pivot by `level_type` to see distribution across global/account/environment levels

## Troubleshooting

### Issue: No boundaries sheet in output
**Cause**: No boundaries configured in the account
**Solution**: This is expected - not all accounts use boundaries

### Issue: Empty group_policy_boundaries sheet
**Cause**: No policies have boundaries applied
**Solution**: This is expected - boundaries are optional constraints

### Issue: Very slow execution
**Cause**: Many groups × many environments = many API calls
**Solutions**:
- Use `--owner SAML` or `--owner LOCAL` to filter
- Check logs to see progress
- Consider running in batches

### Issue: API errors or 403 Forbidden
**Cause**: Missing OAuth scopes or insufficient permissions
**Solution**: Verify your OAuth client has `iam:bindings:read` and `iam:policies:read` scopes

## Integration with Existing Features

The boundary feature **seamlessly integrates** with existing functionality:

- ✅ Uses the same OAuth authentication
- ✅ Uses the same logging infrastructure
- ✅ Included automatically in `get_all` exports
- ✅ Can be called individually or combined
- ✅ Follows the same Excel/JSON export patterns
- ✅ Uses existing caching for groups and policies
- ✅ No breaking changes to existing functions

## Future Enhancements (Potential)

- Boundary compliance validation
- Boundary usage statistics
- Boundary recommendation engine
- Historical boundary change tracking
- Boundary template library
