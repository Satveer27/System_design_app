class FplError(Exception):
    """FPL data could not be used."""


class FplRequestError(FplError):
    """FPL could not be reached or did not answer with 200."""


class FplNotFoundError(FplRequestError):
    """FPL answered 404: it has no such resource."""


class FplShapeError(FplError):
    """An FPL response does not have the expected fields."""
