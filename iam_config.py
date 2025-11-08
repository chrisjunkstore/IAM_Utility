import os
import json
from typing import Optional, Any, Dict

def get_env_var(name: str, default: Optional[str] = None, required: bool = True) -> str:
    """
    Retrieve an environment variable, optionally providing a default.
    Raises RuntimeError if required and not set.

    Args:
        name (str): Name of the environment variable.
        default (Optional[str], optional): Default value if variable is not set. Defaults to None.
        required (bool, optional): Whether the variable is required. If True and not set, raises RuntimeError. Defaults to True.

    Returns:
        str: The value of the environment variable, or the default if provided and not set.

    Raises:
        RuntimeError: If the variable is required and not set.
    """
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(f"Environment variable '{name}' is required but not set.")
    return value

def get_secret(name: str, secrets_file: Optional[str] = None) -> Any:
    """
    Retrieve a secret from a JSON secrets file or environment variable.
    If secrets_file is provided, it will be loaded and the key looked up.
    Otherwise, falls back to environment variable.

    Args:
        name (str): Name of the secret.
        secrets_file (Optional[str], optional): Path to the secrets JSON file. Defaults to None.

    Returns:
        Any: The secret value.

    Raises:
        KeyError: If the secret is not found in the secrets file.
        RuntimeError: If the secrets file cannot be loaded or the secret is not found.
    """
    if secrets_file:
        try:
            with open(secrets_file, "r") as f:
                secrets = json.load(f)
            if name in secrets:
                return secrets[name]
            else:
                raise KeyError(f"Secret '{name}' not found in {secrets_file}")
        except Exception as e:
            raise RuntimeError(f"Failed to load secret '{name}' from {secrets_file}: {e}")
    # Fallback to environment variable
    return get_env_var(name)

def get_config_from_file(config_file: str) -> Dict[str, Any]:
    """
    Load configuration from a JSON file.
    Returns an empty dict if file does not exist or is empty.

    Args:
        config_file (str): Path to the JSON config file.

    Returns:
        Dict[str, Any]: The configuration dictionary.

    Raises:
        RuntimeError: If the file does not exist or cannot be loaded.
        ValueError: If the file does not contain a JSON object at the top level.
    """
    if not os.path.isfile(config_file):
        raise RuntimeError(f"Config file '{config_file}' does not exist.")
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        if not isinstance(config, dict):
            raise ValueError("Config file must contain a JSON object at the top level.")
        return config
    except Exception as e:
        raise RuntimeError(f"Failed to load config from {config_file}: {e}")

def get_bool_env_var(name: str, default: bool = False) -> bool:
    """
    Retrieve a boolean environment variable.
    Accepts '1', 'true', 'yes' (case-insensitive) as True.

    Args:
        name (str): Name of the environment variable.
        default (bool, optional): Default value if variable is not set. Defaults to False.

    Returns:
        bool: The boolean value of the environment variable.
    """
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes")

def set_env_var(name: str, value: str) -> None:
    """
    Set an environment variable for the current process.

    Args:
        name (str): Name of the environment variable.
        value (str): Value to set.

    Returns:
        None
    """
    os.environ[name] = value

def load_env_from_file(env_file: str) -> None:
    """
    Load environment variables from a .env or JSON file.
    Supports simple KEY=VALUE lines or a JSON object.

    Args:
        env_file (str): Path to the .env or JSON file.

    Returns:
        None

    Raises:
        RuntimeError: If the file does not exist or cannot be loaded.
        ValueError: If a JSON env file does not contain a JSON object at the top level.
    """
    if not os.path.isfile(env_file):
        raise RuntimeError(f"Env file '{env_file}' does not exist.")
    try:
        if env_file.endswith(".json"):
            with open(env_file, "r") as f:
                env_vars = json.load(f)
            if not isinstance(env_vars, dict):
                raise ValueError("JSON env file must contain a JSON object at the top level.")
            for k, v in env_vars.items():
                os.environ[str(k)] = str(v)
        else:
            with open(env_file, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, v = line.split("=", 1)
                        os.environ[k.strip()] = v.strip()
    except Exception as e:
        raise RuntimeError(f"Failed to load environment variables from {env_file}: {e}")