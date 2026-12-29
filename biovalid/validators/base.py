"""
Base class for bioinformatics file validators.

This module defines the abstract base class for all file type validators
in the biovalid package. Subclasses should implement the `validate` method
to provide file type-specific validation logic.
"""

import gzip
import os
from io import BufferedIOBase, TextIOBase
from pathlib import Path

from biovalid.domain.enum import CompressionType, FileType, ValidationMode
from biovalid.logger import ValidationLogger, setup_logging


class BaseValidator:
    """
    Abstract base class for file validators.

    All specific file type validators should inherit from this class and
    implement the `validate` method.

    Parameters
    ----------
    logger : Logger
        Logger instance for recording validation events and errors.
    """

    def __init__(self, filename: Path, validation_mode: ValidationMode = ValidationMode.LENIENT, logger: ValidationLogger | None = None) -> None:
        self.filename = filename
        self.validation_mode = validation_mode
        if not logger:
            self.logger = setup_logging()
        else:
            self.logger = logger

    def open_file(self, force_binary: bool = False) -> BufferedIOBase | TextIOBase:
        """
        Checks whether the file is compressed and opens it accordingly.
        """
        is_compressed = FileType.is_compressed(self.filename)
        if is_compressed and not CompressionType.check_compression_support(self.filename):
            self.logger.error("File %s is compressed with an unsupported compression type.", self.filename)
            raise RuntimeError(f"File {self.filename} is compressed with an unsupported compression type.")

        is_binary = FileType.is_binary(self.filename)

        if is_compressed and (is_binary or force_binary):
            self.logger.debug(
                "File %s is compressed with a supported compression type: %s, and is being opened in binary mode.",
                self.filename,
                CompressionType.from_path(self.filename).name,
            )
            return gzip.open(self.filename, "rb")

        if is_compressed:
            self.logger.debug(
                "File %s is compressed with a supported compression type: %s, and is being opened in text mode.",
                self.filename,
                CompressionType.from_path(self.filename).name,
            )
            return gzip.open(self.filename, "rt", encoding="utf-8")

        if is_binary or force_binary:
            if is_binary:
                self.logger.debug("File %s is a binary file, but not compressed.", self.filename)
            if force_binary:
                self.logger.debug("File %s is being opened in binary mode due to force_binary=True.", self.filename)
            return self.filename.open("rb")

        return self.filename.open("r", encoding="utf-8")

    def general_validation(self) -> None:
        """
        Checks the following conditions for a file:
        1. The file exists.
        2. The file is not empty.
        3. The file is readable.
        If any of these conditions are not met, an error message is logged indicating the specific issue with the file.
        """

        if not self.filename.exists():
            self.logger.error("File %s does not exist.", self.filename)
        if not self.filename.is_file():
            self.logger.error("Path %s is not a file.", self.filename)
        if self.filename.stat().st_size == 0:
            self.logger.error("File %s is empty.", self.filename)
        if not os.access(self.filename, os.R_OK):
            self.logger.error("File %s is not readable.", self.filename)

    def validate_strict(self) -> None:
        """
        Validate the file in strict mode.

        This method should be overridden by subclasses to implement
        file type-specific validation logic. In strict mode, any validation
        errors should raise exceptions or be logged as critical errors.
        """
        raise NotImplementedError("Subclasses must implement validate_strict()")

    def validate_lenient(self) -> None:
        """
        Validate the file in lenient mode.

        This method should be overridden by subclasses to implement
        file type-specific validation logic. In lenient mode, some
        deviations from the specification may be tolerated, and not all
        errors will raise exceptions.
        """
        raise NotImplementedError("Subclasses must implement validate_lenient()")

    def validate(self) -> None:
        """
        Validate the file based on the specified validation mode.
        """
        if self.validation_mode == ValidationMode.STRICT:
            self.validate_strict()
        else:
            self.validate_lenient()
