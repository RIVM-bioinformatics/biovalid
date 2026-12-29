"""Mode-aware unit tests shared across all validators."""

import logging
from pathlib import Path
from typing import Type

import pytest

from biovalid.domain.enum import ValidationMode
from biovalid.validators import (
    BaiValidator,
    BamValidator,
    FastaValidator,
    FastqValidator,
    GffValidator,
    VcfValidator,
)
from biovalid.validators.base import BaseValidator


def _assert_no_error_logs(caplog: pytest.LogCaptureFixture) -> None:
    assert not any(record.levelname == "ERROR" for record in caplog.records)


@pytest.mark.parametrize(
    "validator_class,file_path",
    [
        (FastaValidator, Path("tests/data/fasta/happy.fasta")),
        (FastqValidator, Path("tests/data/fastq/happy.fastq")),
        (BamValidator, Path("tests/data/bam/happy.bam")),
        (BaiValidator, Path("tests/data/bai/happy.bam.bai")),
        (GffValidator, Path("tests/data/gff/gff3_happy.gff3")),
        (VcfValidator, Path("tests/data/vcf/happy.vcf")),
    ],
    ids=lambda item: item.__name__ if isinstance(item, type) else item.name,
)
def test_validate_default_lenient_mode_has_no_errors(
    validator_class: Type[BaseValidator],
    file_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    validator = validator_class(file_path)
    with caplog.at_level(logging.ERROR):
        validator.validate()
    _assert_no_error_logs(caplog)


@pytest.mark.parametrize(
    "validator_class,file_path",
    [
        (FastaValidator, Path("tests/data/fasta/happy.fasta")),
        (FastqValidator, Path("tests/data/fastq/happy.fastq")),
        (GffValidator, Path("tests/data/gff/gff3_happy.gff3")),
        (VcfValidator, Path("tests/data/vcf/happy.vcf")),
    ],
    ids=lambda item: item.__name__ if isinstance(item, type) else item.name,
)
def test_validate_strict_mode_has_no_errors_for_happy_files(
    validator_class: Type[BaseValidator],
    file_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    validator = validator_class(file_path, ValidationMode.STRICT)
    with caplog.at_level(logging.ERROR):
        validator.validate()
    _assert_no_error_logs(caplog)


@pytest.mark.parametrize(
    "validator_class,file_path", [(BamValidator, Path("tests/data/bam/happy.bam")), (BaiValidator, Path("tests/data/bai/happy.bam.bai"))]
)
def test_validate_strict_mode_not_implemented_for_bam_and_bai(validator_class: Type[BaseValidator], file_path: Path) -> None:
    validator = validator_class(file_path, ValidationMode.STRICT)
    with pytest.raises(NotImplementedError):
        validator.validate()
