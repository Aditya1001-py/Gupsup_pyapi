from enum import Enum
from pydantic import Field, ValidationError, field_validator
from typing import Dict, List, Optional, Type, TypeVar, Union
from datetime import datetime, timezone
from dataclasses import dataclass, field
from dataclasses_json import LetterCase, dataclass_json
from ..enums.common import (
    AnimationDirection,
    AnimationEasing,
    AnimationProperty,
    AnimationStrategy,
    AnimationType,
    BackgroundFillType,
    BlurDirection,
    BorderStyle,
    DateValueType,
    DimensionUnit,
    ElementGroupLayout,
    FontStyle,
    FontStyleType,
    FontWeight,
    HorizontalAlignment,
    ImageContentScale,
    ImagePriority,
    ImageType,
    ShapeType,
    TextAlignment,
    TextDecoration,
    TextOverflow,
    VerticalAlignment,
)
from ..core.logging import get_logger
from ..core.utils import enum_dataclass_json_config
from ..core.constants import (
    DARSHAN_CARD_GOD_ELEMENT_KEY,
    DARSHAN_CARD_TITLE_ELEMENT_KEY,
    DARSHAN_CARD_DATE_TEXT_ELEMENT_KEY,
)
from .iconicleader import IconicLeaderImageType
from .base import BaseEntity, DfxBaseModel, SoftDeletedEntity, BaseExtendedAttribute


_LOGGER = get_logger(__name__)

# region Element


class ElementOffset(DfxBaseModel):
    """Element offset in pixels."""

    left: float = Field(default=0, description="Left offset in pixels.")
    top: float = Field(default=0, description="Top offset in pixels.")

    class F:
        LEFT = "Left"
        TOP = "Top"


class ElementPaddingMargin(DfxBaseModel):
    """Element padding values."""

    start: Optional[float] = Field(
        default=None, description="Start edge padding/margin (LTR/RTL aware)."
    )
    end: Optional[float] = Field(
        default=None, description="End edge padding/margin (LTR/RTL aware)."
    )
    top: Optional[float] = Field(default=None, description="Top edge padding/margin.")
    bottom: Optional[float] = Field(
        default=None, description="Bottom edge padding/margin."
    )

    class F:
        START = "Start"
        END = "End"
        TOP = "Top"
        BOTTOM = "Bottom"


class ElementCornerRadius(DfxBaseModel):
    """Corner radius for each element corner."""

    top_start: Optional[float] = Field(
        default=None, description="Top-start corner radius."
    )
    top_end: Optional[float] = Field(default=None, description="Top-end corner radius.")
    bottom_start: Optional[float] = Field(
        default=None, description="Bottom-start corner radius."
    )
    bottom_end: Optional[float] = Field(
        default=None, description="Bottom-end corner radius."
    )

    class F:
        TOP_START = "TopStart"
        TOP_END = "TopEnd"
        BOTTOM_START = "BottomStart"
        BOTTOM_END = "BottomEnd"


class ElementBorder(DfxBaseModel):
    """Element border with radius, color, width, and style."""

    radius: Optional[Union[float, ElementCornerRadius]] = Field(
        default=None, description="Corner radius (single or per-corner)."
    )
    color: Optional[str] = Field(default=None, description="Border color (hex or CSS).")
    width: Optional[float] = Field(
        default=None, description="Border thickness in pixels."
    )
    style_id: int = Field(
        default=BorderStyle.SOLID.value, description="Border style ID."
    )

    @property
    def style(self) -> BorderStyle:
        return BorderStyle(self.style_id)

    @style.setter
    def style(self, value: BorderStyle):
        self.style_id = value.value

    class F:
        RADIUS = "Radius"
        COLOR = "Color"
        WIDTH = "Width"
        STYLE_ID = "StyleId"


class ElementShadow(DfxBaseModel):
    """Element shadow configuration."""

    blur: float = Field(default=4.0, description="Shadow blur in pixels.")
    color: str = Field(
        default="rgba(0, 0, 0, 0.5)", description="Shadow color in RGBA."
    )
    offset: ElementOffset = Field(
        default=ElementOffset(left=0, top=2), description="Shadow offset."
    )

    class F:
        BLUR = "Blur"
        COLOR = "Color"
        OFFSET = "Offset"


class ElementFont(DfxBaseModel):
    """Font configuration."""

    family: Optional[str] = Field(default=None, description="Font family name.")
    size: Optional[int] = Field(default=None, description="Font size in pixels.")
    weight_id: Optional[int] = Field(default=None, description="Font weight ID.")
    style_id: int = Field(default=FontStyle.NORMAL.value, description="Font style ID.")
    url: Optional[str] = Field(default=None, description="Font file URL.")

    @property
    def weight(self) -> Optional[FontWeight]:
        return FontWeight(self.weight_id) if self.weight_id is not None else None

    @weight.setter
    def weight(self, value: FontWeight):
        self.weight_id = value.value

    @property
    def style(self) -> FontStyle:
        return FontStyle(self.style_id)

    @style.setter
    def style(self, value: FontStyle):
        self.style_id = value.value

    class F:
        FAMILY = "Family"
        SIZE = "Size"
        WEIGHT_ID = "WeightId"
        STYLE_ID = "StyleId"
        URL = "Url"


class ElementDimension(DfxBaseModel):
    """Element dimensions and constraints."""

    width: Optional[float] = Field(default=None, description="Element width in pixels.")
    height: Optional[float] = Field(
        default=None, description="Element height in pixels."
    )
    min_width: Optional[float] = Field(default=None, description="Minimum width.")
    min_height: Optional[float] = Field(default=None, description="Minimum height.")
    max_width: Optional[float] = Field(default=None, description="Maximum width.")
    max_height: Optional[float] = Field(default=None, description="Maximum height.")
    aspect_ratio: Optional[str] = Field(
        default=None, description="Aspect ratio (e.g., '16:9')."
    )
    fill_max_width: bool = Field(default=False, description="Fill max available width.")
    fill_max_height: bool = Field(
        default=False, description="Fill max available height."
    )
    auto_scale: bool = Field(default=False, description="Proportional scaling.")
    unit_id: int = Field(
        default=DimensionUnit.PX.value, description="Measurement unit ID."
    )

    @property
    def unit(self) -> DimensionUnit:
        return DimensionUnit(self.unit_id)

    @unit.setter
    def unit(self, value: DimensionUnit):
        self.unit_id = value.value

    class F:
        WIDTH = "Width"
        HEIGHT = "Height"
        MIN_WIDTH = "MinWidth"
        MIN_HEIGHT = "MinHeight"
        MAX_WIDTH = "MaxWidth"
        MAX_HEIGHT = "MaxHeight"
        ASPECT_RATIO = "AspectRatio"
        FILL_MAX_WIDTH = "FillMaxWidth"
        FILL_MAX_HEIGHT = "FillMaxHeight"
        AUTO_SCALE = "AutoScale"
        UNIT_ID = "UnitId"


