"""
Validation function for VCF files.
See: https://github.com/samtools/hts-specs for the VCF file format specification.
This validator supports strict and lenient validation modes.
- Strict mode validates structure, required fields, and cross-references against INFO/FILTER/FORMAT declarations.
- Lenient mode validates core structure and required fields while tolerating declaration cross-reference variation.
It does not check the biological correctness of the variants.
"""

import re
from dataclasses import dataclass
from io import TextIOBase
from string import ascii_letters

from biovalid.domain.enum import ValidationMode
from biovalid.domain.vcf_models import (
    AltField,
    AltTypes,
    FilterField,
    FormatField,
    InfoField,
    VCFHeaders,
)
from biovalid.validators.base import BaseValidator


@dataclass
class VcfSections:
    """Parsed VCF file sections used by strict and lenient validators."""

    top_headers: list[str]
    normal_header: list[str]
    data_lines: list[list[str]]
    line_number: int


class VcfValidator(BaseValidator):
    """Validate VCF files in strict or lenient mode."""

    def _check_first_line(self, line: str) -> bool:
        return line.startswith("##fileformat=VCFv")

    def _read_vcf_sections(self) -> VcfSections | None:
        with self.open_file() as vcf_file:
            assert isinstance(vcf_file, TextIOBase), "File should be opened in text mode"

            first_line = vcf_file.readline()
            if not first_line:
                self.logger.error("VCF file %s is empty", self.filename)
                return None

            if not self._check_first_line(first_line):
                self.logger.error(
                    "File %s does not start with a valid VCF header line: %s. It should start with '##fileformat=VCFv[VERSION]'",
                    self.filename,
                    first_line.strip(),
                )
                return None

            top_headers: list[str] = [first_line.strip()]
            normal_header: list[str] = []
            data_lines: list[list[str]] = []
            line_number = 1

            for line in vcf_file:
                line_number += 1
                line = line.strip()
                if not line:
                    continue
                if line.startswith("##"):
                    top_headers.append(line)
                elif line.startswith("#"):
                    normal_header = line.split("\t")
                else:
                    data_lines.append(line.split("\t"))

        return VcfSections(top_headers=top_headers, normal_header=normal_header, data_lines=data_lines, line_number=line_number)

    def _get_header_field_maps(
        self,
        top_headers: list[str],
        validation_mode: ValidationMode,
    ) -> tuple[dict[str, InfoField], dict[str, FilterField], dict[str, FormatField], dict[str, AltField]]:
        if validation_mode == ValidationMode.STRICT:
            return self._extract_fields(top_headers)
        return ({}, {}, {}, {})

    def _validate_parsed_vcf(
        self,
        top_headers: list[str],
        normal_header: list[str],
        data_lines: list[list[str]],
        line_number: int,
        validation_mode: ValidationMode,
    ) -> None:
        self.validate_top_headers(top_headers)
        self.validate_normal_header(normal_header)
        headers = self._get_headers(normal_header)
        format_header_present = "FORMAT" in headers
        info_tuple = self._get_header_field_maps(top_headers, validation_mode)
        self.validate_data_lines(
            data_lines,
            len(normal_header),
            line_number - len(data_lines),
            info_tuple,
            include_format=format_header_present,
            validation_mode=validation_mode,
        )

    def validate_strict(self) -> None:
        """
        Validate VCF content in strict mode.

        Strict mode enforces:
        - Required VCF fileformat/header presence
        - Column header framing
        - Data row column framing
        - Required basic fields present and parseable
        - Cross-reference checks against INFO/FILTER/FORMAT header declarations

        Validation issues are reported through the logger.
        """
        parsed = self._read_vcf_sections()
        if parsed is None:
            return
        self._validate_parsed_vcf(parsed.top_headers, parsed.normal_header, parsed.data_lines, parsed.line_number, ValidationMode.STRICT)

    def validate_lenient(self) -> None:
        """
        Validate VCF content in lenient mode.

        Lenient mode keeps core structure checks:
        - Required VCF fileformat/header presence
        - Column header framing
        - Data row column framing
        - Required basic fields present and parseable

        It relaxes cross-reference checks against INFO/FILTER/FORMAT
        declarations to tolerate ecosystem variation.
        """
        parsed = self._read_vcf_sections()
        if parsed is None:
            return
        self._validate_parsed_vcf(parsed.top_headers, parsed.normal_header, parsed.data_lines, parsed.line_number, ValidationMode.LENIENT)

    def _parse_key_value_pairs(self, content: str) -> dict[str, str]:
        """Helper method to parse key=value pairs from a VCF header content string."""
        res: dict[str, str] = {}
        # Handles commas inside quotes
        regex_pattern = r"""(?:[^,'"]|"(?:\\.|[^"])*"|'(?:\\.|[^'])*')+"""  # NOSONAR
        for part in re.findall(regex_pattern, content):
            key, value = part.split("=", 1)
            res[key.strip()] = value.strip().replace('"', "").replace("'", "")
        return res

    def _extract_fields(self, headers: list[str]) -> tuple[dict[str, InfoField], dict[str, FilterField], dict[str, FormatField], dict[str, AltField]]:
        info_fields: dict[str, InfoField] = {}
        filter_fields: dict[str, FilterField] = {}
        format_fields: dict[str, FormatField] = {}
        alt_info: dict[str, AltField] = {}

        for line in headers:
            if line.startswith("##INFO="):
                # Extract INFO field details
                content = line[len("##INFO=") :].strip("<>")
                parts = self._parse_key_value_pairs(content)
                info_field = InfoField(
                    id=parts.get("ID", ""),
                    number=parts.get("Number", ""),
                    type=parts.get("Type", ""),
                    description=parts.get("Description", "").strip('"'),
                )
                info_fields[info_field.id] = info_field
            elif line.startswith("##FILTER="):
                # Extract FILTER field details
                content = line[len("##FILTER=") :].strip("<>")
                parts = self._parse_key_value_pairs(content)
                filter_field = FilterField(
                    id=parts.get("ID", ""),
                    description=parts.get("Description", "").strip('"'),
                )
                filter_fields[filter_field.id] = filter_field
            elif line.startswith("##FORMAT="):
                # Extract FORMAT field details
                content = line[len("##FORMAT=") :].strip("<>")
                parts = self._parse_key_value_pairs(content)
                format_field = FormatField(
                    id=parts.get("ID", ""),
                    number=parts.get("Number", ""),
                    type=parts.get("Type", ""),
                    description=parts.get("Description", "").strip('"'),
                )
                format_fields[format_field.id] = format_field
            elif line.startswith("##ALT="):
                # Extract ALT field details
                content = line[len("##ALT=") :].strip("<>")
                parts = self._parse_key_value_pairs(content)
                alt_field = AltField(
                    id=AltTypes(parts.get("ID", "")),
                    description=parts.get("Description", "").strip('"'),
                )
                alt_info[alt_field.id.value] = alt_field

        return info_fields, filter_fields, format_fields, alt_info

    def validate_top_headers(self, headers: list[str]) -> None:
        """Validate top-level VCF headers (##)."""
        for line in headers:
            if not line.startswith("##"):
                self.logger.error(
                    "File %s contains an invalid top-level header line: %s. All top-level headers should start with '##'", self.filename, line
                )

    def validate_normal_header(self, normal_header: list[str]) -> None:
        """Validate the normal column header line (#CHROM ...)."""
        if not normal_header:
            self.logger.error("VCF file %s is missing the required column header line (should start with single #)", self.filename)

        if len(normal_header) < 8:
            self.logger.error("VCF file %s column header has fewer than 8 required columns: %s", self.filename, normal_header)
            return

        required_headers = [header.value for header in VCFHeaders][:8]
        for i, required_header in enumerate(required_headers):
            if normal_header[i].replace("#", "") != required_header:  # Remove leading # from #CHROM
                self.logger.error(
                    f"File %s has an invalid column header at position {i+1}: expected '{required_header}', got '{normal_header[i]}'", self.filename
                )

    def _get_headers(self, normal_header: list[str]) -> list[str]:
        """Helper method to get the list of standard VCF headers."""
        return [header.replace("#", "") for header in normal_header]  # Remove leading # from #CHROM

    def _validate_row_shape(self, data_row: list[str], column_count: int, line_number: int, include_format: bool) -> list[str] | None:
        if not data_row:
            return None

        if data_row[0].startswith("#"):
            self.logger.error(
                f"File %s contains an unexpected header line at line {line_number}: {data_row}. Header lines should only be at the top of the file.",
                self.filename,
            )

        if len(data_row) != column_count:
            self.logger.error(
                (
                    f"File %s contains a data line with {len(data_row)} columns at line {line_number}, "
                    f"but {column_count} columns are expected: {data_row}"
                ),
                self.filename,
            )

        clean_data_row = [col.strip() for col in data_row]
        min_columns = 9 if include_format else 8
        if len(clean_data_row) < min_columns:
            self.logger.error(
                "File %s contains a data line with fewer than %d columns at line %d: %s",
                self.filename,
                min_columns,
                line_number,
                data_row,
            )
            return None

        return clean_data_row

    def _validate_required_row_fields(self, clean_data_row: list[str], line_number: int, validation_mode: ValidationMode) -> None:
        """Validate required site-level VCF fields CHROM..QUAL."""
        self.validate_chrom(clean_data_row[0], line_number)
        self.validate_pos(clean_data_row[1], line_number)
        self.validate_id(clean_data_row[2], line_number)
        self.validate_ref(clean_data_row[3], line_number, validation_mode)
        self.validate_alt(clean_data_row[4], line_number, validation_mode)
        self.validate_qual(clean_data_row[5], line_number)

    def _classify_allele_chars(self, allele: str, validation_mode: ValidationMode = ValidationMode.LENIENT) -> tuple[list[str], list[str]]:
        if validation_mode == ValidationMode.STRICT:
            invalid_chars = [c for c in allele if c.upper() not in "ACGTN" and c not in ascii_letters + "-" + "*"]
            ambiguous_chars = [c for c in allele if c in ascii_letters + "-" + "*" and c.upper() not in "ACGTN"]
            return invalid_chars, ambiguous_chars

        # This should also incluse '<*>', '<DEL>', '<INS>', '<DUP>', '<INV>', '<CNV>', '<DUP:TANDEM>', '<DEL:ME>', '<INS:ME>'
        valid_chars = set("ACGTNacgtn-*") | set(ascii_letters) | set("<*>") | set(["<" + x + ">" for x in AltTypes.__members__.keys()])

        invalid_chars = [c for c in allele if c not in valid_chars]

        ambiguous_chars = [c for c in allele if c in ascii_letters + "-" + "*" and c.upper() not in "ACGTN"]
        return invalid_chars, ambiguous_chars

    def _report_allele_issue_vectors(
        self,
        invalid_chars: list[str],
        ambiguous_chars: list[str],
        value: str,
        line_number: int,
        column_name: str,
    ) -> None:
        if not invalid_chars and not ambiguous_chars:
            return
        if not [c for c in invalid_chars if c not in ascii_letters + "-" + "*"]:
            self.logger.warning("File %s contains ambiguous bases in %s column at line %d: '%s'", self.filename, column_name, line_number, value)
            return
        self.logger.error("File %s contains invalid base(s) in %s column at line %d: '%s'", self.filename, column_name, line_number, value)

    def _report_allele_char_issues(
        self, value: str, line_number: int, column_name: str, validation_mode: ValidationMode = ValidationMode.LENIENT
    ) -> None:
        invalid_chars, ambiguous_chars = self._classify_allele_chars(value, validation_mode)
        self._report_allele_issue_vectors(invalid_chars, ambiguous_chars, value, line_number, column_name)

    def _validate_row_cross_references(
        self,
        clean_data_row: list[str],
        line_number: int,
        include_format: bool,
        validation_mode: ValidationMode,
        info_fields: dict[str, InfoField],
        filter_fields: dict[str, FilterField],
        format_fields: dict[str, FormatField],
    ) -> None:
        self.validate_filter(clean_data_row[6], line_number, filter_fields, validation_mode)
        self.validate_info(clean_data_row[7], line_number, info_fields, validation_mode)

        if include_format:
            self.validate_format(clean_data_row[8], line_number, format_fields, validation_mode)
            self.validate_sample_columns(clean_data_row[9:], line_number)
        else:
            self.validate_sample_columns(clean_data_row[8:], line_number)

    def validate_data_lines(
        self,
        data_matrix: list[list[str]],
        column_count: int,
        line_number: int,
        info: tuple[dict[str, InfoField], dict[str, FilterField], dict[str, FormatField], dict[str, AltField]],
        include_format: bool = True,
        validation_mode: ValidationMode = ValidationMode.STRICT,
    ) -> None:
        """Validate VCF data lines."""
        info_fields, filter_fields, format_fields, _alt_info = info

        # Process data lines
        for data_row in data_matrix:
            line_number += 1
            clean_data_row = self._validate_row_shape(data_row, column_count, line_number, include_format)
            if clean_data_row is None:
                continue

            self._validate_required_row_fields(clean_data_row, line_number, validation_mode)
            self._validate_row_cross_references(
                clean_data_row,
                line_number,
                include_format,
                validation_mode,
                info_fields,
                filter_fields,
                format_fields,
            )

    def validate_chrom(self, value: str, line_number: int) -> None:
        """
        Validate chromosome column.
        From the VCF specification: (String, no whitespace permitted, Required).
        """
        if not value:
            self.logger.error("File %s contains an empty CHROM column at line %d", self.filename, line_number)

        if re.search(r"\s", value):  # "\s" matches any whitespace character
            self.logger.error("File %s contains whitespace characters in CHROM column at line %d: '%s'", self.filename, line_number, value)

    def validate_pos(self, value: str, line_number: int) -> None:
        """
        Validate position column.
        From the VCF specification: (Integer, Required).
        """
        if not value:
            self.logger.error("File %s contains an empty POS column at line %d", self.filename, line_number)

        if not value.isdigit():
            self.logger.error(
                "File %s contains a non-integer value in POS column at line %d: '%s', which is type %s",
                self.filename,
                line_number,
                value,
                type(value),
            )

    def validate_id(self, value: str, line_number: int) -> None:
        """
        Validate ID column.
        From the VCF specification: (String, no whitespace or semicolons permitted, Required).
        ID can be '.' for missing, or semicolon-separated list of identifiers
        """
        if not value:
            self.logger.error("File %s contains an empty ID column at line %d", self.filename, line_number)

        # Semicolon is not allowed within the values of the ID because it is used as the separator
        # We only check for whitespace here
        if re.search(r"\s", value):
            self.logger.error("File %s contains whitespace characters in ID column at line %d: '%s'", self.filename, line_number, value)

    def validate_ref(self, value: str, line_number: int, validation_mode: ValidationMode = ValidationMode.LENIENT) -> None:
        """
        Validate reference allele column.
        From the VCF specification: (String, no whitespace permitted, Required).
        Can be '.' for no reference allele, or else should contain valid DNA bases (A, C, G, T, N).
        Not U, also no other IUPAC codes.
        """
        if not value:
            self.logger.error("File %s contains an empty REF column at line %d", self.filename, line_number)
        if value == ".":
            return
        self._report_allele_char_issues(value, line_number, "REF", validation_mode)

    def validate_alt(self, value: str, line_number: int, validation_mode: ValidationMode = ValidationMode.LENIENT) -> None:
        """
        Validate alternative allele column.
        From the VCF specification: (String; no whitespace, commas, or angle-brackets are permitted in the ID String itself)
        Can be '.' for no alternate, or comma-separated alleles
        """
        if not value:
            self.logger.error("File %s contains an empty ALT column at line %d", self.filename, line_number)
        if value == ".":
            return
        alt_alleles = value.split(",")
        if len(alt_alleles) == 0:
            self.logger.error("File %s contains no alleles in ALT column at line %d", self.filename, line_number)

        if any(not allele for allele in alt_alleles):
            self.logger.error("File %s contains empty alleles in ALT column at line %d", self.filename, line_number)
        invalid_chars: list[str] = []
        ambiguous_chars: list[str] = []
        for allele in alt_alleles:
            allele = allele.strip()
            if allele == ".":
                continue
            allele_invalid, allele_ambiguous = self._classify_allele_chars(allele, validation_mode)
            invalid_chars.extend(allele_invalid)
            ambiguous_chars.extend(allele_ambiguous)
        self._report_allele_issue_vectors(invalid_chars, ambiguous_chars, value, line_number, "ALT")

    def validate_qual(self, value: str, line_number: int) -> None:
        """
        Validate quality score column.
        From the VCF specification: (Numeric).
        Phred-scaled quality score or '.' if unknown
        """
        if not value:
            self.logger.error("File %s contains an empty QUAL column at line %d", self.filename, line_number)
        if value == ".":
            return

        # I really dont like using exceptions for control flow but float() is the only way that is this complete
        # think about nan, inf, -inf, 1e10, 1.5 etc.
        try:
            qual_value = float(value)
            if qual_value < 0:
                self.logger.error("File %s contains a negative QUAL value at line %d: '%s'", self.filename, line_number, value)
        except ValueError:
            self.logger.error("File %s contains a non-numeric QUAL value at line %d: '%s'", self.filename, line_number, value)

    def validate_filter(self, value: str, line_number: int, filter_fields: dict[str, FilterField], validation_mode: ValidationMode) -> None:
        """
        Validate filter column.
        From the VCF specification: (String; no whitespace or semicolons permitted in the ID String itself).
        """
        if not value:
            self.logger.error("File %s contains an empty FILTER column at line %d", self.filename, line_number)
        if validation_mode != ValidationMode.STRICT:
            return

        valid_filters = set(filter_fields.keys()).union({"PASS", "."})
        filters = value.split(";")
        for filt in filters:
            filt = filt.strip()
            if filt not in valid_filters:
                self.logger.error(
                    "File %s contains unknown filter '%s' in FILTER column at line %d. All filters must be defined in the header or be 'PASS' or '.'",
                    self.filename,
                    filt,
                    line_number,
                )

    def _validate_info_item_strict(self, item: str, line_number: int, valid_info_keys: set[str]) -> None:
        stripped_item = item.strip()
        if stripped_item == ".":
            return

        if "=" in stripped_item:
            key, _ = stripped_item.split("=", 1)
            self._validate_info_key_strict(key.strip(), line_number, valid_info_keys, is_flag=False)
            return

        self._validate_info_key_strict(stripped_item, line_number, valid_info_keys, is_flag=True)

    def _validate_info_key_strict(self, key: str, line_number: int, valid_info_keys: set[str], is_flag: bool) -> None:
        if key in valid_info_keys:
            return

        if is_flag:
            self.logger.error(
                "File %s contains unknown flag '%s' in INFO column at line %d. All INFO keys must be defined in the header or be '.'",
                self.filename,
                key,
                line_number,
            )
            return

        self.logger.error(
            "File %s contains unknown key '%s' in INFO column at line %d. All INFO keys must be defined in the header or be '.'",
            self.filename,
            key,
            line_number,
        )

    def validate_info(self, value: str, line_number: int, info_fields: dict[str, InfoField], validation_mode: ValidationMode) -> None:
        """
        Validate info column.
        From the VCF specification: (String, no whitespace, semicolons, or equals-signs permitted;
        commas are permitted only as delimiters for lists of values).
        """

        if not value:
            self.logger.error("File %s contains an empty INFO column at line %d", self.filename, line_number)
        if validation_mode != ValidationMode.STRICT:
            return
        if value == "." and info_fields:
            self.logger.error("File %s contains '.' in INFO column at line %d but INFO fields are defined in the header", self.filename, line_number)

        valid_info_keys = set(info_fields.keys()).union({"."})
        for item in value.split(";"):
            self._validate_info_item_strict(item, line_number, valid_info_keys)

    def validate_format(self, value: str, line_number: int, format_fields: dict[str, FormatField], validation_mode: ValidationMode) -> None:
        """
        Validate format column.
        From the VCF specification: (colon-separated alphanumeric String).
        """
        if not value:
            self.logger.error("File %s contains an empty FORMAT column at line %d", self.filename, line_number)
        if validation_mode != ValidationMode.STRICT:
            return

        valid_format_keys = set(format_fields.keys())
        format_keys = value.split(":")
        for key in format_keys:
            key = key.strip()
            if key not in valid_format_keys:
                self.logger.error(
                    "File %s contains unknown key '%s' in FORMAT column at line %d. All FORMAT keys must be defined in the header.",
                    self.filename,
                    key,
                    line_number,
                )

    def validate_sample_columns(self, values: list[str], line_number: int) -> None:
        """Validate sample data columns."""
        for i, value in enumerate(values):
            if not value:
                self.logger.error("File %s contains an empty sample column at line %d, column %d", self.filename, line_number, i + 1)
