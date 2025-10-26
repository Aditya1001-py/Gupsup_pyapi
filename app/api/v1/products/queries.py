from typing import Optional, Self
from pydantic import Field, PrivateAttr, model_validator
from ....schemas.queries import ByIdFilter
from ....models.product import Product
from ....models.poster import PosterType
from ....core.utils import parse_enum


class SubscriptionPlansQuery(ByIdFilter):
    """
    Query for fetching template list with caching support.
    """

    __cache_key__ = f"{Product.__name__}:byid:{{0}}:plans:"

    _poster_type: Optional[PosterType] = PrivateAttr(None)

    country_id: str = Field(
        default="64d6c9118312cbbe140a8daf",
        description="Unique identifier for the country.",
    )
    poster_type_id: int = Field(
        default=100, description="Numeric ID representing the type of poster."
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 60 * 60

    @model_validator(mode="after")
    def validate_poster_type(self) -> Self:
        poster_type = parse_enum(PosterType, self.poster_type_id)
        if poster_type is None:
            allowed_types = ", ".join(f"{e.value} ({e.name})" for e in PosterType)
            raise ValueError(
                f"Invalid `poster_type_id`. Must be one of: {allowed_types}."
            )
        self._poster_type = poster_type
        return self

    @property
    def poster_type(self) -> PosterType:
        """
        Access the decoded Base64 data stored in the private attribute.
        """
        if self._poster_type is None:
            raise ValueError(
                "Poster type is not set. Ensure `poster_type_id` is valid and has been validated."
            )
        return self._poster_type