class ElementAlignment(DfxBaseModel):
    """Element alignment."""

    horizontal_id: Optional[int] = Field(
        default=None, description="Horizontal alignment ID."
    )
    vertical_id: Optional[int] = Field(
        default=None, description="Vertical alignment ID."
    )

    @property
    def horizontal(self) -> Optional[HorizontalAlignment]:
        return (
            HorizontalAlignment(self.horizontal_id)
            if self.horizontal_id is not None
            else None
        )

    @horizontal.setter
    def horizontal(self, value: HorizontalAlignment):
        self.horizontal_id = value.value

    @property
    def vertical(self) -> Optional[VerticalAlignment]:
        return (
            VerticalAlignment(self.vertical_id)
            if self.vertical_id is not None
            else None
        )

    @vertical.setter
    def vertical(self, value: VerticalAlignment):
        self.vertical_id = value.value

    class F:
        HORIZONTAL_ID = "HorizontalId"
        VERTICAL_ID = "VerticalId"


class ElementBackground(DfxBaseModel):
    """Background fill configuration."""

    fill_type_id: Optional[int] = Field(default=None, description="Fill type ID.")
    color: Optional[str] = Field(default=None, description="Background color.")
    gradient: Optional[str] = Field(default=None, description="Linear gradient string.")
    image_url: Optional[str] = Field(default=None, description="Background image URL.")
    image_type_id: Optional[int] = Field(default=None, description="Image type ID.")

    @property
    def fill_type(self) -> Optional[BackgroundFillType]:
        return (
            BackgroundFillType(self.fill_type_id)
            if self.fill_type_id is not None
            else None
        )

    @fill_type.setter
    def fill_type(self, value: BackgroundFillType):
        self.fill_type_id = value.value

    @property
    def image_type(self) -> Optional[ImageType]:
        return ImageType(self.image_type_id) if self.image_type_id is not None else None

    @image_type.setter
    def image_type(self, value: ImageType):
        self.image_type_id = value.value

    class F:
        FILL_TYPE_ID = "FillTypeId"
        COLOR = "Color"
        GRADIENT = "Gradient"
        IMAGE_URL = "ImageUrl"
        IMAGE_TYPE_ID = "ImageTypeId"


class ElementAnimationOffset(DfxBaseModel):
    """Animation offset values."""

    from_x: Optional[float] = Field(default=None, description="Start X offset.")
    from_y: Optional[float] = Field(default=None, description="Start Y offset.")
    to_x: Optional[float] = Field(default=None, description="End X offset.")
    to_y: Optional[float] = Field(default=None, description="End Y offset.")

    class F:
        FROM_X = "FromX"
        FROM_Y = "FromY"
        TO_X = "ToX"
        TO_Y = "ToY"


class ElementAnimation(DfxBaseModel):
    """Animation configuration."""

    type_id: int = Field(
        default=AnimationType.FADE.value, description="Animation type ID."
    )
    direction_id: Optional[int] = Field(
        default=None, description="Animation direction ID."
    )
    easing_id: Optional[int] = Field(default=None, description="Animation easing ID.")
    duration_ms: int = Field(..., description="Duration in milliseconds.")
    delay_ms: int = Field(default=0, description="Start delay in milliseconds.")
    repeat: bool = Field(default=False, description="Repeat animation.")
    offset: Optional[ElementAnimationOffset] = Field(
        default=None, description="Custom offset path."
    )

    @property
    def type(self) -> AnimationType:
        return AnimationType(self.type_id)

    @type.setter
    def type(self, value: AnimationType) -> None:
        self.type_id = value.value

    @property
    def direction(self) -> Optional[AnimationDirection]:
        return (
            AnimationDirection(self.direction_id)
            if self.direction_id is not None
            else None
        )

    @direction.setter
    def direction(self, value: Optional[AnimationDirection]) -> None:
        self.direction_id = value.value if value is not None else None

    @property
    def easing(self) -> Optional[AnimationEasing]:
        return AnimationEasing(self.easing_id) if self.easing_id is not None else None

    @easing.setter
    def easing(self, value: Optional[AnimationEasing]) -> None:
        self.easing_id = value.value if value is not None else None

    class F:
        TYPE_ID = "TypeId"
        DIRECTION_ID = "DirectionId"
        EASING_ID = "EasingId"
        DURATION_MS = "DurationMs"
        DELAY_MS = "DelayMs"
        REPEAT = "Repeat"
        OFFSET = "Offset"


class ElementAnimationKeyframe(DfxBaseModel):
    """Animation keyframe at a timepoint."""

    at_ms: int = Field(..., description="Time in ms for keyframe.")
    properties: Dict[AnimationProperty, Union[int, float]] = Field(
        ..., description="Animation properties at this time."
    )

    class F:
        AT_MS = "AtMs"
        PROPERTIES = "Properties"


class ElementAnimationGroup(DfxBaseModel):
    """Group of animations with strategy."""

    items: List[ElementAnimation] = Field(
        default_factory=list, description="Animation list."
    )
    strategy_id: int = Field(
        default=AnimationStrategy.PARALLEL.value, description="Timing strategy ID."
    )
    repeat_count: Optional[int] = Field(
        default=None, description="Repeat count (-1 = infinite)."
    )
    delay_ms: Optional[int] = Field(
        default=None, description="Delay between animations (sequential)."
    )
    keyframes: Optional[List[ElementAnimationKeyframe]] = Field(
        default=None, description="Custom keyframes."
    )

    @property
    def strategy(self) -> AnimationStrategy:
        return AnimationStrategy(self.strategy_id)

    @strategy.setter
    def strategy(self, value: AnimationStrategy) -> None:
        self.strategy_id = value.value

    class F:
        ITEMS = "Items"
        STRATEGY_ID = "StrategyId"
        REPEAT_COUNT = "RepeatCount"
        DELAY_MS = "DelayMs"
        KEYFRAMES = "Keyframes"


class ElementBlur(DfxBaseModel):
    """Blur effect configuration."""

    radius: float = Field(default=8.0, description="Blur radius in pixels.")
    direction_id: int = Field(
        default=BlurDirection.ALL.value, description="Blur direction ID."
    )
    colors: Optional[Union[str, List[str]]] = Field(
        default=None, description="Single color or list for gradient overlay."
    )
    width: Optional[float] = Field(default=None, description="Blur width boundary.")
    height: Optional[float] = Field(default=None, description="Blur height boundary.")

    @property
    def direction(self) -> BlurDirection:
        return BlurDirection(self.direction_id)

    @direction.setter
    def direction(self, value: BlurDirection) -> None:
        self.direction_id = value.value

    class F:
        RADIUS = "Radius"
        DIRECTION_ID = "DirectionId"
        COLORS = "Colors"
        WIDTH = "Width"
        HEIGHT = "Height"


