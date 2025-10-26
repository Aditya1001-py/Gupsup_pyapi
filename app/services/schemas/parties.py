from pydantic import BaseModel, Field
from typing import List, Optional, Tuple
from ...models.iconicleader import IconicLeaderImageType


class PartyLeaderItem(BaseModel):
    id: str = Field(..., description="Unique identifier for the leader")
    name: Optional[str] = Field(default=None, description="Optional name of the leader")
    images: List[Tuple[IconicLeaderImageType, str]] = Field(
        default_factory=list, description="List of image type and URL tuples"
    )
    is_private: bool = Field(
        default=False, description="Flag to mark the leader as private"
    )
    order: int = Field(default=0, description="Ordering index for sorting leaders")
