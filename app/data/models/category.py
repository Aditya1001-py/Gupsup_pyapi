from dataclasses import dataclass
from dataclasses import dataclass, field
from dataclasses_json import LetterCase, dataclass_json
from enum import Enum
from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from ...core.utils import enum_dataclass_json_config
from .base import SoftDeletedEntity, BaseExtendedAttribute
from ...core.base import UniqueId


class CategoryType(SoftDeletedEntity):
    """Model representing category types."""

    __collection__ = "categorytypes"

    title: str = Field(..., description="Title of the category type.")
    description: Optional[str] = Field(
        default=None, description="Description of the category type."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this category type."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this category type.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the category type is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        TITLE = "Title"
        DESCRIPTION = "Description"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"

    class I:
        POSTER_CATEGORY = "64a2aada190f6b77a9305736"
        TEMPLATE_CATEGORY = "656359f4d8f5c60275d1c1e4"
        PANCHAYAT_CHUNAV_CATEGORY = "68e89ef2fac93901c255f962"


class Category(SoftDeletedEntity):
    """Model representing a category with properties and relationships."""

    __collection__ = "categories"

    type_id: UniqueId = Field(..., description="Unique identifier of the category type.")
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the parent category."
    )
    external_id: Optional[UniqueId] = Field(
        default=None, description="External unique identifier for reference."
    )
    title: str = Field(..., description="Title of the category.")
    heading: Optional[str] = Field(
        default=None, description="Heading associated with the category."
    )
    description: Optional[str] = Field(
        default=None, description="Description of the category."
    )
    content: Optional[str] = Field(
        default=None, description="Content associated with the category."
    )
    has_childs: bool = Field(
        default=False, description="Indicates if the category has child categories."
    )
    child_count: int = Field(default=0, description="Number of child categories.")
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for the category."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this category."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this category.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the category is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        TYPE_ID = "TypeId"
        PARENT_ID = "ParentId"
        EXTERNAL_ID = "ExternalId"
        TITLE = "Title"
        HEADING = "Heading"
        DESCRIPTION = "Description"
        CONTENT = "Content"
        HAS_CHILDS = "HasChilds"
        CHILD_COUNT = "ChildCount"
        SORTING_ORDER = "SortingOrder"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class CategoryExtendedAttribute(BaseExtendedAttribute):
    """Represents extended attributes for a category."""

    __collection__ = "categoryextendedattributes"

    class K:
        """
        Central registry for category attribute keys used throughout the application.

        These constants define metadata keys associated with different category types
        (e.g., poster categories, video categories). Keys are grouped by specific
        category type using inner classes.

        Example usage:
            K.PC.IS_POLITICAL → refers to the 'IsPolitical' attribute key for a poster category.

        Extend this class by adding new inner classes for other category types (e.g., VC for VideoCategory).
        """

        class PC:
            """
            Attribute keys specific to PosterCategory (PC).

            These keys are used to define behavior, appearance, and rules for poster categories.
            They may be used in the database, business logic, or frontend rendering.
            """

            IS_POLITICAL = "IsPolitical"
            """
            Marks the category as political. Used to apply filtering or regulatory behavior.
            """

            VISIBILITY_RULE = "VisibilityRule"
            """
            Defines conditional rules that control when and how the category is visible.
            """

            PINNED_POSTER_ID = "PinnedPosterId"
            """
            Stores the ID of a pinned poster in the category. Useful for promoting content.
            """

            ENABLE_POSTER_RANDOM_SORTING = "EnablePosterRandomSorting"
            """
            If set to true, posters in the category will be displayed in random order.
            """

            ICON_IMAGE_URL = "IconImageUrl"
            """
            URL to an image icon representing the poster category, used in the UI.
            """

            ICON_NAME = "IconName"
            """
            Fallback or semantic name of the icon for accessibility or display logic.
            """

            TITLE_HTML = "TitleHtml"
            """
            [Deprecated] HTML content used as the category title. 
            Will be removed in app version 1.1.7. Avoid using in future features.
            """


class PosterCategoryVisibilityRuleType(Enum):
    """
    Enum for poster category visibility rule types.

    Attributes:
        DAY_OF_WEEK (int): Rule based on days like Monday to Sunday.
        BEFORE_DATE (int): Rule applies before a specific date.
        AFTER_DATE (int): Rule applies after a specific date.
        TIME_WINDOW (int): Rule applies within a daily time window.
    """

    DAY_OF_WEEK = 100  # Rule based on days like Mon–Sun
    BEFORE_DATE = 201  # Rule applies before a certain date
    AFTER_DATE = 202  # Rule applies after a certain date
    TIME_WINDOW = 203  # Visible between times in a day


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterCategoryVisibilityRuleModel:
    """
    Model representing a visibility rule for a poster category.

    Attributes:
      value (str | datetime): The value associated with the rule.
        - For DAY_OF_WEEK: string (e.g., "monday")
        - For BEFORE_DATE or AFTER_DATE: datetime value
        - For TIME_WINDOW: string in "HH:MM#HH:MM" format

      type_id (PosterCategoryVisibilityRuleType):
        The rule type determining how the value is interpreted.
    """

    value: str | datetime
    type_id: PosterCategoryVisibilityRuleType = field(
        default=PosterCategoryVisibilityRuleType.DAY_OF_WEEK,
        metadata=enum_dataclass_json_config(PosterCategoryVisibilityRuleType),
    )