class ElementTextOutline(DfxBaseModel):
    """Element outline (similar to border) with color and thickness."""

    color: str = Field(..., description="Outline color (hex or CSS).")
    width: float = Field(..., description="Outline thickness in pixels.")

    class F:
        COLOR = "Color"
        WIDTH = "Width"


class ElementType(Enum):
    """
    Enum for element types used in dynamic layout systems.

    Attributes:
        TEXT (int): Text element (e.g., labels, captions, headings).
        ICON (int): Icon element (predefined or custom icons).
        IMAGE (int): Image element (e.g., photos, backgrounds).
        SHAPE (int): Shape element (e.g., rectangle, circle, polygon).
        GROUP (int): Group element that holds multiple child elements.
    """

    TEXT = 100  # Text element (e.g., labels, captions, headings)
    ICON = 101  # Icon element (predefined or custom icons)
    IMAGE = 102  # Image element (e.g., photos, backgrounds)
    SHAPE = 103  # Shape element (e.g., rectangle, circle, polygon)
    GROUP = 104  # Group element that holds multiple child elements


class ElementBase(DfxBaseModel):
    """Base layout, style, and animation properties."""

    key: str = Field(..., description="Unique identifier for this element.")
    type_id: int = Field(..., description="Type of the element.")
    dimension: Optional[ElementDimension] = Field(
        default=None, description="Element size and constraints."
    )
    padding: Optional[ElementPaddingMargin] = Field(
        default=None, description="Content padding."
    )
    margin: Optional[ElementPaddingMargin] = Field(
        default=None, description="Content padding."
    )
    alignment: Optional[ElementAlignment] = Field(
        default=None,
        description="Alignment of the component itself inside the container.",
    )
    content_alignment: Optional[ElementAlignment] = Field(
        default=None,
        description="Alignment of the content inside this component's box.",
    )
    background: Optional[ElementBackground] = Field(
        default=None, description="Background fill."
    )
    offset: Optional[ElementOffset] = Field(
        default=None, description="Left/top offset."
    )
    shadow: Optional[ElementShadow] = Field(default=None, description="Shadow styling.")
    animation: Optional[Union[ElementAnimation, ElementAnimationGroup]] = Field(
        default=None, description="Animation or group."
    )
    rotation: Optional[float] = Field(default=None, description="Rotation in degrees.")
    z_index: Optional[int] = Field(default=None, description="Z-layer stacking.")
    border: Optional[ElementBorder] = Field(default=None, description="Border styling.")
    alpha: Optional[float] = Field(default=None, description="Element opacity (0-1).")
    clickable: bool = Field(default=False, description="Is element clickable.")
    placeholder_url: Optional[str] = Field(
        default=None, description="Placeholder image URL."
    )

    @property
    def type(self) -> ElementType:
        return ElementType(self.type_id)

    @type.setter
    def type(self, value: ElementType):
        self.type_id = value.value

    class F:
        TYPE_ID = "TypeId"
        DIMENSION = "Dimension"
        PADDING = "Padding"
        MARGIN = "Margin"
        ALIGNMENT = "Alignment"
        CONTENT_ALIGNMENT = "ContentAlignment"
        BACKGROUND = "Background"
        OFFSET = "Offset"
        SHADOW = "Shadow"
        ANIMATION = "Animation"
        ROTATION = "Rotation"
        Z_INDEX = "ZIndex"
        BORDER = "Border"
        ALPHA = "Alpha"
        CLICKABLE = "Clickable"
        PLACEHOLDER_URL = "PlaceholderUrl"


class ElementText(ElementBase):
    """Text element configuration."""

    type_id: int = Field(
        default=ElementType.TEXT.value, description="Type of the element."
    )
    text: Optional[str] = Field(default=None, description="Text to display.")
    max_lines: Optional[int] = Field(
        default=None, description="Max lines before truncation."
    )
    overflow_id: Optional[int] = Field(
        default=None, description="Overflow behavior ID."
    )
    soft_wrap: Optional[bool] = Field(
        default=True, description="Wrap text if it exceeds width."
    )
    text_align_id: Optional[int] = Field(default=None, description="Text alignment ID.")
    line_height: Optional[float] = Field(default=None, description="Line height.")
    letter_spacing: Optional[float] = Field(default=None, description="Letter spacing.")
    decoration_id: Optional[int] = Field(
        default=None, description="Text decoration ID."
    )
    font: Optional[ElementFont] = Field(default=None, description="Font styling.")
    color: Optional[str] = Field(default=None, description="Text color (hex or RGBA).")
    outline: Optional[ElementTextOutline] = Field(
        default=None, description="Text outline configuration with color and thickness."
    )

    @property
    def overflow(self) -> Optional[TextOverflow]:
        return TextOverflow(self.overflow_id) if self.overflow_id is not None else None

    @overflow.setter
    def overflow(self, value: TextOverflow) -> None:
        self.overflow_id = value.value

    @property
    def text_align(self) -> Optional[TextAlignment]:
        return (
            TextAlignment(self.text_align_id)
            if self.text_align_id is not None
            else None
        )

    @text_align.setter
    def text_align(self, value: TextAlignment) -> None:
        self.text_align_id = value.value

    @property
    def decoration(self) -> Optional[TextDecoration]:
        return (
            TextDecoration(self.decoration_id)
            if self.decoration_id is not None
            else None
        )

    @decoration.setter
    def decoration(self, value: TextDecoration) -> None:
        self.decoration_id = value.value

    class F(ElementBase.F):
        TEXT = "Text"
        MAX_LINES = "MaxLines"
        OVERFLOW_ID = "OverflowId"
        SOFT_WRAP = "SoftWrap"
        TEXT_ALIGN_ID = "TextAlignId"
        LINE_HEIGHT = "LineHeight"
        LETTER_SPACING = "LetterSpacing"
        DECORATION_ID = "DecorationId"
        FONT = "Font"
        COLOR = "Color"
        OUTLINE = "Outline"


class ElementImage(ElementBase):
    """Image element configuration."""

    type_id: int = Field(
        default=ElementType.IMAGE.value, description="Type of the element."
    )
    url: Optional[str] = Field(default=None, description="Image URL.")
    image_type_id: int = Field(
        default=ImageType.NORMAL.value, description="Image type ID."
    )
    content_scale_id: int = Field(
        default=ImageContentScale.FIT.value, description="Image scaling mode ID."
    )
    tint: Optional[str] = Field(default=None, description="Tint color.")
    blur: Optional[ElementBlur] = Field(default=None, description="Blur effect.")
    bg_overlay: bool = Field(default=False, description="Use background as overlay.")

    @property
    def image_type(self) -> ImageType:
        return ImageType(self.image_type_id)

    @image_type.setter
    def image_type(self, value: ImageType) -> None:
        self.image_type_id = value.value

    @property
    def content_scale(self) -> ImageContentScale:
        return ImageContentScale(self.content_scale_id)

    @content_scale.setter
    def content_scale(self, value: ImageContentScale) -> None:
        self.content_scale_id = value.value

    class F(ElementBase.F):
        URL = "Url"
        IMAGE_TYPE_ID = "ImageTypeId"
        CONTENT_SCALE_ID = "ContentScaleId"
        TINT = "Tint"
        BLUR = "Blur"
        BG_OVERLAY = "BgOverlay"


