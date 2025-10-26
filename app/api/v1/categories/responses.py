from pydantic import Field, PrivateAttr
from typing import Optional, List
from ....schemas.responses import BaseResponse


class TimeWindow(BaseResponse):
    start: str = Field(
        ..., description="Start time in HH:mm (24-hour format). Example: '09:00'."
    )
    end: str = Field(
        ..., description="End time in HH:mm (24-hour format). Example: '13:00'."
    )


class CategoryItem(BaseResponse):
    """
    Represents a category with optional time-based visibility windows and support for icon representation.
    """

    _sorting_order: int = PrivateAttr(default=0)

    id: str = Field(..., description="Unique identifier for the category.")
    title: str = Field(..., description="Display title of the category.")
    icon_name: Optional[str] = Field(
        default=None, description="Name of the Material Icon (e.g., 'home', 'movie')."
    )
    icon_image_url: Optional[str] = Field(
        default=None,
        description="URL of a custom icon image. Overrides 'icon_name' if provided.",
    )
    visibility_windows: Optional[List[TimeWindow]] = Field(
        default=None, description="List of time windows when the category is visible."
    )

    @property
    def sorting_order(self) -> int:
        return self._sorting_order

    @sorting_order.setter
    def sorting_order(self, order: Optional[int]) -> None:
        if order is not None and isinstance(order, int):
            self._sorting_order = order
