# Contributing to Dynatrace IAM Utility

Thank you for your interest in contributing! This document provides guidelines for contributing to this project.

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help maintain a welcoming environment

## How to Contribute

### Reporting Bugs

If you find a bug:

1. Check if it's already reported in [Issues](https://github.com/YOUR_USERNAME/IAM_Utility/issues)
2. If not, create a new issue with:
   - Clear description of the problem
   - Steps to reproduce
   - Expected vs actual behavior
   - Python version and OS
   - Relevant log excerpts (redact sensitive data!)

### Suggesting Features

Feature requests are welcome! Please:

1. Check existing issues/discussions first
2. Describe the use case clearly
3. Explain how it fits the tool's read-only audit purpose
4. Consider backward compatibility

### Pull Requests

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/your-feature-name`
3. **Make your changes**
4. **Test thoroughly** (see Testing section below)
5. **Commit with clear messages**: Follow conventional commits format
6. **Push to your fork**: `git push origin feature/your-feature-name`
7. **Open a Pull Request** with a clear description

## Development Guidelines

### Code Style

- Follow PEP 8 Python style guidelines
- Use meaningful variable and function names
- Add docstrings to functions (Google style)
- Keep functions focused and single-purpose

**Example:**
```python
def get_groups(uuid: str, owner_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieve groups from Dynatrace account.

    Args:
        uuid (str): Account UUID.
        owner_type (Optional[str]): Filter by owner type (SAML, LOCAL).

    Returns:
        List[Dict[str, Any]]: List of group dictionaries.
    """
```

### Read-Only Principle

**CRITICAL:** This tool must remain read-only.

- ❌ **Never** add write/update/delete operations
- ❌ **Never** add OAuth scopes with write permissions
- ✅ **Only** use GET requests for API calls
- ✅ Clearly document any new API endpoints used

### Error Handling

- Use try/except blocks appropriately
- Log errors with meaningful messages
- Don't expose sensitive data in error messages
- Fail gracefully (return empty list/dict rather than crashing)

### Logging

- Use the existing logging infrastructure (`iam_logging_utils.py`)
- Log at appropriate levels: DEBUG, INFO, WARNING, ERROR
- Include context in log messages
- Don't log credentials or tokens

### Testing

Before submitting a PR:

1. **Test with a real Dynatrace account** (if possible)
2. **Test error scenarios** (invalid UUIDs, missing permissions, etc.)
3. **Verify Excel/JSON exports** are correctly formatted
4. **Check logs** for errors or warnings
5. **Test on multiple OS** (Windows, Linux, macOS) if possible

### Sensitive Data

**NEVER commit:**
- ❌ Credentials, tokens, or secrets
- ❌ Account UUIDs or environment IDs
- ❌ Real user emails or group names
- ❌ Log files with real data
- ❌ Excel/JSON output files

**Always:**
- ✅ Use example/placeholder values in documentation
- ✅ Redact real data from screenshots
- ✅ Review `.gitignore` before committing
- ✅ Use environment variables for config

## Project Structure

```
IAM_Utility/
├── IAM.py                   # Main CLI entry point
├── iam_api.py               # API functions
├── iam_auth.py              # OAuth authentication
├── iam_config.py            # Configuration management
├── iam_data_utils.py        # Data processing and export
├── iam_logging_utils.py     # Logging infrastructure
├── requirements.txt         # Python dependencies
├── README.md                # User documentation
├── BOUNDARY_FEATURE.md      # Boundary feature docs
├── SECURITY.md              # Security policy
└── CONTRIBUTING.md          # This file
```

## Adding New Features

### Adding a New API Call

1. **Add function to `iam_api.py`**:
   ```python
   def get_new_resource(uuid: str) -> List[Dict[str, Any]]:
       """Retrieve new resource type."""
       log = get_function_logger("_main")
       setBegin(inspect.currentframe().f_code.co_name)
       # ... implementation
   ```

2. **Add data processing to `iam_data_utils.py`**:
   ```python
   elif call_name == "get_new_resource":
       df = pd.DataFrame(data)
       # ... processing
   ```

3. **Update `IAM.py`** if needed for CLI arguments

4. **Document in README.md**

### Adding Export Formats

Currently supports Excel and JSON. If adding new formats:

1. Update `iam_data_utils.py`
2. Add CLI argument in `IAM.py`
3. Document in README.md
4. Ensure sensitive data handling

## Documentation

- Update README.md for user-facing changes
- Update relevant .md files for features
- Add inline comments for complex logic
- Update docstrings when changing functions

## Commit Message Format

Use conventional commits:

```
<type>: <description>

[optional body]

[optional footer]
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `refactor`: Code refactoring
- `test`: Adding tests
- `chore`: Maintenance tasks

**Examples:**
```
feat: add support for policy version history

fix: handle pagination for accounts with 1000+ groups

docs: add Windows PowerShell examples to README
```

## Questions?

- Open a [Discussion](https://github.com/YOUR_USERNAME/IAM_Utility/discussions)
- Check existing documentation
- Review closed issues for similar questions

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

Thank you for contributing to making Dynatrace IAM auditing better!