class ElementIcon(ElementBase):
    """Icon element with optional image or name."""

    type_id: int = Field(
        default=ElementType.ICON.value, description="Type of the element."
    )
    name: Optional[str] = Field(default=None, description="Predefined icon name.")
    image_url: Optional[str] = Field(
        default=None, description="Custom image URL for icon."
    )
    tint: Optional[str] = Field(default=None, description="Icon tint color.")
    scale: Optional[float] = Field(default=None, description="Icon scale factor.")

    class F(ElementBase.F):
        NAME = "Name"
        IMAGE_URL = "ImageUrl"
        TINT = "Tint"
        SCALE = "Scale"


class ElementShape(ElementBase):
    """Drawable shape element."""

    type_id: int = Field(
        default=ElementType.SHAPE.value, description="Type of the element."
    )
    shape_type_id: int = Field(..., description="Shape type ID.")
    sides: Optional[int] = Field(
        default=None, description="Number of sides (for polygons)."
    )
    path_data: Optional[str] = Field(default=None, description="Custom SVG path data.")

    @property
    def shape_type(self) -> ShapeType:
        return ShapeType(self.shape_type_id)

    @shape_type.setter
    def shape_type(self, value: ShapeType) -> None:
        self.shape_type_id = value.value

    class F(ElementBase.F):
        SHAPE_TYPE_ID = "ShapeTypeId"
        SIDES = "Sides"
        PATH_DATA = "PathData"


class ElementGroup(ElementBase):
    """Group of elements with layout and alignment."""

    type_id: int = Field(
        default=ElementType.GROUP.value, description="Type of the element."
    )
    layout_id: int = Field(
        default=ElementGroupLayout.ROW.value, description="Layout direction ID."
    )
    spacing: Optional[float] = Field(
        default=None, description="Spacing between children."
    )
    children: List[
        Union[ElementText, ElementIcon, ElementShape, ElementImage, "ElementGroup"]
    ] = Field(default_factory=list, description="Child elements.")
    clip_children: bool = Field(default=False, description="Clip overflow.")
    justify_content_id: Optional[int] = Field(
        default=None, description="Children horizontal alignment ID."
    )
    align_items_id: Optional[int] = Field(
        default=None, description="Children vertical alignment ID."
    )

    @property
    def layout(self) -> ElementGroupLayout:
        return ElementGroupLayout(self.layout_id)

    @layout.setter
    def layout(self, value: ElementGroupLayout) -> None:
        self.layout_id = value.value

    @property
    def justify_content(self) -> Optional[HorizontalAlignment]:
        return (
            HorizontalAlignment(self.justify_content_id)
            if self.justify_content_id is not None
            else None
        )

    @justify_content.setter
    def justify_content(self, value: HorizontalAlignment) -> None:
        self.justify_content_id = value.value

    @property
    def align_items(self) -> Optional[VerticalAlignment]:
        return (
            VerticalAlignment(self.align_items_id)
            if self.align_items_id is not None
            else None
        )

    @align_items.setter
    def align_items(self, value: VerticalAlignment) -> None:
        self.align_items_id = value.value

    @field_validator("children", mode="before")
    @classmethod
    def parse_children(cls, value):
        if not isinstance(value, list):
            return value
        TYPE_CLS_MAP = {
            ElementType.TEXT: ElementText,
            ElementType.IMAGE: ElementImage,
            ElementType.ICON: ElementIcon,
            ElementType.SHAPE: ElementShape,
            ElementType.GROUP: ElementGroup,
        }

        def _map(child: Union[dict, ElementBase]) -> ElementBase:
            if not isinstance(child, dict):
                return child
            try:
                type_enum = ElementType(child.get(ElementBase.F.TYPE_ID))
                type_cls = TYPE_CLS_MAP.get(type_enum, ElementBase)
                return type_cls(**child)
            except Exception as e:
                raise ValueError(f"Invalid child element: {e}")

        return [_map(item) for item in value]

    class F(ElementBase.F):
        LAYOUT_ID = "LayoutId"
        SPACING = "Spacing"
        CHILDREN = "Children"
        CLIP_CHILDREN = "ClipChildren"
        JUSTIFY_CONTENT_ID = "JustifyContentId"
        ALIGN_ITEMS_ID = "AlignItemsId"


ELEMENT_UNION = Union[
    ElementText, ElementImage, ElementIcon, ElementShape, ElementGroup
]

TELEMENT = TypeVar("TELEMENT", bound=ElementBase)


class ElementFactory:

    @staticmethod
    def from_json(typ: Type[TELEMENT], json_str: str) -> Optional[TELEMENT]:
        """
        Parses a JSON string and returns an instance of the specified Pydantic model.
        Returns None if validation fails.
        """
        try:
            return typ.model_validate_json(json_str)
        except (ValidationError, ValueError, TypeError):
            _LOGGER.exception("ElementFactory model validation error.")
            return None


# endregion

# region Poster


class PosterType(Enum):
    """
    Enumeration of poster content types.

    Attributes:
        PHOTO (int): Represents a photo-based poster.
        VIDEO (int): Represents a video-based poster.
    """

    PHOTO = 100
    VIDEO = 101


class PosterVideoStreamType(Enum):
    """
    Enumeration of supported video stream formats.

    Attributes:
        M3U8 (int): HLS adaptive bitrate streaming format (playlist-based).
        MP4 (int): Standard MP4 progressive download or streaming format.
    """

    M3U8 = 100
    MP4 = 101


class PosterVideoStreamQuality(Enum):
    """
    Enumeration of video stream quality levels.

    Attributes:
        LOW (int): Low quality stream (typically smallest resolution/bitrate).
        MEDIUM (int): Medium quality stream (balanced size and quality).
        HIGH (int): High quality stream (above medium but below HD).
        HD720 (int): High-definition stream at 1280x720 resolution.
        HD1080 (int): Full HD stream at 1920x1080 resolution.
    """

    LOW = 100
    MEDIUM = 101
    HIGH = 102
    HD720 = 200
    HD1080 = 201


