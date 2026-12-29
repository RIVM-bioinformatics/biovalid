import logging
from pathlib import Path

import pytest

from biovalid.domain.enum import ValidationMode
from biovalid.validators import FastaValidator

MISSING_HEADER_PATH = Path("tests/data/fasta/missing_header.fasta")
HAPPY_GZ_FASTA_PATH = Path("tests/data/fasta/happy_gz.fasta.gz")
MISSING_HEADER_GZ_FASTA_PATH = Path("tests/data/fasta/missing_header_gz.fasta.gz")


def _assert_error_logged(validator: FastaValidator, caplog: pytest.LogCaptureFixture, method: str) -> None:
    with caplog.at_level(logging.ERROR):
        getattr(validator, method)()
    assert any(record.levelname == "ERROR" for record in caplog.records)


def _assert_no_error_logged(validator: FastaValidator, caplog: pytest.LogCaptureFixture, method: str) -> None:
    with caplog.at_level(logging.ERROR):
        getattr(validator, method)()
    assert not any(record.levelname == "ERROR" for record in caplog.records)


def test_happy_gzip_fasta_strict() -> None:
    FastaValidator(HAPPY_GZ_FASTA_PATH).validate_strict()


def test_happy_gzip_fasta_lenient() -> None:
    FastaValidator(HAPPY_GZ_FASTA_PATH).validate_lenient()


def test_missing_header(caplog: pytest.LogCaptureFixture) -> None:
    _assert_error_logged(FastaValidator(MISSING_HEADER_PATH), caplog, "validate_strict")


def test_missing_header_lenient(caplog: pytest.LogCaptureFixture) -> None:
    _assert_error_logged(FastaValidator(MISSING_HEADER_PATH), caplog, "validate_lenient")


def test_missing_header_gzip_fasta(caplog: pytest.LogCaptureFixture) -> None:
    _assert_error_logged(FastaValidator(MISSING_HEADER_GZ_FASTA_PATH), caplog, "validate_strict")


def test_lenient_tolerates_sequence_characters_strict_rejects(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    fasta_file = tmp_path / "lenient_chars.fasta"
    fasta_file.write_text(">seq1\nACGT123\n")

    _assert_error_logged(FastaValidator(fasta_file), caplog, "validate_strict")
    caplog.clear()
    _assert_no_error_logged(FastaValidator(fasta_file), caplog, "validate_lenient")


def test_lenient_missing_sequence_line_errors(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    fasta_file = tmp_path / "no_sequence.fasta"
    fasta_file.write_text(">seq1\n")
    _assert_error_logged(FastaValidator(fasta_file), caplog, "validate_lenient")


def test_validate_dispatch_lenient_and_strict(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    fasta_file = tmp_path / "dispatch.fasta"
    fasta_file.write_text(">seq1\nACGT123\n")

    _assert_no_error_logged(FastaValidator(fasta_file), caplog, "validate")
    caplog.clear()
    _assert_error_logged(FastaValidator(fasta_file, ValidationMode.STRICT), caplog, "validate")
