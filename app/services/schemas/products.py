from typing import Optional
from pydantic import BaseModel, Field


class ProductTaxItem(BaseModel):
    id: str = Field(..., description="Unique identifier for the tax item")
    title: str = Field(..., description="Title or name of the tax item")
    percentage: float = Field(..., description="Tax percentage to be applied")
    country_id: Optional[str] = Field(
        default=None, description="Optional country ID the tax is applicable to"
    )
    description: Optional[str] = Field(
        default=None, description="Optional description or note about the tax item"
    )
