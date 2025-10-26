from pydantic import Field
from ....schemas.responses import BaseResponse


class AddFlagRecordResponse(BaseResponse):
    """
    Response model returned after creating a flagged case record.
    Includes a unique case ID and a confirmation message.
    """

    case_id: str = Field(..., description="Unique identifier for the created case")
    message: str = Field(
        default="Your case has been created successfully. We will contact you shortly.",
        description="User-facing message confirming case creation",
    )
