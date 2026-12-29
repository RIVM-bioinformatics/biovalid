"""
Validation function for FASTA files.
See: https://en.wikipedia.org/wiki/FASTA_format for the FASTA file format specification.
This validator supports strict and lenient validation modes.
- Strict mode checks header/sequence structure and character usage.
- Lenient mode focuses on basic record structure for faster validation.
It does not check the biological correctness of the sequences.
"""

from io import BufferedIOBase, TextIOBase
from pathlib import Path
from typing import BinaryIO

from biovalid.validators.base import BaseValidator


class FastaValidator(BaseValidator):
    """Validate FASTA files in strict or lenient mode.

    Strict mode performs byte-level format and character validation.
    Lenient mode performs faster line-based structural validation only.
    """

    def _check_first_char(self, byte: int, filename: Path) -> None:
        if byte != ord(">"):
            self.logger.error("File %s contains an invalid first character: %s. This must be '>'.", filename, chr(byte))

    def _handle_newline(
        self,
        is_header: bool,
        is_header_text: bool,
        is_prev_line_header: bool,
        is_line_empty: bool,
        line_num: int,
        filename: Path,
    ) -> bool:
        if is_line_empty:
            self.logger.error("File %s contains an empty line at line %d", filename, line_num)

        if is_header and not is_header_text:
            self.logger.error("File %s contains an empty header line at line %d", filename, line_num)
        if is_header and is_prev_line_header:
            self.logger.error("File %s contains consecutive header lines at line %d and %d", filename, line_num - 1, line_num)
        return is_header

    def _validate_header_byte(self, byte: int, filename: Path, line_num: int, pos_in_line: int) -> None:
        if not 32 <= byte <= 126:
            self.logger.error("File %s contains invalid character %s at line %d, position %d in header", filename, chr(byte), line_num, pos_in_line)

    def _validate_sequence_byte(self, byte: int, filename: Path, line_num: int, pos_in_line: int) -> None:
        if not (ord("a") <= byte <= ord("z") or ord("A") <= byte <= ord("Z") or byte == ord("-") or byte == ord("*")):
            self.logger.error("File %s contains invalid character %s in sequence at line %d, position %d", filename, chr(byte), line_num, pos_in_line)

    def _handle_carriage_return(self, pos_in_line: int) -> int:
        # Do not count carriage returns in position reporting.
        return pos_in_line - 1

    def _handle_content_byte(
        self,
        byte: int,
        line_num: int,
        pos_in_line: int,
        is_header: bool,
        is_header_text_present: bool,
    ) -> tuple[bool, bool, bool]:
        if byte == ord(">"):
            return True, False, False

        if is_header:
            self._validate_header_byte(byte, self.filename, line_num, pos_in_line)
            return True, True, False

        self._validate_sequence_byte(byte, self.filename, line_num, pos_in_line)
        return False, is_header_text_present, False

    def _handle_line_end(
        self,
        line_num: int,
        is_header: bool,
        is_header_text_present: bool,
        is_last_line_header: bool,
        is_line_empty: bool,
    ) -> tuple[int, int, bool, bool, bool, bool]:
        is_last_line_header = self._handle_newline(
            is_header,
            is_header_text_present,
            is_last_line_header,
            is_line_empty,
            line_num,
            self.filename,
        )
        return line_num + 1, 0, False, False, is_last_line_header, True

    def validate_strict(self) -> None:
        """
        Validate a FASTA file for correct formatting and character usage.
        Currently checks for:
        - The first character must be '>'.
        - Each header line must start with '>'.
        - Header lines must not be empty.
        - No consecutive header lines.
        - Valid characters in header lines (ASCII 32-126).
        - Valid characters in sequence lines (a-z, A-Z, '-', '*').

        Validation issues are reported through the logger.
        """
        with self.open_file(force_binary=True) as f:
            assert isinstance(f, BufferedIOBase), "File should be opened as a BufferedIOBase"

            line_num = 1
            pos_in_line = 0
            is_header = False
            is_header_text_present = False
            is_last_line_header = False
            is_line_empty = True

            while True:
                buffer = f.read(8192)
                if not buffer:
                    break

                for byte in buffer:
                    pos_in_line += 1

                    if line_num == 1 and pos_in_line == 1:
                        self._check_first_char(byte, self.filename)

                    if byte == ord("\n"):
                        (
                            line_num,
                            pos_in_line,
                            is_header,
                            is_header_text_present,
                            is_last_line_header,
                            is_line_empty,
                        ) = self._handle_line_end(
                            line_num,
                            is_header,
                            is_header_text_present,
                            is_last_line_header,
                            is_line_empty,
                        )
                        continue

                    # Skip carriage return characters (Windows line endings)
                    if byte == ord("\r"):
                        pos_in_line = self._handle_carriage_return(pos_in_line)
                        continue

                    is_header, is_header_text_present, is_line_empty = self._handle_content_byte(
                        byte,
                        line_num,
                        pos_in_line,
                        is_header,
                        is_header_text_present,
                    )

    def validate_lenient(self) -> None:
        """
        Validate FASTA structure in lenient mode.

        This mode uses line-based iteration for speed and enforces only
        basic record structure:
        - Header lines start with '>'
        - Sequence lines may not appear before the first header
        - At least one header must be present
        - At least one sequence line must be present
        - Empty lines are ignored
        - Note: This method does not check for valid characters in headers or sequences. Use strict mode for character validation.

        Validation issues are reported through the logger.
        """
        saw_header = False
        saw_sequence = False

        with self.open_file() as fasta_file:
            assert isinstance(fasta_file, TextIOBase), "File should be opened as a TextIOBase"

            for line_num, raw_line in enumerate(fasta_file, start=1):
                line = raw_line.rstrip("\r\n")

                # Ignore purely empty/whitespace lines in lenient mode.
                if not line.strip():
                    continue

                if line.startswith(">"):
                    saw_header = True
                    continue

                if not saw_header:
                    self.logger.error(
                        "File %s contains sequence content before the first header at line %d.",
                        self.filename,
                        line_num,
                    )
                    continue

                saw_sequence = True

        if not saw_header:
            self.logger.error("File %s does not contain any FASTA header lines.", self.filename)
        if not saw_sequence:
            self.logger.error("File %s does not contain any FASTA sequence lines.", self.filename)
