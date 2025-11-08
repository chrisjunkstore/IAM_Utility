# Boundary Feature - Quick Start Guide

## What Was Added

Two new worksheets are now included in your IAM audit exports:

1. **`boundaries`** - Shows all policy boundary configurations
2. **`group_policy_boundaries`** - Shows which groups have which policies with which boundaries

## Quick Usage

### Option 1: Get Everything (Recommended)
```bash
python IAM.py --call get_all --excel
```

**Output**: `logs/YYYYMMDD_HHMMSS/get_all.xlsx`

**What you get**: 14+ worksheets including:
- All existing sheets (users, groups, policies, etc.)
- ✨ **NEW**: `boundaries` sheet
- ✨ **NEW**: `group_policy_boundaries` sheet

### Option 2: Get Only Boundaries
```bash
python IAM.py --call get_boundaries --excel
```

**Output**: `logs/YYYYMMDD_HHMMSS/get_boundaries.xlsx`

### Option 3: Get Only Group-Policy-Boundary Mappings
```bash
python IAM.py --call get_group_policy_boundaries --excel
```

**Output**: `logs/YYYYMMDD_HHMMSS/group_policy_boundaries.xlsx`

### Option 4: Filter by Group Type
```bash
python IAM.py --call get_group_policy_boundaries --owner SAML --excel
```

Only shows SAML groups (or use `--owner LOCAL` for local groups).

## What Each Sheet Shows

### `boundaries` Sheet
Lists all policy boundaries defined in your account:
- Boundary name
- Boundary UUID
- Boundary description
- Other boundary configuration details

### `group_policy_boundaries` Sheet
Shows the relationship between groups, policies, and boundaries:
- Group name and UUID
- Group owner (SAML/LOCAL)
- Policy UUID
- Level type (global/account/environment)
- Level ID
- Number of boundaries applied
- Boundary details

## Common Use Cases

### "Which groups have policies with boundaries?"
1. Run: `python IAM.py --call get_all --excel`
2. Open the `group_policy_boundaries` sheet
3. Filter by `boundary_count > 0`
4. Sort by `group_name`

### "What boundaries are configured?"
1. Run: `python IAM.py --call get_boundaries --excel`
2. Review the output file
3. Note the boundary names and UUIDs for reference

### "Do any SAML groups have boundary restrictions?"
1. Run: `python IAM.py --call get_group_policy_boundaries --owner SAML --excel`
2. Review the mappings
3. Check `boundary_count` column

### "Compare groups with and without boundaries"
1. Run: `python IAM.py --call get_all --excel`
2. Open `get_all.xlsx`
3. Compare `group_policies` sheet (all assignments) with `group_policy_boundaries` sheet (only those with boundaries)

## Performance Tips

- **Fast**: `get_boundaries` - Usually completes in < 1 second
- **Slow**: `get_group_policy_boundaries` - Can take several minutes for large accounts
- **Speed it up**: Use `--owner SAML` or `--owner LOCAL` to reduce API calls by ~50%

## Troubleshooting

**Q: I don't see the boundary sheets**
A: Make sure you're running `get_all` or the specific boundary calls. Check the logs directory for timestamped output.

**Q: The sheets are empty**
A: This is normal if your account doesn't have boundaries configured. Not all accounts use this feature.

**Q: It's taking a very long time**
A: Use the `--owner` filter to reduce scope, or check the logs to see progress.

**Q: I get permission errors**
A: Verify your OAuth client has the `iam:bindings:read` scope.

## What Didn't Change

✅ All existing functionality works exactly as before
✅ All existing worksheets remain unchanged
✅ All existing CLI options work the same way
✅ No new environment variables or configuration needed

The boundary feature is seamlessly integrated - just run your normal commands and the new sheets will automatically appear!

## More Information

See `BOUNDARY_FEATURE.md` for comprehensive documentation including:
- Detailed API information
- Advanced usage examples
- Performance considerations
- Complete data schema
- Technical implementation details
