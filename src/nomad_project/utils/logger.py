# nomad_project/src/nomad_project/utils/logging.py

"""
Centralized logging setup for the nomad_project package
"""

import logging
import sys
from pathlib import Path

def get_logger(name: str, log_file=None, level: str = "INFO") -> logging.Logger:
    """
    Get a configured logger for a given module

    Parameters
    ----------
    name : str
        Logger name, typically __name__ from the calling module
    log_file : str or Path, optional
        Path to a log file. If None, logs to console only.
    level : str
        Logging level: 'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'

    Returns
    -------
    logging.Logger

    Examples
    --------
    >>> from nomad_project.utils.logging import get_logger
    >>> logger = get_logger(__name__)
    >>> logger.info("Pipeline started")
    >>> logger.debug("Processing subject: sub-0019")
    >>> logger.error("File not found: sub-0019_bold.nii.gz")
    """
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if logger already exists
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console handler - always added
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler - only if log_file is provided
    if log_file is not None:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger