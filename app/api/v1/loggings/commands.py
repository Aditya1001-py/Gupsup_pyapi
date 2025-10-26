from typing import Optional, Self
from pydantic import Field, model_validator
from ....schemas.commands import BaseCommand


class AddFFMpegLogCommand(BaseCommand):
    """
    Command to add a new FFmpeg log entry with associated metadata.
    """

    message: str = Field(
        ..., description="Main log message or summary of the FFmpeg error."
    )
    stack_trace: Optional[str] = Field(
        default=None, description="Detailed stack trace or error output, if available."
    )
    poster_id: str = Field(
        ..., description="ID of the poster or video associated with the log."
    )
    category_id: Optional[str] = Field(
        default=None, description="Optional category ID related to the log context."
    )
    state_id: Optional[str] = Field(
        default=None, description="Optional state ID for grouping or filtering."
    )
    party_id: Optional[str] = Field(
        default=None, description="Optional party ID related to the process context."
    )

    @model_validator(mode="after")
    def validate_after(self) -> Self:
        # if not self.category_id and not (self.state_id and self.party_id):
        #     raise ValueError(
        #         "You must provide either `category_id`, or both `state_id` and `party_id`."
        #     )

        # if self.category_id and (self.state_id or self.party_id):
        #     raise ValueError(
        #         "Provide only `category_id` or (`state_id` and `party_id`), not both."
        #     )

        return self
