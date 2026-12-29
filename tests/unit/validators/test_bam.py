import logging
from pathlib import Path

import pytest

from biovalid.domain.enum import ValidationMode
from biovalid.validators import BamValidator

happy_bam_path = Path("tests/data/bam/happy.bam")
uncompressed_bam_path = Path("tests/data/bam/uncompressed.bam")


def _assert_validation_error_logged(validator: BamValidator, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        validator.validate_lenient()
    assert any(record.levelname == "ERROR" for record in caplog.records)


def _assert_no_validation_error_logged(validator: BamValidator, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        validator.validate_lenient()
    assert not any(record.levelname == "ERROR" for record in caplog.records)


def test_happy_bam() -> None:
    validator = BamValidator(happy_bam_path)
    validator.validate_lenient()


def test_happy_bam_no_error_logs(caplog: pytest.LogCaptureFixture) -> None:
    _assert_no_validation_error_logged(BamValidator(happy_bam_path), caplog)


def test_uncompressed_bam(caplog: pytest.LogCaptureFixture) -> None:
    validator = BamValidator(uncompressed_bam_path)
    _assert_validation_error_logged(validator, caplog)


def test_strict_mode_not_implemented() -> None:
    validator = BamValidator(happy_bam_path, ValidationMode.STRICT)
    with pytest.raises(NotImplementedError):
        validator.validate()


def test_invalid_magic_number(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    invalid_bam = tmp_path / "invalid.bam"
    invalid_bam.write_bytes(b"INVALID_CONTENT_HERE")
    validator = BamValidator(invalid_bam)
    _assert_validation_error_logged(validator, caplog)


def test_empty_file(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    empty_bam = tmp_path / "empty.bam"
    empty_bam.touch()
    validator = BamValidator(empty_bam)
    _assert_validation_error_logged(validator, caplog)
