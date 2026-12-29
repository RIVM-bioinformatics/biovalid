"""
Validation function for FASTQ files.
See: https://en.wikipedia.org/wiki/FASTQ_format for the FASTQ file format specification.
This validator supports strict and lenient validation modes.
- Strict mode checks record structure, sequence characters, and quality ASCII range.
- Lenient mode checks record structure and required field consistency only.
It does not check the biological correctness of the sequences.
"""

from io import BufferedIOBase

from biovalid.domain.enum import ValidationMode
from biovalid.validators.base import BaseValidator


class FastqValidator(BaseValidator):
    """Validate FASTQ files in strict or lenient mode."""

    def _decode_for_log(self, line: bytes) -> str:
        return line.decode("utf-8", errors="replace")

    def _validate_record_is_complete(self, sequence: bytes, plus_line: bytes, quality: bytes, line_num: int) -> None:
        if not sequence or not quality or not plus_line:
            self.logger.error(
                "File %s contains an incomplete FASTQ record at line %d."
                " Each record must consist of 4 lines: header, sequence, plus line, and quality.",
                self.filename,
                line_num,
            )

    def _validate_header(self, header: bytes, line_num: int) -> None:
        if not header.startswith(b"@"):
            self.logger.error(
                "File %s contains an invalid header line at line %d: %s. This must start with '@'.",
                self.filename,
                line_num + 1,
                self._decode_for_log(header),
            )

    def _validate_sequence(self, sequence: bytes, line_num: int, valid_sequence_chars: set[int]) -> None:
        if not all(c in valid_sequence_chars for c in sequence):
            self.logger.error(
                "File %s contains invalid characters in sequence line at line %d, char value: %s, "
                "char number in line: %d. Valid characters are ACGTNacgtn-.*",
                self.filename,
                line_num + 2,
                chr(next(c for c in sequence if c not in valid_sequence_chars)),
                next(i for i, c in enumerate(sequence) if c not in valid_sequence_chars) + 1,
            )
            self.logger.debug("Sequence line: %s", self._decode_for_log(sequence))

    def _validate_plus_line(self, plus_line: bytes, line_num: int, mode: ValidationMode) -> None:
        if mode == ValidationMode.STRICT and plus_line != b"+":
            self.logger.error(
                "File %s contains an invalid plus line at line %d: %s. This must be a single '+' character.",
                self.filename,
                line_num + 3,
                self._decode_for_log(plus_line),
            )
        elif mode == ValidationMode.LENIENT and not plus_line.startswith(b"+"):
            self.logger.error(
                "File %s contains an invalid plus line at line %d: %s. This must start with '+'.",
                self.filename,
                line_num + 3,
                self._decode_for_log(plus_line),
            )
        else:
            return

    def _validate_non_empty_sequence_and_quality(self, sequence: bytes, quality: bytes, line_num: int) -> None:
        if not sequence:
            self.logger.error("File %s contains an empty sequence line at line %d.", self.filename, line_num + 2)
        if not quality:
            self.logger.error("File %s contains an empty quality line at line %d.", self.filename, line_num + 4)

    def _validate_quality_length(self, quality: bytes, sequence: bytes, line_num: int) -> None:
        if len(quality) != len(sequence):
            self.logger.error(
                "File %s contains an invalid quality line length at line %d, sequence line length: %d. "
                "The quality line must have the same length as the sequence line.",
                self.filename,
                line_num + 4,
                len(sequence),
            )
            self.logger.debug("Sequence line: %s\nQuality line: %s", self._decode_for_log(sequence), self._decode_for_log(quality))

    def _validate_quality_ascii(self, quality: bytes, line_num: int) -> None:

        if not all(33 <= c <= 126 for c in quality):
            self.logger.error(
                "File %s contains invalid characters in quality line at line %d: %s. Valid characters are ASCII 33 to 126.",
                self.filename,
                line_num + 4,
                self._decode_for_log(quality),
            )

    def _normalize_record(self, header: bytes, sequence: bytes, plus_line: bytes, quality: bytes) -> tuple[bytes, bytes, bytes, bytes]:
        # Strip line terminators and surrounding whitespace before validation checks.
        return header.strip(), sequence.strip(), plus_line.strip(), quality.strip()

    def validate_strict(self) -> None:
        """
        Validate FASTQ records in strict mode.

        Strict mode enforces:
        - 4-line record completeness
        - Header line starts with '@'
        - Sequence and quality lines are non-empty
        - Sequence characters are restricted to supported symbols
        - Plus line is exactly '+'
        - Quality length equals sequence length
        - Quality characters are within ASCII 33-126

        Validation issues are reported through the logger.
        """
        valid_sequence_chars = set(b"ACGTNacgtn-.*")

        with self.open_file(force_binary=True) as f:
            assert isinstance(f, BufferedIOBase), "File should be opened as a BufferedIOBase"

            line_num = 0

            while True:
                header = f.readline()
                if not header:
                    break
                sequence = f.readline()
                plus_line = f.readline()
                quality = f.readline()

                self._validate_record_is_complete(sequence, plus_line, quality, line_num)
                header, sequence, plus_line, quality = self._normalize_record(header, sequence, plus_line, quality)
                self._validate_header(header, line_num)
                self._validate_non_empty_sequence_and_quality(sequence, quality, line_num)
                self._validate_sequence(sequence, line_num, valid_sequence_chars)
                self._validate_plus_line(plus_line, line_num, ValidationMode.STRICT)
                self._validate_quality_length(quality, sequence, line_num)
                self._validate_quality_ascii(quality, line_num)
                line_num += 4

    def validate_lenient(self) -> None:
        """
        Validate FASTQ structure in lenient mode.

        This mode uses line-based 4-line record framing and enforces:
        - Header lines start with '@'
        - Plus lines start with '+'
        - Sequence and quality lines are non-empty
        - Quality length matches sequence length

        Per-character sequence and quality ASCII checks are skipped for speed.
        Validation issues are reported through the logger.
        """
        with self.open_file(force_binary=True) as f:
            assert isinstance(f, BufferedIOBase), "File should be opened as a BufferedIOBase"

            line_num = 0

            while True:
                header = f.readline()
                if not header:
                    break
                sequence = f.readline()
                plus_line = f.readline()
                quality = f.readline()

                if not sequence or not quality or not plus_line:
                    self.logger.error(
                        "File %s contains an incomplete FASTQ record at line %d. Each record must consist of 4 lines: "
                        "header, sequence, plus line, and quality.",
                        self.filename,
                        line_num,
                    )
                header, sequence, plus_line, quality = self._normalize_record(header, sequence, plus_line, quality)
                self._validate_header(header, line_num)
                self._validate_non_empty_sequence_and_quality(sequence, quality, line_num)
                self._validate_plus_line(plus_line, line_num, ValidationMode.LENIENT)
                self._validate_quality_length(quality, sequence, line_num)
                line_num += 4
