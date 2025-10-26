from typing import Optional
from pydantic import Field, PrivateAttr
from ....schemas.responses import BaseResponse


class LanguageItem(BaseResponse):
    """
    Represents a language entry with optional icon images and sorting order.
    """

    _sorting_order: int = PrivateAttr(default=0)

    id: str = Field(..., description="Unique identifier for the language.")
    code: str = Field(..., description="Language code (e.g., 'en', 'hi').")
    title: str = Field(..., description="Display title of the language.")
    alt_title: Optional[str] = Field(
        default=None, description="Localized alternative title."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text or emoji representation of the language icon."
    )
    icon_image_url: Optional[str] = Field(
        default=None, description="URL of the inactive icon image."
    )
    active_icon_image_url: Optional[str] = Field(
        default=None, description="URL of the active icon image."
    )
    bg_image_url: Optional[str] = Field(
        default=None, description="Background image URL for the language UI card."
    )

    @property
    def sorting_order(self) -> int:
        return self._sorting_order

    @sorting_order.setter
    def sorting_order(self, order: Optional[int]) -> None:
        if isinstance(order, int):
            self._sorting_order = order
