from pydantic import Field
from datetime import datetime, timezone
from .base import BaseEntity


class Locker(BaseEntity):
    """
    Model representing a locker with security information.
    """

    __collection__ = "lockers"

    key: str = Field(..., description="Unique key for the locker.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the locker was created.",
    )
    expired_at: datetime = Field(..., description="Timestamp when the locker expires.")

    class Fields(BaseEntity.Fields):
        """
        Static fields representing field names in PascalCase for the Locker model.
        """

        KEY = "Key"
        CREATED_AT = "CreatedAt"
        EXPIRED_AT = "ExpiredAt"
