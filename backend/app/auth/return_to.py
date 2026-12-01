from app.auth.errors import InvalidReturnToError


def check_return_to(return_to: str) -> str:
    """Accepts only a path on this site, such as `/plans?gameweek=3`."""
    is_site_path = (
        return_to.startswith("/")
        and not return_to.startswith("//")
        and "\\" not in return_to
        and return_to.isprintable()
    )
    if not is_site_path:
        raise InvalidReturnToError
    return return_to
