"""
Validation function for BAM files.
See: https://samtools.github.io/hts-specs/SAMv1.pdf for the BAM file format specification.
Lenient validation is similar to the samtools quickcheck command,
which checks for BGZF stream integrity and the presence of the BAM magic number and EOF marker.
This validator supports strict and lenient validation modes.
- Lenient mode validates BAM/BGZF stream signatures and EOF marker integrity.
- Strict mode is currently not implemented.
It does not check full BAM record-level integrity.
Validation behavior is similar to the samtools quickcheck command.
"""

import gzip
import struct
from io import BufferedIOBase
from pathlib import Path

from biovalid.domain.enum import MagicBytes
from biovalid.validators.base import BaseValidator


class BamValidator(BaseValidator):
    """Validate BAM files in strict or lenient mode.

    Lenient mode performs stream-level checks analogous to samtools quickcheck.
    Strict mode is currently unavailable.
    """

    def _first_and_last_uncompressed_bgzf_bytes(self) -> tuple[bytes, bytes]:
        """
        Returns the first four uncompressed bytes of a BGZF compressed file.
        This is used to check the magic number of a BAM file after decompressing the BGZF block.
        """
        with self.open_file() as f:
            assert isinstance(f, BufferedIOBase), "File should be opened as a BufferedIOBase"
            header = f.read(18)
            if len(header) < 18:
                raise ValueError("File is too small to contain a valid BGZF header")

            block_size = struct.unpack("<H", header[16:18])[0] + 1
            f.seek(0)
            block = f.read(block_size)
            magic_num = gzip.decompress(block)[:4]
            f.seek(-28, 2)  # 2 means from end of file
            eof_marker = f.read(28)
        return magic_num, eof_marker

    def validate_lenient(self) -> None:
        """
        Validate BAM content in lenient mode.

        Lenient mode enforces:
        - The stream starts as BGZF-compressed data
        - The decompressed magic bytes identify BAM format
        - The terminal BGZF EOF marker is present and intact

        Full BAM record-level integrity is not checked.
        Validation issues are reported through the logger.
        """
        with self.open_file() as bam_file:
            file_magic_num = bam_file.read(4)
        is_compressed = file_magic_num == MagicBytes.BGZF.value
        if not is_compressed:
            self.logger.error("File %s is not compressed with BGZF, it may still be a valid BAM file, but it is probably truncated.", self.filename)

        # gzip.decompress needs the entire BGZF block,
        # but we only know if it is compressed after reading the first 4 bytes
        # so we have to open it twice if we want to accept non-compressed BAM files
        try:
            magic_num, eof_marker = self._first_and_last_uncompressed_bgzf_bytes()
        except (OSError, struct.error, ValueError) as exc:
            self.logger.error("File %s is not a valid BAM/BGZF stream: %s", self.filename, str(exc))
            return

        if magic_num != MagicBytes.BAM.value:
            self.logger.error("File %s is not a valid BAM file, the magic number is incorrect: %s", self.filename, magic_num)
        if eof_marker != MagicBytes.BGZF_EOF.value:
            self.logger.error("File %s is not a valid BAM file, the EOF marker is incorrect: %s", self.filename, eof_marker)

    def validate_strict(self) -> None:
        """
        Validate BAM content in strict mode.

        Strict mode is not implemented for BAM validation yet.

        Raises:
            NotImplementedError: Always raised to indicate strict BAM validation is unavailable.
        """
        raise NotImplementedError("Strict validation for BAM files is not implemented yet. Please use lenient mode.")
