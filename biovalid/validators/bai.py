"""
Validator for BAM Index files.
See: https://samtools.github.io/hts-specs/SAMv1.pdf (section 5.2) for the BAI format specification.
This validator supports strict and lenient validation modes.
- Lenient mode validates the BAI magic bytes.
- Strict mode is currently not implemented.
It does not check full BAI index integrity.
"""

from io import BufferedIOBase
from typing import BinaryIO

from biovalid.domain.enum import MagicBytes
from biovalid.validators.base import BaseValidator


class BaiValidator(BaseValidator):
    """Validate BAI files in strict or lenient mode.

    Lenient mode performs a quick magic-byte validation.
    Strict mode is currently unavailable.
    """

    def get_first_bytes(self) -> bytes:
        """
        Reads the first 4 bytes of the file to check for the magic number.
        Returns:
            bytes: The first 4 bytes of the file.
        """
        with self.open_file() as bai_file:
            assert isinstance(bai_file, BufferedIOBase), "File should be opened as a BufferedIOBase"
            return bai_file.read(4)

    def validate_lenient(self) -> None:
        """
        Validate BAI content in lenient mode.

        Lenient mode enforces:
        - The file starts with the expected BAI magic bytes

        Full index-level integrity is not checked.
        Validation issues are reported through the logger.
        """
        file_magic_num = self.get_first_bytes()
        if file_magic_num != MagicBytes.BAI.value:
            self.logger.error("File %s is not a valid BAI file, the magic number is incorrect: %s", self.filename, file_magic_num)

    def validate_strict(self) -> None:
        """
        Validate BAI content in strict mode.

        Strict mode is not implemented for BAI validation yet.

        Raises:
            NotImplementedError: Always raised to indicate strict BAI validation is unavailable.
        """
        raise NotImplementedError("Strict validation for BAI files is not implemented yet. Please use lenient mode.")
