from typing import Annotated

from pydantic import Field

ImageCode = Annotated[
    int,
    Field(
        description=(
            "FPL's code for the Premier League image URL; "
            "0 when the code is unknown, meaning no image"
        )
    ),
]
