"""PFT-specific filesystem errors."""


class PFTError(Exception):
    """Base class for PFT-specific errors."""


class InvalidPathError(PFTError):
    """The supplied path violates a PFT path rule."""
