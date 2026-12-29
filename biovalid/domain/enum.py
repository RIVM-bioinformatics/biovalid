"""Enumerations for file types and compression types used in bioinformatics."""

from enum import Enum
from pathlib import Path


class ValidationMode(Enum):
    """Enumeration for different validation modes."""

    STRICT = "strict"
    LENIENT = "lenient"

    @classmethod
    def from_bool(cls, strict: bool) -> "ValidationMode":
        """Determine the validation mode based on a boolean flag."""
        return cls.STRICT if strict else cls.LENIENT


class CompressionType(Enum):
    """Enumeration for different compression types based on file extensions."""

    GZIP = ".gz"
    BZIP2 = ".bz2"
    ZIP = ".zip"
    XZ = ".xz"
    BGZF = ".bgzf"
    NOT_COMPRESSED = ""

    @classmethod
    def from_path(cls, path: Path) -> "CompressionType":
        """Determine the compression type based on the file extension."""
        ext = path.suffix.lower()
        for compression_type in cls:
            if ext == compression_type.value:
                return compression_type
        return cls.NOT_COMPRESSED

    @classmethod
    def check_compression_support(cls, path: Path) -> bool:
        """Check if the compression type is one of the supported types for a given file type."""
        supported_compression_types = {cls.GZIP, cls.BGZF, cls.NOT_COMPRESSED}
        return cls.from_path(path) in supported_compression_types


class FileType(Enum):
    """Enumeration for different file types used in bioinformatics, based on extensions."""

    FASTA = [".fasta", ".fa", ".fna", ".faa", ".frn"]
    FASTQ = [".fastq", ".fq"]
    GFF = [".gff", ".gff3"]
    BED = [".bed"]
    VCF = [".vcf"]
    SAM = [".sam"]
    BAM = [".bam"]
    BAI = [".bai"]
    BCF = [".bcf"]
    GENBANK = [".gb", ".gbk", ".genbank"]
    PDB = [".pdb"]
    UNKNOWN = ["UNKNOWN"]

    @classmethod
    def is_compressed(cls, path: Path) -> bool:
        """Check if the file is compressed based on its extension."""
        return CompressionType.from_path(path) != CompressionType.NOT_COMPRESSED

    @classmethod
    def is_binary(cls, path: Path) -> bool:
        """Check if the file is binary based on its extension."""
        binary_extensions = {".bam", ".bcf", ".pdb", ".bai"}
        return FileType.from_path(path).value[0] in binary_extensions

    @classmethod
    def from_path(cls, path: Path) -> "FileType":
        """Determine the file type based on the file extension."""
        if cls.is_compressed(path):
            if len(path.suffixes) < 2:
                return FileType.UNKNOWN
            ext = path.suffixes[-2].lower()
        else:
            ext = path.suffix.lower()
        for file_type in cls:
            if ext in file_type.value:
                return file_type
        return FileType.UNKNOWN


class MagicBytes(Enum):
    """
    Enum for the magic bytes of BAM and BGZF files.
    """

    BAM = b"BAM\x01"
    BGZF = b"\x1f\x8b\x08\x04"
    BGZF_EOF = b"\x1f\x8b\x08\x04\x00\x00\x00\x00\x00\xff\x06\x00\x42\x43\x02\x00\x1b\x00\x03\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    BAI = b"BAI\x01"


class Attributes(Enum):
    """Standard GFF3 attribute keys."""

    ID = "ID"
    NAME = "Name"
    ALIAS = "Alias"
    PARENT = "Parent"
    TARGET = "Target"
    GAP = "Gap"
    DERIVED_FROM = "Derives_from"
    NOTE = "Note"
    DBXREF = "Dbxref"
    ONTOLOGY_TERM = "Ontology_term"
    IS_CIRCULAR = "Is_circular"


class GffColumns(Enum):
    """Standard GFF3 column indices."""

    SEQID = 0
    SOURCE = 1
    TYPE = 2
    START = 3
    END = 4
    SCORE = 5
    STRAND = 6
    PHASE = 7
    ATTRIBUTES = 8

    @classmethod
    def to_list(cls) -> list[str]:
        """Returns a list of column names."""
        return [member.name for member in cls]

    @classmethod
    def number_of_columns(cls) -> int:
        """Returns the number of GFF columns."""
        return len(cls)
