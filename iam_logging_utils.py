import os
import logging
import datetime
from logging.handlers import RotatingFileHandler
from typing import Optional

# Dictionary to cache log directories by timestamp for session consistency
_log_dirs = {}
# Store the session timestamp so get_log_dir always returns the same directory for the session
_session_timestamp: Optional[str] = None

def get_log_dir(run_timestamp: Optional[str] = None) -> str:
    """
    Returns the path to a timestamped log directory, creating it if necessary.
    Uses a consistent timestamp for the session if provided, otherwise generates one at first call
    and reuses it for all subsequent calls.

    Args:
        run_timestamp (Optional[str]): Optional timestamp string to use for the log directory.
                                       If None, uses the session timestamp.

    Returns:
        str: The absolute path to the log directory for this session.
    """
    global _session_timestamp
    # If no timestamp is provided, use the session timestamp or generate one
    if run_timestamp is None:
        if _session_timestamp is None:
            _session_timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        run_timestamp = _session_timestamp
    if run_timestamp not in _log_dirs:
        log_dir = os.path.join(".", "logs", run_timestamp)
        os.makedirs(log_dir, exist_ok=True)
        _log_dirs[run_timestamp] = log_dir
    return _log_dirs[run_timestamp]

def setup_logging(loglevel: str = "INFO", log_dir: Optional[str] = None) -> logging.Logger:
    """
    Sets up the root logger with a rotating file handler and stream handler.
    Initializes logging to both file and console.

    Args:
        loglevel (str): Logging level as a string (e.g., "INFO", "DEBUG").
        log_dir (Optional[str]): Directory to store log files. If None, uses get_log_dir().

    Returns:
        logging.Logger: The root logger instance.
    """
    if log_dir is None:
        log_dir = get_log_dir()
    main_log_file = os.path.join(log_dir, "_main.log")
    rfh = RotatingFileHandler(
        filename=main_log_file,
        mode='a',
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=1,
        encoding="utf-8",
        delay=False
    )
    log_level = getattr(logging, loglevel.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[rfh, logging.StreamHandler()]
    )
    log = logging.getLogger("_main")
    log.info(f"Logging initialized at level {loglevel.upper()} in {log_dir}")
    return log

def get_function_logger(function_name: str, log_dir: Optional[str] = None, loglevel: str = "INFO") -> logging.Logger:
    """
    Returns a logger configured for the given function name.
    Each logger writes to a function-specific log file in the timestamped log directory
    and also outputs to the console.
    The log level is set according to the loglevel parameter.

    Args:
        function_name (str): Name of the function for which to create a logger.
        log_dir (Optional[str]): Directory to store log files. If None, uses get_log_dir().
        loglevel (str): Logging level as a string.

    Returns:
        logging.Logger: Logger instance for the function.
    """
    if log_dir is None:
        log_dir = get_log_dir()
    logger = logging.getLogger(function_name)
    log_file = os.path.join(log_dir, f"{function_name}.log")

    # Check if file handler already exists
    has_file_handler = any(
        isinstance(h, RotatingFileHandler) and getattr(h, "baseFilename", "") == os.path.abspath(log_file)
        for h in logger.handlers
    )

    # Check if console handler already exists
    has_console_handler = any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler)
        for h in logger.handlers
    )

    # Add file handler if not present
    if not has_file_handler:
        file_handler = RotatingFileHandler(
            filename=log_file,
            mode='a',
            maxBytes=5 * 1024 * 1024,
            backupCount=1,
            encoding="utf-8",
            delay=False
        )
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # Add console handler if not present
    if not has_console_handler:
        console_handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    logger.setLevel(getattr(logging, loglevel.upper(), logging.INFO))
    logger.propagate = False  # Prevent double logging to root
    return logger

def setBegin(inputValue: str, log: Optional[logging.Logger] = None) -> None:
    """
    Logs the start of a function for traceability.

    Args:
        inputValue (str): Name or description of the function or process starting.
        log (Optional[logging.Logger]): Logger to use. If None, uses "_main" logger.

    Returns:
        None
    """
    if log is None:
        log = logging.getLogger("_main")
    log.info(f"BEGIN: {inputValue}")

def close_loggers() -> None:
    """
    Closes all handlers for all loggers created by this module.
    Useful for graceful shutdown and file handle cleanup.

    Args:
        None

    Returns:
        None
    """
    for logger_name in list(logging.Logger.manager.loggerDict.keys()):
        logger = logging.getLogger(logger_name)
        handlers = logger.handlers[:]
        for handler in handlers:
            try:
                handler.close()
                logger.removeHandler(handler)
            except Exception:
                pass  # Ignore errors during cleanup