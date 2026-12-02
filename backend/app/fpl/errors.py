class FplError(Exception):
    """FPL data could not be used."""


class FplRequestError(FplError):
    """FPL could not be reached or did not answer with 200."""


class FplShapeError(FplError):
    """An FPL response does not have the expected fields."""