class PosterVideoStream(DfxBaseModel):
    """Represents a video stream with metadata."""

    url: str = Field(..., description="Direct URL to the video stream.")
    type_id: int = Field(
        ..., description="Numeric stream type ID (see PosterVideoStreamType)."
    )
    quality_id: int = Field(
        ..., description="Numeric quality level ID (see PosterVideoStreamQuality)."
    )
    width: int = Field(..., description="Width of the video in pixels.")
    height: int = Field(..., description="Height of the video in pixels.")

    @property
    def type(self) -> PosterVideoStreamType:
        """Return the stream type as an enum."""
        return PosterVideoStreamType(self.type_id)

    @type.setter
    def type(self, _type: PosterVideoStreamType):
        """Set the stream type using the enum."""
        self.type_id = _type.value

    @property
    def quality(self) -> PosterVideoStreamQuality:
        """Return the video stream quality as an enum."""
        return PosterVideoStreamQuality(self.quality_id)

    @quality.setter
    def quality(self, _quality: PosterVideoStreamQuality):
        """Set the stream quality using the enum."""
        self.quality_id = _quality.value

    class F:
        """Field constants for database operations or references."""

        URL = "Url"
        TYPE_ID = "TypeId"
        QUALITY_ID = "QualityId"
        WIDTH = "Width"
        HEIGHT = "Height"


class Poster(SoftDeletedEntity):
    """Model representing a poster with properties and relationships."""

    __collection__ = "posters"

    title: str = Field(..., description="Title of the poster.")
    type_id: int = Field(default=PosterType.PHOTO.value, description="Type of poster.")
    description: Optional[str] = Field(
        default=None, description="Description of the poster."
    )
    poster_url: Optional[str] = Field(
        default=None, description="URL associated with the poster content."
    )
    video_url: Optional[str] = Field(
        default=None, description="Primary video file URL, if the poster is a video."
    )
    video_download_url: Optional[str] = Field(
        default=None, description="Direct download link for the video, if applicable."
    )
    video_streams: Optional[List[PosterVideoStream]] = Field(
        default=None,
        description="Available video streams with different qualities and formats.",
    )
    is_private: bool = Field(
        default=False, description="Indicates if the poster is private."
    )
    allow_iconic_leaders: bool = Field(
        default=False, description="Indicates whether iconic leader images are allowed."
    )
    iconic_leaders_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of iconic leader images that can be included.",
    )
    iconic_leaders_image_type_id: Optional[int] = Field(
        default=None, description="Type of iconic leader images allowed."
    )
    template_ids: Optional[List[str]] = Field(
        default=None, description="List of associated template IDs."
    )
    language_ids: Optional[List[str]] = Field(
        default=None, description="List of associated language IDs."
    )
    is_premium: bool = Field(
        default=True,
        description="Indicates whether the poster is accessible only to premium members.",
    )
    edit_separately: bool = Field(
        default=False, description="If true, the poster can be edited independently."
    )
    width_px: Optional[float] = Field(
        default=None, description="Rendered width of the poster in pixels (optional)."
    )
    height_px: Optional[float] = Field(
        default=None, description="Rendered height of the poster in pixels (optional)."
    )
    total_size: int = Field(
        default=0, description="Total file size of the poster (in bytes)."
    )
    view_count: int = Field(
        default=0, description="Number of times the poster has been viewed."
    )
    download_count: int = Field(
        default=0, description="Number of times the poster has been downloaded."
    )
    share_count: int = Field(
        default=0, description="Number of times the poster has been shared."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the poster was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this poster."
    )
    is_published: bool = Field(
        default=False, description="Indicates if the poster is published."
    )
    published_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the poster was published."
    )
    published_by: Optional[str] = Field(
        default=None, description="Identifier of the user who published this poster."
    )
    expired_at: Optional[datetime] = Field(
        default=None, description="When the poster visibility expires."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the poster was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this poster.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the poster is active."
    )
    mark_political: bool = Field(
        default=False, description="Inlcude this in political."
    )

    @property
    def poster_type(self) -> PosterType:
        """Return the poster type as an enum."""
        return PosterType(self.type_id)

    @poster_type.setter
    def poster_type(self, _type: PosterType):
        """Set the poster type using an enum."""
        self.type_id = _type.value

    @property
    def iconic_leaders_image_type(self) -> Optional[IconicLeaderImageType]:
        """Return the iconic leader image type as an enum, if set."""
        if self.iconic_leaders_image_type_id is not None:
            return IconicLeaderImageType(self.iconic_leaders_image_type_id)
        return None

    @iconic_leaders_image_type.setter
    def iconic_leaders_image_type(
        self, image_type: Optional[IconicLeaderImageType] = None
    ):
        """Set the iconic leader image type using an enum, or clear if None."""
        self.iconic_leaders_image_type_id = image_type.value if image_type else None

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        TITLE = "Title"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        POSTER_URL = "PosterUrl"
        VIDEO_URL = "VideoUrl"
        VIDEO_DOWNLOAD_URL = "VideoDownloadUrl"
        VIDEO_STREAMS = "VideoStreams"
        IS_PRIVATE = "IsPrivate"
        ALLOW_ICONIC_LEADERS = "AllowIconicLeaders"
        ICONIC_LEADERS_LIMIT = "IconicLeadersLimit"
        ICONIC_LEADERS_IMAGE_TYPE = "IconicLeadersImageType"
        TEMPLATE_IDS = "TemplateIds"
        LANGUAGE_IDS = "LanguageIds"
        IS_PREMIUM = "IsPremium"
        EDIT_SEPARATELY = "EditSeparately"
        WIDTH_PX = "WidthPx"
        HEIGHT_PX = "HeightPx"
        TOTAL_SIZE = "TotalSize"
        VIEW_COUNT = "ViewCount"
        DOWNLOAD_COUNT = "DownloadCount"
        SHARE_COUNT = "ShareCount"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        EXPIRED_AT = "ExpiredAt"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
        MARK_POLITICAL = "MarkPolitical"


class PosterExtendedAttribute(BaseExtendedAttribute):

    __collection__ = "posterextendedattributes"

    class Keys:
        THUMBNAIL_URL = "ThumbnailUrl"
        FINAL_IMAGE_URL = "FinalImageUrl"
        TEMPLATE_CONFIG = "TemplateConfig"
        POSTER_ELEMENT = "PosterElement"
        POLITICAL_CONFIG = "PoliticalConfig"
        DATE_TAG_CONFIG = "DateTagConfig"
        DARSHAN_CONFIG = "DarshanConfig"


