"""
Validation function for GFF3 files.
See: https://github.com/The-Sequence-Ontology/Specifications/blob/master/gff3.md for the GFF3 file format specification.
This validator supports strict and lenient validation modes.
- Strict mode validates header placement, column structure, and ontology/type constraints.
- Lenient mode validates coarse structure and coordinate sanity while tolerating common ecosystem variation.
It does not check the biological correctness of the annotation.
"""

import re
from io import TextIOBase

from biovalid.domain.enum import GffColumns
from biovalid.validators.base import BaseValidator
from biovalid.validators.gff.legacy_so_mapping import deprecated_so_mapping
from biovalid.validators.gff.obo_parser import get_valid_types


class GffValidator(BaseValidator):
    """
    Validate GFF3 files in strict or lenient mode.

    Strict mode follows the GFF3 specification closely, including ontology/type checks.
    Lenient mode focuses on structural integrity and coordinate sanity checks.
    """

    def validate_strict(self) -> None:
        """
        Validate GFF content in strict mode.

        Strict mode enforces:
        - Header ordering and required gff-version declaration
        - Row framing and 9-column normalization checks
        - Ontology/type constraints and additional field-specific checks

        Validation issues are reported through the logger.
        """
        with self.open_file() as gff_file:
            assert isinstance(gff_file, TextIOBase), "GFF file should be opened in text mode"
            lines = gff_file.readlines()

        self._check_header_lines(lines)
        self._check_data_lines(lines)

    def validate_lenient(self) -> None:
        """
        Validate GFF content in lenient mode.

        Lenient mode keeps coarse structural checks:
        - Data rows are tab-split and normalized toward 9 columns
        - Coordinate fields are sanity-checked where values are present

        It tolerates common ecosystem variation:
        - No hard failure for missing gff-version header
        - No hard failure for header lines appearing after data starts
        - No strict ontology/type or strand/phase/attribute constraints
        """
        with self.open_file() as gff_file:
            assert isinstance(gff_file, TextIOBase), "GFF file should be opened in text mode"
            lines = gff_file.readlines()

        self._check_header_lines_lenient(lines)
        self._check_data_lines_lenient(lines)

    def _check_header_lines_lenient(self, lines: list[str]) -> None:
        first_data_idx = next((i for i, line in enumerate(lines) if not line.startswith("#")), len(lines))

        for i, line in enumerate(lines[first_data_idx:], start=first_data_idx):
            if line.startswith("#"):
                self.logger.warning(
                    "File %s contains a header line found after data has started at line %d. Tolerated in lenient mode.", self.filename, i + 1
                )

        if not any("gff-version" in line for line in lines[:first_data_idx]):
            self.logger.warning("File %s is missing GFF version declaration. Tolerated in lenient mode.", self.filename)

    def _normalize_lenient_columns(self, raw_line: str, line_number: int) -> list[str] | None:
        columns = raw_line.strip().split("\t")

        if len(columns) < 5:
            self.logger.error(
                "File %s contains a malformed GFF row at line %d with fewer than 5 tab-separated columns: %s",
                self.filename,
                line_number,
                raw_line.strip(),
            )
            return None

        if len(columns) < GffColumns.number_of_columns():
            columns += ["."] * (GffColumns.number_of_columns() - len(columns))
            self.logger.warning(
                "File %s contains fewer than 9 columns at line %d. Padded missing columns in lenient mode.",
                self.filename,
                line_number,
            )
        elif len(columns) > GffColumns.number_of_columns():
            self.logger.warning(
                "File %s contains more than 9 columns at line %d. Extra columns are ignored in lenient mode.",
                self.filename,
                line_number,
            )
            columns = columns[: GffColumns.number_of_columns()]

        return columns

    def _check_start_end_lenient(self, start: str, end: str, line_number: int) -> None:
        start = start.strip()
        end = end.strip()

        has_start = start not in {"", "."}
        has_end = end not in {"", "."}

        if has_start and not start.isdigit():
            self.logger.error(
                "File %s contains an invalid start at line %d: %s. Start must be a non-negative integer when present.",
                self.filename,
                line_number,
                start,
            )
        if has_end and not end.isdigit():
            self.logger.error(
                "File %s contains an invalid end at line %d: %s. End must be a non-negative integer when present.",
                self.filename,
                line_number,
                end,
            )

        if has_start and has_end and start.isdigit() and end.isdigit() and int(start) > int(end):
            self.logger.error(
                "File %s contains an invalid start-end range at line %d: %s > %s. Start must be less than or equal to end.",
                self.filename,
                line_number,
                start,
                end,
            )

    def _check_data_lines_lenient(self, lines: list[str]) -> None:
        for line_number, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            columns = self._normalize_lenient_columns(line, line_number)
            if columns is None:
                continue

            self._check_start_end_lenient(columns[GffColumns.START.value], columns[GffColumns.END.value], line_number)

    def _check_header_lines(self, lines: list[str]) -> None:
        first_data_idx = next((i for i, line in enumerate(lines) if not line.startswith("#")), len(lines))

        for i, line in enumerate(lines[first_data_idx:], start=first_data_idx):
            if line.startswith("#"):
                self.logger.error("File %s contains a header line found after data has started at line %d", self.filename, i + 1)

        if not any("gff-version" in line for line in lines[:first_data_idx]):
            self.logger.error("File %s is missing required GFF version declaration", self.filename)

    def _check_data_lines(self, lines: list[str]) -> None:
        data_lines = [line for line in lines if not line.startswith("#")]

        for i, line in enumerate(data_lines):
            columns = line.strip().split("\t")
            if len(columns) < GffColumns.number_of_columns():
                columns += ["."] * (GffColumns.number_of_columns() - len(columns))
                self.logger.warning(
                    "File %s contains an invalid number of columns in line %d. Padded the missing columns with placeholders.",
                    self.filename,
                    i + 1,
                )
            elif len(columns) > GffColumns.number_of_columns():
                self.logger.error(
                    "File %s contains an invalid number of columns in line %d: %s, it should be 9: %s",
                    self.filename,
                    i + 1,
                    line.strip(),
                    GffColumns.to_list(),
                )

            self.validate_columns(columns)

    def validate_columns(self, columns: list[str]) -> None:
        """Validates all columns for a single row in a GFF file"""
        self._check_seqid(columns[GffColumns.SEQID.value])
        valid_types = get_valid_types()

        self._check_type(columns[GffColumns.TYPE.value], valid_types)
        self._check_start_end(columns[GffColumns.START.value], columns[GffColumns.END.value])
        self._check_score(columns[GffColumns.SCORE.value])
        self._check_strand(columns[GffColumns.STRAND.value])
        self._check_phase(columns[GffColumns.PHASE.value], columns[GffColumns.TYPE.value])
        self._check_attributes(columns[GffColumns.ATTRIBUTES.value])

    def _check_seqid(self, seqid: str) -> None:
        """seqid must be in: [a-zA-Z0-9.:^*$@!+_?-|]"""
        pattern = r"^[a-zA-Z0-9.:^*$@!+_?-|]+$"
        if not re.match(pattern, seqid.strip()):
            self.logger.error(
                "File %s contains an invalid seqid: %s. Seqid must match the pattern: %s",
                self.filename,
                seqid,
                pattern,
            )

    def _check_type(self, feature_type: str, valid_types: list[str]) -> None:
        """
        type must be a valid SO term.
        Exceptions:
        - If the type contains a single quote, try replacing it with "' " and check again.
        - If the valid type contains a ":", allow a match to either the part before or after the ":".
        """
        lwr_feature_type = feature_type.strip().lower()
        if lwr_feature_type in valid_types:
            return

        # Exception for single quote
        if "'" in lwr_feature_type:
            changed = lwr_feature_type.replace("'", "' ")
            if changed in valid_types:
                return

        # Exception for colon in valid_types
        for vt in valid_types:
            if ":" in vt:
                before, after = vt.split(":", 1)
                if lwr_feature_type in (before, after):
                    return

        # check legacy types
        if lwr_feature_type in deprecated_so_mapping:
            replacement = deprecated_so_mapping[lwr_feature_type]["replacement"]
            assert isinstance(replacement, dict)
            self.logger.warning(
                "File %s contains a deprecated SO term: %s. Consider replacing with '%s' (%s).",
                self.filename,
                feature_type,
                replacement["so_name"],
                replacement["so_id"],
            )
            return

        self.logger.error("File %s contains an invalid type: %s", self.filename, feature_type)

    def _check_start_end(self, start: str, end: str) -> None:
        """
        start and end must be integers.
        start must be less than or equal to end.
        start and end cannot be negative.
        """
        start = start.strip()
        end = end.strip()
        if not start.isdigit():
            self.logger.error(
                "File %s contains an invalid start: %s. Start must be a non-negative integer.",
                self.filename,
                start,
            )
        if not end.isdigit():
            self.logger.error(
                "File %s contains an invalid end: %s. End must be a non-negative integer.",
                self.filename,
                end,
            )
        if start.isdigit() and end.isdigit() and int(start) > int(end):
            self.logger.error(
                "File %s contains an invalid start-end range: %s > %s. Start must be less than or equal to end.",
                self.filename,
                start,
                end,
            )

    def _is_float(self, s: str) -> bool:
        parts = s.split(".")
        if len(parts) == 1:
            return parts[0].isdigit()
        if len(parts) == 2:
            return parts[0].isdigit() and parts[1].isdigit()
        return False

    def _check_score(self, score: str) -> None:
        """score must be a float or '.'"""
        if not self._is_float(score) and score.strip() != ".":
            self.logger.error(
                "File %s contains an invalid score: %s. Score must be a float value or a .",
                self.filename,
                score,
            )

    def _check_strand(self, strand: str) -> None:
        """strand must be one of: +, -, ., ?"""
        strand = strand.strip()
        if strand not in {"+", "-", ".", "?"}:
            self.logger.error(
                "File %s contains an invalid strand: %s. Strand must be one of: +, -, ., ?",
                self.filename,
                strand,
            )

    def _check_phase(self, phase: str, feature_type: str) -> None:
        """
        If phase is a CDS feature, it must be one of: 0, 1, 2.
        For the rest it is a free text field.
        It is optional for non CDS values.
        """
        if feature_type == "CDS":
            if not phase:
                self.logger.error(
                    "File %s contains no phase in a CDS feature. This is required for CDS features.",
                    self.filename,
                )
            if phase not in {"0", "1", "2"}:
                self.logger.error(
                    "File %s contains an invalid phase for CDS: %s. Phases must be one of: 0, 1, 2.",
                    self.filename,
                    phase,
                )

    def _check_attributes(self, attributes: str) -> None:
        """attributes must be a valid GFF attribute string."""
        if not attributes:
            self.logger.error(
                "File %s does not contain attributes. Attributes are required.",
                self.filename,
            )
