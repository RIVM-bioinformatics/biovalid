import logging
from pathlib import Path

import pytest

from biovalid.domain.enum import ValidationMode
from biovalid.validators import BaiValidator

happy_bai_path = Path("tests/data/bai/happy.bam.bai")
wrong_magic_bai_path = Path("tests/data/bai/wrong_magic_num.bai")


def _assert_validation_error_logged(validator: BaiValidator, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        validator.validate_lenient()
    assert any(record.levelname == "ERROR" for record in caplog.records)


def _assert_no_validation_error_logged(validator: BaiValidator, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        validator.validate_lenient()
    assert not any(record.levelname == "ERROR" for record in caplog.records)


def test_happy_bai() -> None:
    validator = BaiValidator(happy_bai_path)
    validator.validate_lenient()


def test_happy_bai_no_error_logs(caplog: pytest.LogCaptureFixture) -> None:
    _assert_no_validation_error_logged(BaiValidator(happy_bai_path), caplog)


def test_wrong_magic_number(caplog: pytest.LogCaptureFixture) -> None:
    validator = BaiValidator(wrong_magic_bai_path)
    _assert_validation_error_logged(validator, caplog)


def test_empty_file(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    empty_bai = tmp_path / "empty.bai"
    empty_bai.touch()
    validator = BaiValidator(empty_bai)
    _assert_validation_error_logged(validator, caplog)


def test_invalid_file_content(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    invalid_bai = tmp_path / "invalid.bai"
    invalid_bai.write_text("This is not a valid BAI file")
    validator = BaiValidator(invalid_bai)
    _assert_validation_error_logged(validator, caplog)


def test_strict_mode_not_implemented() -> None:
    validator = BaiValidator(happy_bai_path, ValidationMode.STRICT)
    with pytest.raises(NotImplementedError):
        validator.validate()
