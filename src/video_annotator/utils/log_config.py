"""
Logging configuration for the video annotation system.

This module sets up loguru logger with console and file output,
rotation, and colored formatting.

Third-party packages:
- loguru: https://github.com/Delgan/loguru

Sample input: Log messages from application
Expected output: Formatted logs to console and rotating log files
"""

import sys
from pathlib import Path
from loguru import logger
from tqdm import tqdm


def setup_logging(
    log_file: str = "annotator.log",
    level: str = "INFO",
    rotation: str = "10 MB",
    retention: str = "7 days",
    log_dir: Path = None
):
    """
    Configure loguru logger for the application.

    Args:
        log_file: Name of the log file
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        rotation: When to rotate log files (e.g., "10 MB", "1 day")
        retention: How long to keep old log files
        log_dir: Directory for log files (default: current directory)

    Returns:
        Configured logger instance

    Example:
        >>> logger = setup_logging(level="DEBUG")
        >>> logger.info("Application started")
        >>> logger.debug("Debugging information")
    """
    # Remove default handler
    logger.remove()

    # Console output (colored, human-readable)
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<level>{message}</level>",
        level=level,
        colorize=True
    )

    # File output (detailed, with source location)
    if log_dir:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / log_file
    else:
        log_path = log_file

    logger.add(
        log_path,
        rotation=rotation,
        retention=retention,
        level="DEBUG",  # Always DEBUG for file logging
        format="{time:YYYY-MM-DD HH:mm:ss} | "
               "{level: <8} | "
               "{name}:{function}:{line} - {message}",
        enqueue=True,  # Thread-safe
        backtrace=True,  # Include traceback
        diagnose=True  # Include variable values in traceback
    )

    logger.info(f"Logging initialized: {log_path}")
    logger.info(f"Console level: {level}, File level: DEBUG")

    return logger


def progress_bar(iterable, desc: str, total: int = None, **kwargs):
    """
    Create a tqdm progress bar with consistent styling.

    Args:
        iterable: Iterable to wrap
        desc: Description of the progress bar
        total: Total number of iterations (if not inferable from iterable)
        **kwargs: Additional arguments to pass to tqdm

    Returns:
        tqdm progress bar

    Example:
        >>> for item in progress_bar(items, "Processing items"):
        ...     process(item)
    """
    return tqdm(
        iterable,
        desc=desc,
        total=total,
        ncols=80,
        bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]',
        **kwargs
    )


class ProgressLogger:
    """
    Wrapper for tqdm that also logs progress at intervals.

    Combines visual progress bar with periodic log messages for
    long-running operations.

    Example:
        >>> with ProgressLogger(total=100, desc="Processing") as pbar:
        ...     for i in range(100):
        ...         # Do work
        ...         pbar.update(1)
    """

    def __init__(
        self,
        total: int,
        desc: str,
        log_interval: int = 10
    ):
        """
        Initialize progress logger.

        Args:
            total: Total number of steps
            desc: Description of the task
            log_interval: Log progress every N percent (default: 10%)
        """
        self.total = total
        self.desc = desc
        self.log_interval = log_interval
        self.pbar = None
        self.last_logged_pct = 0

    def __enter__(self):
        """Start progress bar."""
        self.pbar = tqdm(
            total=self.total,
            desc=self.desc,
            ncols=80
        )
        logger.info(f"Started: {self.desc} (0/{self.total})")
        return self

    def update(self, n: int = 1):
        """
        Update progress bar and log if interval reached.

        Args:
            n: Number of steps to increment
        """
        self.pbar.update(n)

        # Log at intervals
        current_pct = int((self.pbar.n / self.total) * 100)
        if current_pct >= self.last_logged_pct + self.log_interval:
            logger.info(f"Progress: {self.desc} ({self.pbar.n}/{self.total}) - {current_pct}%")
            self.last_logged_pct = current_pct

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Close progress bar and log completion."""
        self.pbar.close()
        if exc_type is None:
            logger.success(f"Completed: {self.desc} ({self.total}/{self.total})")
        else:
            logger.error(f"Failed: {self.desc} - {exc_val}")


if __name__ == "__main__":
    """
    Validation: Test logging functionality.
    """
    import time
    import tempfile

    print("=" * 60)
    print("Logging Module Validation")
    print("=" * 60)

    # Test 1: Basic logging setup
    print("\n[Test 1] Setting up logging...")

    with tempfile.TemporaryDirectory() as tmpdir:
        log_dir = Path(tmpdir)

        # Setup logging
        setup_logging(
            log_file="test.log",
            level="DEBUG",
            log_dir=log_dir
        )

        # Test different log levels
        logger.debug("Debug message (should appear in file only)")
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")

        # Check log file was created
        log_file = log_dir / "test.log"
        assert log_file.exists(), "Log file should exist"

        # Verify file contents
        with open(log_file, 'r') as f:
            content = f.read()
            assert "Debug message" in content, "DEBUG should be in file"
            assert "Info message" in content, "INFO should be in file"
            assert "Warning message" in content, "WARNING should be in file"

        print("✅ Test 1 passed: Basic logging works")

    # Test 2: Progress bar
    print("\n[Test 2] Testing progress_bar...")

    items = range(20)
    count = 0

    for item in progress_bar(items, "Test progress"):
        count += 1
        time.sleep(0.01)

    assert count == 20, f"Should process 20 items, got {count}"
    print("✅ Test 2 passed: Progress bar works")

    # Test 3: Progress logger
    print("\n[Test 3] Testing ProgressLogger...")

    with tempfile.TemporaryDirectory() as tmpdir:
        log_dir = Path(tmpdir)
        setup_logging(log_file="test2.log", level="INFO", log_dir=log_dir)

        with ProgressLogger(total=50, desc="Processing items", log_interval=20) as pbar:
            for i in range(50):
                pbar.update(1)
                time.sleep(0.01)

        # Check log file
        log_file = log_dir / "test2.log"
        with open(log_file, 'r') as f:
            content = f.read()
            assert "Started: Processing items" in content, "Should log start"
            assert "Completed: Processing items" in content, "Should log completion"
            assert "20%" in content or "40%" in content, "Should log progress intervals"

        print("✅ Test 3 passed: ProgressLogger works")

    # Test 4: Exception logging
    print("\n[Test 4] Testing exception logging...")

    with tempfile.TemporaryDirectory() as tmpdir:
        log_dir = Path(tmpdir)
        setup_logging(log_file="test3.log", level="ERROR", log_dir=log_dir)

        try:
            raise ValueError("Test exception")
        except ValueError as e:
            logger.exception("Caught exception")

        # Check exception was logged with traceback
        log_file = log_dir / "test3.log"
        with open(log_file, 'r') as f:
            content = f.read()
            assert "Caught exception" in content, "Should log exception message"
            assert "ValueError" in content, "Should include exception type"
            assert "Traceback" in content, "Should include traceback"

        print("✅ Test 4 passed: Exception logging works")

    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED - Logging module is validated")
    print("=" * 60)
