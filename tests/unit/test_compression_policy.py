import gzip
from pathlib import Path

import pytest

from biovalid.biovalidator import BioValidator


def test_invalid_file_returns_false_by_default() -> None:
    """Validation should report failure without raising for bad content."""
    validator = BioValidator()
    assert validator.validate_files("tests/data/fasta/missing_header.fasta") is False


def test_invalid_file_raises_when_raise_errors_enabled() -> None:
    """Validation should raise when raise_errors is enabled."""
    validator = BioValidator()
    with pytest.raises(RuntimeError, match="Validation unsuccessful"):
        validator.validate_files("tests/data/fasta/missing_header.fasta", raise_errors=True)
