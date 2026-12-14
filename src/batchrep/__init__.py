"""batchrep: find and replace text in many files at once."""

__version__ = "0.1.0"

from .core import Options, run  # noqa: E402

__all__ = ["Options", "run", "__version__"]
