# Dynatrace IAM Utility

A **read-only** command-line utility for auditing and analyzing Dynatrace Identity and Access Management (IAM) configurations.
This tool enables you to retrieve, analyze, and export information about environments, users, groups, policies, policy boundaries, and permissions from your Dynatrace account.

> **🔒 Security Notice:** This tool is designed for **read-only auditing** and requires no write permissions. It retrieves IAM configuration data only and cannot modify your Dynatrace account.

---

## Features

- ✅ **Read-Only Access** - No write permissions required
- 📊 **Comprehensive Auditing** - Retrieve environments, users, groups, policies, and policy boundaries
- 🔗 **Relationship Mapping** - Map Groups → Policies → Boundaries for complete access control visibility
- 📁 **Multiple Export Formats** - Export to Excel or JSON
- 📝 **Detailed Logging** - Organized by timestamped directories
- 🤖 **Automation-Friendly** - CLI interface for scripting and CI/CD integration

---

## Requirements

- Python 3.8+
- The following Python packages:
  - `requests`
  - `pandas`
  - (Optional for Excel export) `openpyxl`

Install dependencies with:
```sh
pip install -r requirements.txt
```

---

## Environment Variables

Before running the script, set the following environment variables:

### Linux/macOS (bash/zsh)
```bash
export DT_UUID="your-dynatrace-account-uuid"
export DT_CLIENT_ID="your-oauth-client-id"
export DT_CLIENT_SECRET="your-oauth-client-secret"
```

### Windows (PowerShell)
```powershell
$env:DT_UUID="your-dynatrace-account-uuid"
$env:DT_CLIENT_ID="your-oauth-client-id"
$env:DT_CLIENT_SECRET="your-oauth-client-secret"
```

### Windows (Command Prompt)
```cmd
set DT_UUID=your-dynatrace-account-uuid
set DT_CLIENT_ID=your-oauth-client-id
set DT_CLIENT_SECRET=your-oauth-client-secret
```

### Required OAuth Scopes

The OAuth client must have the following scopes:

#### Read-Only Scopes
- `account-idm-read` - Read account identity and access management data
- `iam:users:read` - Read user information
- `iam:groups:read` - Read group information
- `account-env-read` - Read environment information
- `iam:policies:read` - Read policy definitions
- `iam:bindings:read` - Read policy bindings
- `iam:boundaries:read` - Read policy boundaries
- `iam:effective-permissions:read` - Read effective permissions
- `iam:service-users:use` - Required for API authentication
- `iam:limits:read` - Read account limits

#### Required Write Scope (Read-Only Usage)
- `iam-policies-management` - **Required for accessing the boundaries endpoint**

> **⚠️ Important Note About `iam-policies-management`:**
> While this scope is technically classified as a "write" scope in Dynatrace's OAuth configuration, **this tool only uses it for read operations** (specifically `GET` requests to the boundaries endpoint).
>
> According to Dynatrace API documentation, the boundaries endpoint should accept either `iam-policies-management` OR `iam:boundaries:read`. However, in practice, `iam-policies-management` is required for the endpoint to return data successfully.
>
> **This tool will NEVER perform write operations** - it only retrieves data for auditing purposes. The scope is required due to a Dynatrace API limitation/documentation discrepancy.

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables

**On Linux/macOS:**
```bash
export DT_UUID="your-account-uuid"
export DT_CLIENT_ID="your-oauth-client-id"
export DT_CLIENT_SECRET="your-oauth-client-secret"
```

**On Windows (PowerShell):**
```powershell
$env:DT_UUID="your-account-uuid"
$env:DT_CLIENT_ID="your-oauth-client-id"
$env:DT_CLIENT_SECRET="your-oauth-client-secret"
```

### 3. Run Your First Audit
```bash
# Get complete IAM audit with all data
python IAM.py --call get_all --excel

# Output will be in: logs/YYYYMMDD_HHMMSS/get_all.xlsx
```

---

## Usage

```bash
python IAM.py --call <function> [--excel] [other options]
```

### Main Arguments

- `--call`
  The function to execute. Choices include:
  - `get_environments_v1` - Get environments (v1 API)
  - `get_environments_v2` - Get environments (v2 API)
  - `get_all` - Get all data (recommended for complete audit)
  - `get_bindings_global` - Get global-level bindings
  - `get_bindings_tenant` - Get tenant-level bindings
  - `get_bindings_account` - Get account-level bindings
  - `get_user_groups` - Get user group memberships
  - `get_groups` - Get all groups
  - `get_users` - Get all users
  - `get_group_users` - Get users in groups
  - `get_group_roles` - Get group roles
  - `get_policies` - Get all policies
  - `get_policies_list` - Get policies list
  - `get_policies_list_detailed` - Get detailed policies list
  - `get_policy` - Get specific policy
  - `get_group_policies` - Get policies assigned to groups
  - `get_policies_permissions_list` - Get policy permissions
  - `get_boundaries` - Get all policy boundaries
  - `get_group_policy_boundaries` - Get Groups → Policies → Boundaries mappings

- `--excel`
  If specified, output will be written to an Excel file in the `logs/<timestamp>/` directory.

- `--json`
  If specified, output will be written to a JSON file.

- `--owner`
  Filter by owner type (e.g., `SAML`, `LOCAL`). Useful for `get_groups` and `get_group_policy_boundaries`.

- `--noUsers`
  Skip user-related data in `get_all` export (faster execution).

- Additional arguments are available for filtering by policy, group, user, etc.
  Use `python IAM.py --help` for a full list.

---

## Output

- **Logs:**  
  All logs are written to the `logs/<timestamp>/` directory, with a separate log file for each function.
- **Excel/JSON:**  
  If `--excel` is specified, results are exported to Excel files in the same directory.

---

## Common Use Cases

### Complete IAM Audit
Get everything in one Excel file with multiple worksheets:
```bash
python IAM.py --call get_all --excel
```
**Output includes:** groups, users, policies, boundaries, group-policy-boundary mappings, environments, and more.

### Audit Groups and Their Policies
```bash
python IAM.py --call get_groups --excel
python IAM.py --call get_group_policies --excel
```

### Map Groups → Policies → Boundaries
See which groups have policies with boundary restrictions:
```bash
python IAM.py --call get_group_policy_boundaries --excel
```

### Filter by Group Type
Only audit SAML-managed groups:
```bash
python IAM.py --call get_group_policy_boundaries --owner SAML --excel
```

### Export to JSON Instead of Excel
```bash
python IAM.py --call get_groups --json
```

### Skip User Data (Faster)
If you only need groups and policies (not user details):
```bash
python IAM.py --call get_all --excel --noUsers
```

---

## What Data Is Retrieved?

When you run `--call get_all --excel`, you get an Excel file with these worksheets:

| Worksheet | Description |
|-----------|-------------|
| `groups` | All groups in the account |
| `users` | All users (unless --noUsers is specified) |
| `policies` | All policy definitions |
| `boundaries` | All policy boundaries configured |
| `group_policies` | Groups and their assigned policies |
| `group_policy_boundaries` | Complete Groups → Policies → Boundaries mapping |
| `environments` | All Dynatrace environments |
| `bindings_*` | Policy bindings at different levels |

---

## Author

J Timothy Stewart  
Date: 2025-07-07

Chris Chow:
Date: 2025-11-08

---

## License

MIT License (add your license here if applicable)