"""
Dynatrace IAM Utility

A command-line utility for interacting with the Dynatrace Identity and Access Management (IAM) API.

This script enables you to retrieve, analyze, and export information about environments, users, groups, policies, and permissions from your Dynatrace account. 
Results can be logged, printed, or exported to Excel or JSON for further analysis.

Key Features:
- Retrieve environments, users, groups, and policies from the Dynatrace IAM API.
- Flatten and normalize nested IAM data for reporting and analysis.
- Export results to Excel or JSON.
- Detailed logging for each function, with logs organized by timestamped directories.
- Flexible command-line interface for automation and scripting.

Usage:
    python IAM.py --call <function> [options]

Example:
    python IAM.py --call get_users --excel

Required Environment Variables:
    DT_UUID           - Dynatrace Account UUID
    DT_CLIENT_ID      - OAuth Client ID
    DT_CLIENT_SECRET  - OAuth Client Secret

Required OAuth Scopes (Read-Only):
    account-idm-read iam:users:read iam:groups:read account-env-read
    iam:policies:read iam:bindings:read iam:boundaries:read
    iam:effective-permissions:read iam:service-users:use iam:limits:read
    iam-policies-management (required for boundaries endpoint, see README for details)

Author: J Timothy Stewart
Date: 2025-07-07
"""

import logging
import argparse

from logging.handlers import RotatingFileHandler

# Import utility modules
from iam_logging_utils import get_function_logger, setup_logging
from iam_data_utils import process_call
from version import __version__


def parse_args(args=None):
    """
    Parses command-line arguments for the Dynatrace IAM Utility.

    Args:
        args (list, optional): List of arguments to parse (for testing). Defaults to None (uses sys.argv).

    Returns:
        argparse.Namespace: Parsed arguments.
    """
    # Create the argument parser with a description
    parser = argparse.ArgumentParser(
        description="Dynatrace IAM Utility - Command-line interface for Dynatrace IAM API operations."
    )
    # Required argument specifying which function to call
    parser.add_argument("--call", required=True, help="Function to call (e.g., get_environments_v1, get_users, etc.)")
    # Optional log level argument
    parser.add_argument("--loglevel", default="INFO", help="Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)")
    # Export options
    parser.add_argument("--excel", action="store_true", help="Export results to Excel")
    parser.add_argument("--json", action="store_true", help="Export results to JSON")
    # Filtering and context arguments
    parser.add_argument("--tenant", default="", help="Tenant ID or name")
    parser.add_argument("--levelId", default="", help="Level ID (e.g., account or environment ID)")
    parser.add_argument("--levelType", default="", help="Level type (e.g., global, account, environment)")
    parser.add_argument("--owner", default="", help="Owner type (e.g., SAML, LOCAL)")
    parser.add_argument("--policyCategory", default="", help="Policy category filter")
    parser.add_argument("--policyUuid", default="", help="Policy UUID")
    parser.add_argument("--groupUuid", default="", help="Group UUID")
    parser.add_argument("--groupName", default="", help="Group name")
    parser.add_argument("--policyName", default="", help="Policy name")
    # Option to skip user-related sheets in Excel export
    parser.add_argument("--noUsers", action="store_true", help="Skip user-related sheets in Excel export")
    # Option to print the OAuth access token for debugging
    parser.add_argument("--view_token", action="store_true", help=argparse.SUPPRESS)
    # Option to specify a config file
    parser.add_argument("--config", default="", help="Path to a JSON config file for additional settings")
    # Version information
    parser.add_argument("--version", action="version", version=f"Dynatrace IAM Utility {__version__}")
    # Add more arguments as needed for your use cases

    # Parse the arguments and return the namespace
    return parser.parse_args(args)



#######################################################
# --- MAIN Functions --- 
#######################################################
def main():
    """
    Entry point for the script.
    Handles top-level exception logging and log shutdown.
    Calls main_program() and ensures all logs are flushed and closed properly.
    """
    try:
        # For backward compatibility with code expecting 'parser' and 'args'
        # This parser is not used for parsing, but may be referenced elsewhere
        parser = argparse.ArgumentParser(add_help=False)
        # Parse the command-line arguments using the function above
        args = parse_args()    
        # Setup root logger
        log = setup_logging()
        process_call(args, log)
    except Exception:
        log = get_function_logger("_main")
        log.exception("Fatal error encountered")
    finally:
        log = get_function_logger("_main")
        log.info("END")
        for handler in log.handlers:
            handler.close()
            log.removeHandler(handler)
        if hasattr(logging, 'shutdown'):
            logging.shutdown()

if __name__ == "__main__":
    main()
