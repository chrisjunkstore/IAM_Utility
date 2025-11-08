# Security Policy

## Overview

The Dynatrace IAM Utility is designed as a **read-only auditing tool**. It retrieves IAM configuration data from your Dynatrace account but does not modify any settings.

## Security Principles

### Read-Only Access
- This tool requires **only read permissions** via OAuth scopes
- No write, delete, or modify operations are performed
- All API calls use GET requests for data retrieval only

### Required OAuth Scopes
The tool uses the following read-only scopes:
- `account-idm-read` - Read account IAM data
- `iam:users:read` - Read user information
- `iam:groups:read` - Read group information
- `account-env-read` - Read environment information
- `iam:policies:read` - Read policy definitions
- `iam:bindings:read` - Read policy bindings
- `iam:effective-permissions:read` - Read effective permissions
- `iam:limits:read` - Read account limits

### Credential Management

**Never commit credentials to version control!**

The tool uses environment variables for authentication:
- `DT_UUID` - Your Dynatrace account UUID
- `DT_CLIENT_ID` - OAuth client ID
- `DT_CLIENT_SECRET` - OAuth client secret

**Best Practices:**
1. Use environment variables (not hardcoded values)
2. Use a `.env` file locally (included in `.gitignore`)
3. For CI/CD, use secret management systems (GitHub Secrets, AWS Secrets Manager, etc.)
4. Rotate OAuth credentials regularly
5. Use dedicated OAuth clients for auditing (principle of least privilege)

### Data Protection

**Sensitive Data Handling:**
- Logs are written to timestamped directories (`logs/YYYYMMDD_HHMMSS/`)
- Excel/JSON exports may contain user emails, group names, and policy details
- **Do not commit the `logs/` directory to version control** (included in `.gitignore`)

**When sharing results:**
- Review Excel/JSON exports before sharing
- Redact sensitive information if needed
- Consider data retention policies in your organization

## Token Caching

The tool caches OAuth access tokens in memory for 5 minutes to reduce API calls. Tokens are:
- Never written to disk
- Cleared when the script exits
- Automatically refreshed when expired

## Reporting Security Issues

If you discover a security vulnerability:

1. **Do NOT open a public GitHub issue**
2. Contact the maintainers directly
3. Provide details about the vulnerability
4. Allow time for a fix before public disclosure

## Security Checklist for Users

Before running this tool in your environment:

- [ ] Review the source code to understand what it does
- [ ] Create a dedicated OAuth client with read-only scopes
- [ ] Set environment variables (never hardcode credentials)
- [ ] Verify `.gitignore` includes `logs/`, `.env`, and credential files
- [ ] Test in a non-production environment first
- [ ] Review the output files before sharing with others
- [ ] Understand your organization's data handling policies

## Compliance Notes

This tool retrieves:
- User identities (emails, names, UUIDs)
- Group memberships
- Access control policies
- Permission assignments

**Considerations:**
- May be subject to GDPR, CCPA, or other privacy regulations
- Should be used only by authorized personnel
- Access to output files should be restricted
- Consider data retention requirements

## OAuth Client Configuration

When creating an OAuth client for this tool:

1. **Name it clearly**: e.g., "IAM Audit Tool - Read Only"
2. **Use only required scopes**: See "Required OAuth Scopes" above
3. **Set appropriate expiration**: Based on your security policies
4. **Document its purpose**: In your Dynatrace account
5. **Regular audit**: Review OAuth clients periodically

## Updates and Patches

- Monitor this repository for security updates
- Update dependencies regularly (`pip install -r requirements.txt --upgrade`)
- Review changelogs before updating

## License and Liability

This tool is provided "as is" under the MIT License. Users are responsible for:
- Complying with their organization's security policies
- Proper handling of retrieved data
- Understanding the implications of running third-party code

---

**Last Updated:** 2025-11-08
