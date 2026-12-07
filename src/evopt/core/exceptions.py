"""Application-specific exceptions."""


class EVOptError(Exception):
    """Base class for expected application errors."""


class NetworkAcquisitionError(EVOptError):
    """Raised when a road network cannot be downloaded or loaded."""


class GraphValidationError(EVOptError):
    """Raised when a road graph is missing required data."""