class PosterCategoryMap(SoftDeletedEntity):
    """Model representing the association between a poster and a category."""

    __collection__ = "postercategories"

    poster_id: str = Field(..., description="ID of the poster.")
    category_id: str = Field(..., description="ID of the category.")
    is_published: bool = Field(
        default=False, description="Indicates if the poster is published."
    )
    published_at: Optional[datetime] = Field(
        default=None, description="When the poster was published under this mapping."
    )
    published_by: Optional[str] = Field(
        default=None, description="User who published the poster under this mapping."
    )
    expired_at: Optional[datetime] = Field(
        default=None,
        description="When the poster visibility under this mapping expires.",
    )
    language_ids: Optional[List[str]] = Field(
        default=None, description="List of associated language IDs."
    )
    is_active: bool = Field(default=True, description="Whether the mapping is active.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When the mapping was created.",
    )
    created_by: str = Field(..., description="User who created the mapping.")
    modified_at: Optional[datetime] = Field(
        default=None, description="When the mapping was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified the mapping."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field names for reference or query building."""

        POSTER_ID = "PosterId"
        CATEGORY_ID = "CategoryId"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        EXPIRED_AT = "ExpiredAt"
        LANGUAGE_IDS = "LanguageIds"
        IS_ACTIVE = "IsActive"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class PosterComponentType(Enum):
    """
    Enum for poster element types.

    Attributes:
        DATE_TAG (int): Date tag element (e.g., formatted date badges).
        PARTY_LOGO (int): Party logo element (e.g., official symbols).
        DARSHAN_CARD (int): Darshan card element (e.g., visit ID, barcode).
        CUSTOM (int): Custom or user-defined poster element.
    """

    DATE_TAG = 101  # Date tag element (e.g., formatted date badges)
    PARTY_LOGO = 102  # Party logo element (e.g., official symbols)
    DARSHAN_CARD = 103  # Darshan card element (e.g., visit ID, barcode)
    CUSTOM = 100


class PosterComponent(SoftDeletedEntity):
    __collection__ = "postercomponents"

    type_id: int = Field(
        ..., description="Identifier for the type/category of this poster component."
    )
    element_type_id: int = Field(
        default=ElementType.GROUP.value,
        description="Indicates the type of element (text, image, icon, etc.).",
    )
    text_element: Optional[ElementText] = Field(
        default=None, description="Text element data if element_type_id is TEXT."
    )
    icon_element: Optional[ElementIcon] = Field(
        default=None, description="Icon element data if element_type_id is ICON."
    )
    image_element: Optional[ElementImage] = Field(
        default=None, description="Image element data if element_type_id is IMAGE."
    )
    shape_element: Optional[ElementShape] = Field(
        default=None, description="Shape element data if element_type_id is SHAPE."
    )
    group_element: Optional[ElementGroup] = Field(
        default=None, description="Group element data if element_type_id is GROUP."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the component was created.",
    )
    created_by: str = Field(
        ..., description="User ID of the creator of this component."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the component was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="User ID of the person who last modified this component.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the component is currently active and usable.",
    )

    @property
    def type(self) -> PosterComponentType:
        return PosterComponentType(self.type_id)

    @type.setter
    def type(self, value: PosterComponentType) -> None:
        self.type_id = value.value

    @property
    def element_type(self) -> ElementType:
        return ElementType(self.element_type_id)

    @element_type.setter
    def element_type(self, value: ElementType) -> None:
        self.element_type_id = value.value

    class F(SoftDeletedEntity.Fields):
        TYPE_ID = "TypeId"
        ELEMENT_TYPE_ID = "ElementTypeId"
        TEXT_ELEMENT = "TextElement"
        ICON_ELEMENT = "IconElement"
        IMAGE_ELEMENT = "ImageElement"
        SHAPE_ELEMENT = "ShapeElement"
        GROUP_ELEMENT = "GroupElement"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class PosterElementType(Enum):
    """
    Enum for types of poster elements.

    Attributes:
        NORMAL (int): A standard poster element (e.g., text, image, etc.).
        COMPONENT (int): A reusable poster component (e.g., grouped layout or widget).
    """

    NORMAL = 101  # A standard poster element
    COMPONENT = 102  # A reusable poster component


class PosterElement(SoftDeletedEntity):
    __collection__ = "posterelements"

    type_id: int = Field(
        ...,
        description="Specifies whether the poster element is NORMAL or COMPONENT (see PosterElementType enum).",
    )
    poster_id: str = Field(..., description="ID of the associated poster.")
    title: Optional[str] = Field(
        default=None, description="Title of the poster element."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the poster element."
    )
    element_key: Optional[str] = Field(
        default=None, description="Unique key identifying the element."
    )  # deprecated
    element_type_id: Optional[int] = Field(
        default=None, description="Type ID of the element (e.g., TEXT, IMAGE, etc.)."
    )
    component_id: Optional[str] = Field(
        default=None, description="Component ID if linked to a reusable component."
    )
    component_type_id: Optional[int] = Field(
        default=None,
        description="Type ID of the linked component (see PosterComponentType).",
    )
    component_customized: Optional[bool] = Field(
        default=None,
        description="True if the component is customized specifically for this poster.",
    )
    component_element: Optional[ELEMENT_UNION] = Field(
        default=None,
        description="Component element, which can be text, image, group, or other supported types.",
    )  # deprecated
    is_template_element: bool = Field(
        default=False,
        description="Indicates whether this element is intended to be used in a template.",
    )
    text_element: Optional[ElementText] = Field(
        default=None, description="Text element associated with this poster element."
    )
    image_element: Optional[ElementImage] = Field(
        default=None, description="Image element associated with this poster element."
    )
    icon_element: Optional[ElementIcon] = Field(
        default=None, description="Icon element associated with this poster element."
    )
    shape_element: Optional[ElementShape] = Field(
        default=None, description="Shape element associated with this poster element."
    )
    group_element: Optional[ElementGroup] = Field(
        default=None, description="Group element associated with this poster element."
    )
    clickable: bool = Field(
        default=False,
        description="Indicates if the element is interactive or clickable.",
    )  # deprecated
    is_active: bool = Field(
        default=True,
        description="True if the element is active and should be displayed.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when this element was created.",
    )
    created_by: str = Field(..., description="User who created this element.")
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when this element was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified this element."
    )

    # ----- Enum Accessors -----

    @property
    def type(self) -> PosterElementType:
        return PosterElementType(self.type_id)

    @type.setter
    def type(self, value: PosterElementType) -> None:
        self.type_id = value.value

    @property
    def element_type(self) -> Optional[ElementType]:
        return (
            ElementType(self.element_type_id)
            if self.element_type_id is not None
            else None
        )

    @element_type.setter
    def element_type(self, value: Optional[ElementType]) -> None:
        self.element_type_id = value.value if value is not None else None

    @property
    def component_type(self) -> Optional[PosterComponentType]:
        return (
            PosterComponentType(self.component_type_id)
            if self.component_type_id is not None
            else None
        )

    @component_type.setter
    def component_type(self, value: Optional[PosterComponentType]) -> None:
        self.component_type_id = value.value if value is not None else None

    # ----- Field Constants -----

    class F(SoftDeletedEntity.Fields):
        TYPE_ID = "TypeId"
        POSTER_ID = "PosterId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        ELEMENT_KEY = "ElementKey"  # deprecated
        ELEMENT_TYPE_ID = "ElementTypeId"
        COMPONENT_ID = "ComponentId"
        COMPONENT_TYPE_ID = "ComponentTypeId"
        COMPONENT_CUSTOMIZED = "ComponentCustomized"
        COMPONENT_ELEMENT = "ComponentElement"  # deprecated
        IS_TEMPLATE_ELEMENT = "IsTemplateElement"
        TEXT_ELEMENT = "TextElement"
        ICON_ELEMENT = "IconElement"
        IMAGE_ELEMENT = "ImageElement"
        SHAPE_ELEMENT = "ShapeElement"
        GROUP_ELEMENT = "GroupElement"
        CLICKABLE = "Clickable"  # deprecated
        IS_ACTIVE = "IsActive"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterDateTagConfigModel:
    """
    Configuration model for rendering a date tag in a poster.

    Attributes:
        date_type (DateValueType): Specifies the source of the date, such as PUBLISHED_AT, CREATED_AT, or LOCAL_NOW.
        date_format (str): Format string for displaying the date (e.g., 'dd MM yyyy').
        bg_image_url (Optional[str]): Optional background image URL for styling the date tag.
        allow_toggle (bool): Whether users are allowed to toggle the visibility of the date tag.
    """

    date_type: DateValueType = field(
        default=DateValueType.PUBLISHED_AT,
        metadata=enum_dataclass_json_config(DateValueType),
    )
    date_format: str = "dd MM yyyy"
    bg_image_url: Optional[str] = None
    allow_toggle: bool = True


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterDarshanCardConfigModel:
    """
    Configuration model for a Darshan poster card, specifying how deity-related content
    such as the god name, title, and date should be displayed in the template.

    Attributes:
        god (str): Name of the deity to be displayed.
        god_key (str): Element key that maps to the text element for the deity name.
        title (str): Religious title or heading (e.g., 'आज का दर्शन').
        title_key (str): Element key that maps to the text element for the title.
        date_key (str): Element key that maps to the text element for the date.
        date_type (DateValueType): Source of the date value (e.g., CREATED_AT, PUBLISHED_AT, LOCAL_NOW).
        date_format (str): Format pattern to render the date (e.g., 'dd MM yyyy').
    """

    god: str
    god_key: str = DARSHAN_CARD_GOD_ELEMENT_KEY

    title: str = "आज का दर्शन"
    title_key: str = DARSHAN_CARD_TITLE_ELEMENT_KEY

    date_key: str = DARSHAN_CARD_DATE_TEXT_ELEMENT_KEY
    date_type: DateValueType = field(
        default=DateValueType.LOCAL_NOW,
        metadata=enum_dataclass_json_config(DateValueType),
    )
    date_format: str = "dd MM yyyy"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigModel:
    """
    Configuration for customizing the layout and behavior of poster templates.

    Attributes:
        dp_enabled (bool): Whether the display picture should be displayed.
        dp_element_id (Optional[str]): ID of the display picture element.
        dp_priority (Optional[ImagePriority]): Priority rule for selecting display picture variant.

        name_enabled (bool): Whether the name should be displayed.
        name_element_id (Optional[str]): ID of the name element.

        designation_enabled (bool): Whether the designation should be displayed.
        designation_element_id (Optional[str]): ID of the designation element.

        social_link_enabled (bool): Whether social links should be shown.
        social_link_element_id (Optional[str]): ID of the social link element (text/group).
        social_link_container_element_id (Optional[str]): ID of the container holding social links.
        social_link_limit (Optional[int]): Maximum number of social links to show.
        social_link_text_key (Optional[str]): Key prefix for social link text elements.
        social_link_icon_key (Optional[str]): Key prefix for social link icon elements.
        social_link_orders (Optional[List[str]]): Display order of social links by key.
        social_link_icons (Optional[Dict[str, str]]): Mapping of social keys to icon URLs.

        contacts_enabled (bool): Whether contact information should be displayed.
        contacts_phone_element_id (Optional[str]): ID of the phone number element.
        contacts_email_element_id (Optional[str]): ID of the email address element.
        contacts_container_element_id (Optional[str]): ID of the container holding contact info.
        contacts_limit (Optional[int]): Maximum number of contact fields to display.
        contacts_icon_key (Optional[str]): Key prefix for contact icon elements.
        contacts_text_key (Optional[str]): Key prefix for contact text elements.
        contacts_icons (Optional[Dict[str, str]]): Mapping of contact types to icon URLs.

        address_enabled (bool): Whether the address should be shown.
        address_element_id (Optional[str]): ID of the address element.
        address_text_key (Optional[str]): Key for the address text element.
        address_icon_key (Optional[str]): Key for the address icon element.
    """

    dp_enabled: bool = True
    dp_element_id: Optional[str] = None
    dp_priority: Optional[ImagePriority] = field(
        default=None, metadata=enum_dataclass_json_config(ImagePriority)
    )

    name_enabled: bool = True
    name_element_id: Optional[str] = None

    designation_enabled: bool = True
    designation_element_id: Optional[str] = None

    social_link_enabled: bool = True
    social_link_element_id: Optional[str] = None
    social_link_container_element_id: Optional[str] = None
    social_link_limit: Optional[int] = None
    social_link_text_key: Optional[str] = None
    social_link_icon_key: Optional[str] = None
    social_link_orders: Optional[List[str]] = None
    social_link_icons: Optional[Dict[str, str]] = None

    contacts_enabled: bool = True
    contacts_phone_element_id: Optional[str] = None
    contacts_email_element_id: Optional[str] = None
    contacts_container_element_id: Optional[str] = None
    contacts_limit: Optional[int] = None
    contacts_icon_key: Optional[str] = None
    contacts_text_key: Optional[str] = None
    contacts_icons: Optional[Dict[str, str]] = None

    address_enabled: bool = False
    address_element_id: Optional[str] = None
    address_text_key: Optional[str] = None
    address_icon_key: Optional[str] = None


# endregion

# region Poster Template


class PosterTemplateType(Enum):
    """Types of poster templates"""

    GREETING = 100  # Personal or festive greetings
    POLITICAL = 101  # Political campaigns or events
    SANGATHAN = 102  # Organizational or group-related promotions
    BUSINESS = 103  # Business ads or promotions


class PosterTemplateColors(DfxBaseModel):
    """Defines the color configurations for a poster template."""

    name: str = Field(default="#000000", description="Color for the name text.")
    designation: str = Field(
        default="#000000", description="Color for the designation text."
    )
    social_links: str = Field(
        default="#000000", description="Color for social media links."
    )
    contacts: str = Field(default="#000000", description="Color for contact details.")
    phone: str = Field(default="#000000", description="Color for phone text.")
    email: str = Field(default="#000000", description="Color for email text.")
    backgrounds: List[str] = Field(
        default_factory=list, description="List of background colors."
    )
    others: Optional[List[str]] = Field(
        default_factory=list, description="Additional custom colors."
    )

    class Fields:
        """Field constants for database operations or references."""

        NAME = "Name"
        DESIGNATION = "Designation"
        SOCIAL_LINKS = "SocialLinks"
        CONTACTS = "Contacts"
        PHONE = "Phone"
        EMAIL = "Email"
        BACKGROUNDS = "Backgrounds"
        OTHERS = "Others"


class PosterTemplate(SoftDeletedEntity):
    """Model representing a poster template with properties and configurations."""

    __collection__ = "postertemplates"

    title: str = Field(..., description="Title of the poster template.")
    type_id: Optional[int] = Field(
        default=None, description="The type identifier for the poster template."
    )
    description: Optional[str] = Field(
        default=None, description="Description of the poster template."
    )
    name_font_size: int = Field(default=16, description="Font size for the name text.")
    name_font_style_id: int = Field(
        default=FontStyleType.REGULAR.value, description="Font style for the name text."
    )
    designation_font_size: int = Field(
        default=16, description="Font size for the designation text."
    )
    designation_font_style_id: int = Field(
        default=FontStyleType.REGULAR.value,
        description="Font style for the designation text.",
    )
    allow_iconic_leaders: bool = Field(
        default=True, description="Allows the use of iconic leader images."
    )
    iconic_leaders_limit: Optional[int] = Field(
        default=None, description="Maximum number of iconic leaders allowed."
    )
    iconic_leaders_image_type_id: Optional[int] = Field(
        default=None, description="Type of iconic leader images allowed."
    )
    social_media_links_limit: int = Field(
        default=3, description="Maximum number of social media links allowed."
    )
    contact_details_limit: int = Field(
        default=1, description="Maximum number of contact details allowed."
    )
    default_dp_image_size: int = Field(
        default=0, description="Default size for profile display pictures."
    )
    allow_party_logo: bool = Field(
        default=True, description="Allows the inclusion of a party logo."
    )
    template_colors: PosterTemplateColors = Field(
        default_factory=lambda: PosterTemplateColors(),
        description="Color settings for the template.",
    )
    sorting_order: int = Field(
        default=0, description="Sorting order of the poster template."
    )
    allowed_poster_type_ids: Optional[List[int]] = Field(
        default=None, description="A list of allowed poster types for this template."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of template creation.",
    )
    created_by: str = Field(
        ..., description="ID of the user who created this template."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp of the last modification."
    )
    modified_by: Optional[str] = Field(
        default=None, description="ID of the user who last modified this template."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the template is active."
    )

    @property
    def name_font_style(self) -> FontStyleType:
        return FontStyleType(self.name_font_style_id)

    @name_font_style.setter
    def name_font_style(self, style: FontStyleType):
        self.name_font_style_id = style.value

    @property
    def designation_font_style(self) -> FontStyleType:
        return FontStyleType(self.designation_font_style_id)

    @designation_font_style.setter
    def designation_font_style(self, style: FontStyleType):
        self.designation_font_style_id = style.value

    @property
    def iconic_leaders_image_type(self) -> Optional[IconicLeaderImageType]:
        if self.iconic_leaders_image_type_id is not None:
            return IconicLeaderImageType(self.iconic_leaders_image_type_id)
        return None

    @iconic_leaders_image_type.setter
    def iconic_leaders_image_type(
        self, image_type: Optional[IconicLeaderImageType] = None
    ):
        if not image_type:
            self.iconic_leaders_image_type_id = None
            return

        self.iconic_leaders_image_type_id = image_type.value

    @property
    def allowed_poster_types(self) -> Optional[List[PosterType]]:
        if self.allowed_poster_type_ids:
            return [PosterType(x) for x in self.allowed_poster_type_ids]
        return None

    @allowed_poster_types.setter
    def allowed_poster_types(self, poster_types: Optional[List[PosterType]] = None):
        if not poster_types:
            self.allowed_poster_type_ids = None
            return

        self.allowed_poster_type_ids = [x.value for x in poster_types]

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        TITLE = "Title"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        NAME_FONT_SIZE = "NameFontSize"
        NAME_FONT_STYLE_ID = "NameFontStyleId"
        DESIGNATION_FONT_SIZE = "DesignationFontSize"
        DESIGNATION_FONT_STYLE_ID = "DesignationFontStyleId"
        ALLOW_ICONIC_LEADERS = "AllowIconicLeaders"
        ICONIC_LEADERS_LIMIT = "IconicLeadersLimit"
        ICONIC_LEADERS_IMAGE_TYPE = "IconicLeadersImageType"
        SOCIAL_MEDIA_LINKS_LIMIT = "SocialMediaLinksLimit"
        CONTACT_DETAILS_LIMIT = "ContactDetailsLimit"
        DEFAULT_DP_IMAGE_SIZE = "DefaultDpImageSize"
        ALLOW_PARTY_LOGO = "AllowPartyLogo"
        TEMPLATE_COLORS = "TemplateColors"
        SORTING_ORDER = "SortingOrder"
        ALLOWED_POSTER_TYPE_IDS = "AllowedPosterTypeIds"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class PosterTemplateCategory(BaseEntity):
    """Model representing the association between a poster template and a category."""

    __collection__ = "postertemplatecategories"

    template_id: str = Field(..., description="ID of the associated poster template.")
    category_id: str = Field(..., description="ID of the associated category.")

    class Fields(BaseEntity.Fields):
        """Field constants for database operations or references."""

        TEMPLATE_ID = "TemplateId"
        CATEGORY_ID = "CategoryId"


# region Dreprecated (AppVersion: 1.1.7)


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigTextShadowOptionModel:
    blur: Optional[float] = None
    color: Optional[str] = None
    x_offset: Optional[int] = None
    y_offset: Optional[int] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigTextOptionModel:
    font_size: Optional[int] = None
    font_family: Optional[str] = None
    font_weight: Optional[int] = None
    text_alignment: Optional[TextAlignment] = field(
        default=None, metadata=enum_dataclass_json_config(TextAlignment)
    )
    text_color: Optional[str] = None
    letter_spacing: Optional[int] = None
    top_offset: Optional[int] = None
    left_offset: Optional[int] = None
    shadow_enabled: Optional[bool] = None
    shadow_option: Optional[PosterTemplateConfigTextShadowOptionModel] = None
    min_width: Optional[int] = None
    max_width: Optional[int] = None
    multi_line: bool = True


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigProfileImageOptionModel:
    top_offset: Optional[int] = None
    left_offset: Optional[int] = None
    image_size: Optional[int] = None
    border_radius: Optional[int] = None
    border_color: Optional[str] = None
    border_width: Optional[int] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigModelOld:
    profile_option: Optional[PosterTemplateConfigProfileImageOptionModel] = None
    name_option: Optional[PosterTemplateConfigTextOptionModel] = None
    designation_option: Optional[PosterTemplateConfigTextOptionModel] = None


# endregion
# endregion
