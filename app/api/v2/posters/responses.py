from datetime import datetime
from pydantic import BaseModel, Field, PrivateAttr, ValidationError
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar, Union
from ....schemas.responses import BaseResponse
from ....models.iconicleader import IconicLeaderImageType
from ....models.poster import (
    ElementAlignment,
    ElementAnimation,
    ElementAnimationGroup,
    ElementAnimationKeyframe,
    ElementAnimationOffset,
    ElementBackground,
    ElementBase,
    ElementBlur,
    ElementBorder,
    ElementCornerRadius,
    ElementDimension,
    ElementFont,
    ElementGroup,
    ElementIcon,
    ElementOffset,
    ElementPaddingMargin,
    ElementShadow,
    ElementShape,
    ElementTextOutline,
    PosterType,
    ElementText,
    ElementImage,
    ElementType,
)
from ....enums.common import (
    AnimationProperty,
    AnimationStrategy,
    BackgroundFillType,
    BlurDirection,
    DateValueType,
    ElementGroupLayout,
    ImageContentScale,
    ShapeType,
    TextAlignment,
    TextDecoration,
    BorderStyle,
    ImageType,
    ImagePriority,
    FontStyle,
    FontWeight,
    DimensionUnit,
    HorizontalAlignment,
    TextOverflow,
    VerticalAlignment,
    AnimationType,
    AnimationDirection,
    AnimationEasing,
)
from ....core.constants import (
    DARSHAN_CARD_GOD_ELEMENT_KEY,
    DARSHAN_CARD_TITLE_ELEMENT_KEY,
    DARSHAN_CARD_DATE_TEXT_ELEMENT_KEY,
)

# region  Element


class ElementOffsetDto(BaseResponse):
    """Defines left and top offset values for an element."""

    left: float = Field(default=0, description="Offset from the left edge in pixels.")
    top: float = Field(default=0, description="Offset from the top edge in pixels.")

    @classmethod
    def from_model(cls, model: ElementOffset) -> "ElementOffsetDto":
        return cls(left=model.left, top=model.top)


class ElementPaddingMarginDto(BaseResponse):
    """Defines padding around an element."""

    start: Optional[float] = Field(
        default=None, description="Padding on the start edge (LTR/RTL aware)."
    )
    end: Optional[float] = Field(
        default=None, description="Padding on the end edge (LTR/RTL aware)."
    )
    top: Optional[float] = Field(default=None, description="Padding on the top edge.")
    bottom: Optional[float] = Field(
        default=None, description="Padding on the bottom edge."
    )

    @classmethod
    def from_model(cls, model: ElementPaddingMargin) -> "ElementPaddingMarginDto":
        return cls(start=model.start, end=model.end, top=model.top, bottom=model.bottom)


class ElementCornerRadiusDto(BaseResponse):
    """Defines corner radius values for each corner of an element."""

    top_start: Optional[float] = Field(
        default=None, description="Radius for the top-start corner."
    )
    top_end: Optional[float] = Field(
        default=None, description="Radius for the top-end corner."
    )
    bottom_start: Optional[float] = Field(
        default=None, description="Radius for the bottom-start corner."
    )
    bottom_end: Optional[float] = Field(
        default=None, description="Radius for the bottom-end corner."
    )

    @classmethod
    def from_model(cls, model: ElementCornerRadius) -> "ElementCornerRadiusDto":
        return cls(
            top_start=model.top_start,
            top_end=model.top_end,
            bottom_start=model.bottom_start,
            bottom_end=model.bottom_end,
        )


class ElementBorderDto(BaseResponse):
    """Defines border appearance for an element, including radius, color, width, and style."""

    radius: Optional[Union[float, ElementCornerRadiusDto]] = Field(
        default=None,
        description="Corner radius as a single value or per-corner configuration.",
    )
    color: Optional[str] = Field(
        default=None, description="Hex or CSS color value of the border."
    )
    width: Optional[float] = Field(
        default=None, description="Thickness of the border in pixels."
    )
    style: BorderStyle = Field(
        default=BorderStyle.SOLID,
        description="Style of the border (e.g., solid, dotted, dashed).",
    )

    @classmethod
    def from_model(cls, model: ElementBorder) -> "ElementBorderDto":
        radius = (
            model.radius
            if isinstance(model.radius, float)
            else (
                ElementCornerRadiusDto.from_model(model.radius)
                if isinstance(model.radius, ElementCornerRadius)
                else None
            )
        )

        return cls(
            radius=radius, color=model.color, width=model.width, style=model.style
        )


class ElementShadowDto(BaseResponse):
    """Defines shadow properties for an element, such as blur, color, and offset."""

    blur: float = Field(default=4.0, description="Blur radius of the shadow in pixels.")
    color: str = Field(
        default="rgba(0, 0, 0, 0.5)",  # semi-transparent black
        description="Color of the shadow in RGBA format (e.g., 'rgba(0, 0, 0, 0.5)').",
    )
    offset: ElementOffsetDto = Field(
        default=ElementOffsetDto(left=0, top=2),
        description="Offset of the shadow from the element.",
    )

    @classmethod
    def from_model(cls, model: ElementShadow) -> "ElementShadowDto":
        return cls(
            blur=model.blur,
            color=model.color,
            offset=ElementOffsetDto.from_model(model.offset),
        )


class ElementFontDto(BaseResponse):
    """Defines font configuration including family, size, weight, and style."""

    family: Optional[str] = Field(
        default=None, description="Font family name (e.g., 'Roboto', 'Arial')."
    )
    size: Optional[int] = Field(default=None, description="Font size in pixels.")
    weight: Optional[FontWeight] = Field(
        default=None, description="Font weight (e.g., normal, bold, 400, 700)."
    )
    style: FontStyle = Field(
        default=FontStyle.NORMAL, description="Font style (e.g., normal, italic)."
    )
    url: Optional[str] = Field(
        default=None,
        description="Direct URL to a font file (.ttf, .woff, .otf).",
    )

    @classmethod
    def from_model(cls, model: ElementFont) -> "ElementFontDto":
        return cls(
            family=model.family,
            size=model.size,
            weight=model.weight,
            style=model.style,
            url=model.url,
        )


class ElementDimensionDto(BaseResponse):
    """Defines width, height, and constraints for an element's size."""

    width: Optional[float] = Field(
        default=None, description="Exact width of the element in pixels."
    )
    height: Optional[float] = Field(
        default=None, description="Exact height of the element in pixels."
    )
    min_width: Optional[float] = Field(
        default=None, description="Minimum width the element can shrink to."
    )
    min_height: Optional[float] = Field(
        default=None, description="Minimum height the element can shrink to."
    )
    max_width: Optional[float] = Field(
        default=None, description="Maximum width the element can grow to."
    )
    max_height: Optional[float] = Field(
        default=None, description="Maximum height the element can grow to."
    )
    aspect_ratio: Optional[str] = Field(
        default=None,
        description="Aspect ratio in 'width:height' format (e.g., '16:9', '4:3').",
    )
    fill_max_width: bool = Field(
        default=False,
        description="If true, the element will expand to fill the maximum available width.",
    )
    fill_max_height: bool = Field(
        default=False,
        description="If true, the element will expand to fill the maximum available height.",
    )
    auto_scale: bool = Field(
        default=False,
        description="Whether the element should scale proportionally within its container.",
    )
    unit: DimensionUnit = Field(
        default=DimensionUnit.PX,
        description="Measurement unit (e.g., 'px', '%', 'dp'). Default is pixels.",
    )

    @classmethod
    def from_model(cls, model: ElementDimension) -> "ElementDimensionDto":
        return cls(
            width=model.width,
            height=model.height,
            min_width=model.min_width,
            min_height=model.min_height,
            max_width=model.max_width,
            max_height=model.max_height,
            aspect_ratio=model.aspect_ratio,
            fill_max_width=model.fill_max_width,
            fill_max_height=model.fill_max_height,
            auto_scale=model.auto_scale,
            unit=model.unit,
        )


class ElementAlignmentDto(BaseResponse):
    """Horizontal and vertical alignment of an element."""

    horizontal: Optional[HorizontalAlignment] = Field(
        default=None,
        description="Horizontal alignment: start, center, or end.",
    )
    vertical: Optional[VerticalAlignment] = Field(
        default=None,
        description="Vertical alignment: top, center, or bottom.",
    )

    @classmethod
    def from_model(cls, model: ElementAlignment) -> "ElementAlignmentDto":
        return cls(horizontal=model.horizontal, vertical=model.vertical)


class ElementBackgroundDto(BaseResponse):
    """Defines background fill type, color, gradient, or image."""

    fill_type: Optional[BackgroundFillType] = Field(
        default=None,
        description="Type of background fill: NONE, COLOR, GRADIENT, or IMAGE.",
    )
    color: Optional[str] = Field(
        default=None, description="Solid background color in hex or RGBA format."
    )
    gradient: Optional[str] = Field(
        default=None,
        description="CSS-style linear gradient string (e.g., 'linear-gradient(...)').",
    )
    image_url: Optional[str] = Field(
        default=None, description="Direct URL to the background image."
    )
    image_type: Optional[ImageType] = Field(
        default=None, description="Type of background image: NORMAL or GIF."
    )

    @classmethod
    def from_model(cls, model: ElementBackground) -> "ElementBackgroundDto":
        return cls(
            fill_type=model.fill_type,
            color=model.color,
            gradient=model.gradient,
            image_url=model.image_url,
            image_type=model.image_type,
        )


class ElementAnimationOffsetDto(BaseResponse):
    """
    Defines start and end offsets (x/y) for custom slide animations.
    Values are relative to the element's position or video resolution.
    """

    from_x: Optional[float] = Field(default=None, description="Start X offset.")
    from_y: Optional[float] = Field(default=None, description="Start Y offset.")
    to_x: Optional[float] = Field(default=None, description="End X offset.")
    to_y: Optional[float] = Field(default=None, description="End Y offset.")

    @classmethod
    def from_model(cls, model: ElementAnimationOffset) -> "ElementAnimationOffsetDto":
        return cls(
            from_x=model.from_x, from_y=model.from_y, to_x=model.to_x, to_y=model.to_y
        )


class ElementAnimationDto(BaseResponse):
    """Defines animation configuration for an element."""

    type: AnimationType = Field(
        default=AnimationType.FADE, description="Type of animation effect."
    )
    direction: Optional[AnimationDirection] = Field(
        default=None,
        description="Direction for directional animations like slide, scale, wipe.",
    )
    easing: Optional[AnimationEasing] = Field(
        default=None, description="Easing function for animation timing."
    )
    duration_ms: int = Field(
        ..., description="Duration of the animation in milliseconds."
    )
    delay_ms: int = Field(
        default=0, description="Delay before the animation starts in milliseconds."
    )
    repeat: bool = Field(
        default=False, description="Whether the animation should repeat indefinitely."
    )
    offset: Optional[ElementAnimationOffsetDto] = Field(
        default=None,
        description="Optional custom offset path (start/end X/Y) for slide-based animations.",
    )

    @classmethod
    def from_model(cls, model: ElementAnimation) -> "ElementAnimationDto":
        return cls(
            type=model.type,
            direction=model.direction,
            easing=model.easing,
            duration_ms=model.duration_ms,
            delay_ms=model.delay_ms,
            repeat=model.repeat,
            offset=(
                ElementAnimationOffsetDto.from_model(model.offset)
                if model.offset
                else None
            ),
        )


class ElementAnimationKeyframeDto(BaseResponse):
    """
    Defines a keyframe with animation property values at a specific time.
    """

    at_ms: int = Field(
        ..., description="Time in milliseconds when this keyframe takes effect."
    )
    properties: Dict[AnimationProperty, Union[int, float]] = Field(
        ..., description="Animation properties and their values at this point in time."
    )

    @classmethod
    def from_model(
        cls, model: ElementAnimationKeyframe
    ) -> "ElementAnimationKeyframeDto":
        return cls(at_ms=model.at_ms, properties=model.properties)


class ElementAnimationGroupDto(BaseResponse):
    """
    Defines a group of animations with a timing strategy and optional keyframes.
    """

    items: List[ElementAnimationDto] = Field(
        default_factory=list, description="List of animations to apply to the element."
    )
    strategy: AnimationStrategy = Field(
        default=AnimationStrategy.PARALLEL,
        description="Defines how the animations run: parallel, sequential, loop, or once.",
    )
    repeat_count: Optional[int] = Field(
        default=None,
        description="Number of times to repeat the animation group. Use -1 for infinite loop.",
    )
    delay_ms: Optional[int] = Field(
        default=None,
        description="Delay in milliseconds between each animation in SEQUENTIAL mode.",
    )
    keyframes: Optional[List[ElementAnimationKeyframeDto]] = Field(
        default=None,
        description="Custom keyframes for precise control of animation transitions.",
    )

    @classmethod
    def from_model(cls, model: ElementAnimationGroup) -> "ElementAnimationGroupDto":
        return cls(
            items=[ElementAnimationDto.from_model(item) for item in model.items],
            strategy=model.strategy,
            repeat_count=model.repeat_count,
            delay_ms=model.delay_ms,
            keyframes=(
                [ElementAnimationKeyframeDto.from_model(k) for k in model.keyframes]
                if model.keyframes
                else None
            ),
        )


class ElementBlurDto(BaseResponse):
    """
    Blur effect configuration for image or background overlays.
    """

    radius: float = Field(default=8.0, description="Strength of the blur in pixels.")
    direction: BlurDirection = Field(
        default=BlurDirection.ALL, description="Direction of the blur effect."
    )
    colors: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            "Color overlay for the blur. Accepts a single hex/RGBA string for solid overlay, "
            "or a list of colors for gradient effect with equal spacing."
        ),
    )
    width: Optional[float] = Field(
        default=None,
        description="Blur width boundary (used with LEFT/RIGHT/HORIZONTAL directions).",
    )
    height: Optional[float] = Field(
        default=None,
        description="Blur height boundary (used with TOP/BOTTOM/VERTICAL directions).",
    )

    @classmethod
    def from_model(cls, model: ElementBlur) -> "ElementBlurDto":
        return cls(
            radius=model.radius,
            direction=model.direction,
            colors=model.colors,
            width=model.width,
            height=model.height,
        )


class ElementTextOutlineDto(BaseResponse):
    """Element outline (similar to border) with color and thickness."""

    color: str = Field(..., description="Outline color (hex or CSS).")
    width: float = Field(..., description="Outline thickness in pixels.")

    @classmethod
    def from_model(cls, model: ElementTextOutline) -> "ElementTextOutlineDto":
        return cls(
            color=model.color,
            width=model.width,
        )


TElement = TypeVar("TElement", bound=BaseModel)


class ElementBaseDto(BaseResponse):
    """
    Base element containing common layout, style, and animation properties.
    """

    key: str = Field(..., description="Unique identifier for this element.")
    type: ElementType = Field(..., description="Type of the element.")
    dimension: Optional[ElementDimensionDto] = Field(
        default=None, description="Width, height, and min/max constraints."
    )
    padding: Optional[ElementPaddingMarginDto] = Field(
        default=None, description="Padding around the content."
    )
    margin: Optional[ElementPaddingMarginDto] = Field(
        default=None, description="Padding around the content."
    )
    alignment: Optional[ElementAlignmentDto] = Field(
        default=None, description="Alignment within the parent container."
    )
    content_alignment: Optional[ElementAlignmentDto] = Field(
        default=None, description="Alignment within the box."
    )
    background: Optional[ElementBackgroundDto] = Field(
        default=None, description="Background color, gradient, or image."
    )
    offset: Optional[ElementOffsetDto] = Field(
        default=None, description="Offset from the parent container (left, top)."
    )
    shadow: Optional[ElementShadowDto] = Field(
        default=None, description="Shadow styling including blur, color, and offset."
    )
    animation: Optional[Union[ElementAnimationDto, ElementAnimationGroupDto]] = Field(
        default=None, description="Single or grouped animation configuration."
    )
    rotation: Optional[float] = Field(
        default=None, description="Rotation in degrees (clockwise)."
    )
    z_index: Optional[int] = Field(
        default=None, description="Z-index for layer stacking."
    )
    border: Optional[ElementBorderDto] = Field(
        default=None,
        description="Border styling including color, width, style, and optional corner radius.",
    )
    alpha: Optional[float] = Field(
        default=None,
        description="Opacity of the element (0.0 = fully transparent, 1.0 = fully opaque).",
    )
    clickable: bool = Field(
        default=False, description="Indicate element is clickable or not."
    )
    placeholder_url: Optional[str] = Field(
        default=None,
        description="Fallback image URL shown while the main image is loading or unavailable.",
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementBaseDto":
        return cls(
            key=model.key,
            type=model.type,
            dimension=(
                ElementDimensionDto.from_model(model.dimension)
                if model.dimension
                else None
            ),
            padding=(
                ElementPaddingMarginDto.from_model(model.padding)
                if model.padding
                else None
            ),
            margin=(
                ElementPaddingMarginDto.from_model(model.margin)
                if model.margin
                else None
            ),
            alignment=(
                ElementAlignmentDto.from_model(model.alignment)
                if model.alignment
                else None
            ),
            content_alignment=(
                ElementAlignmentDto.from_model(model.content_alignment)
                if model.content_alignment
                else None
            ),
            background=(
                ElementBackgroundDto.from_model(model.background)
                if model.background
                else None
            ),
            offset=(
                ElementOffsetDto.from_model(model.offset) if model.offset else None
            ),
            shadow=(
                ElementShadowDto.from_model(model.shadow) if model.shadow else None
            ),
            animation=(
                ElementAnimationDto.from_model(model.animation)
                if isinstance(model.animation, ElementAnimation)
                else (
                    ElementAnimationGroupDto.from_model(model.animation)
                    if isinstance(model.animation, ElementAnimationGroup)
                    else None
                )
            ),
            rotation=model.rotation,
            z_index=model.z_index,
            border=(
                ElementBorderDto.from_model(model.border) if model.border else None
            ),
            alpha=model.alpha,
            clickable=model.clickable,
            placeholder_url=model.placeholder_url,
        )

    @staticmethod
    def cast_model(_type: Type[TElement], model: "ElementBaseDto") -> TElement:
        return _type(
            key=model.key,
            type=model.type,
            dimension=model.dimension,
            padding=model.padding,
            margin=model.margin,
            alignment=model.alignment,
            content_alignment=model.content_alignment,
            background=model.background,
            offset=model.offset,
            shadow=model.shadow,
            animation=model.animation,
            rotation=model.rotation,
            z_index=model.z_index,
            border=model.border,
            alpha=model.alpha,
            clickable=model.clickable,
            placeholder_url=model.placeholder_url,
        )


class ElementTextDto(ElementBaseDto):
    """
    Defines the content and layout behavior of a text element,
    suitable for dynamic overlays or UI components.
    """

    type: ElementType = Field(
        default=ElementType.TEXT, description="Type of the element."
    )
    text: Optional[str] = Field(default=None, description="Text content to display.")
    max_lines: Optional[int] = Field(
        default=None, description="Maximum number of lines before truncation."
    )
    overflow: Optional[TextOverflow] = Field(
        default=None, description="Overflow behavior: clip, ellipsis, or visible."
    )
    soft_wrap: Optional[bool] = Field(
        default=True, description="Whether to wrap text on overflow."
    )
    text_align: Optional[TextAlignment] = Field(
        default=None,
        description="Text alignment: left/start, center, right/end, justify.",
    )
    line_height: Optional[float] = Field(
        default=None, description="Height of each line in dp or pixels."
    )
    letter_spacing: Optional[float] = Field(
        default=None, description="Space between letters."
    )
    decoration: Optional[TextDecoration] = Field(
        default=None,
        description="Text decoration style: underline, strikethrough, or none.",
    )
    font: Optional[ElementFontDto] = Field(
        default=None, description="Font configuration (family, size, weight, etc.)."
    )
    color: Optional[str] = Field(
        default=None, description="Solid Text color in hex or RGBA format."
    )
    outline: Optional[ElementTextOutlineDto] = Field(
        default=None, description="Text outline configuration with color and thickness."
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementTextDto":
        base = super().from_model(model)
        instance = ElementBaseDto.cast_model(cls, base)

        if not isinstance(model, ElementText):
            return instance

        instance.text = model.text
        instance.max_lines = model.max_lines
        instance.overflow = model.overflow
        instance.soft_wrap = model.soft_wrap
        instance.text_align = model.text_align
        instance.line_height = model.line_height
        instance.letter_spacing = model.letter_spacing
        instance.decoration = model.decoration
        instance.font = ElementFontDto.from_model(model.font) if model.font else None
        instance.color = model.color
        instance.outline = (
            ElementTextOutlineDto.from_model(model.outline) if model.outline else None
        )

        return instance


class ElementImageDto(ElementBaseDto):
    """
    Defines the properties of an image element for dynamic overlays.
    """

    type: ElementType = Field(
        default=ElementType.IMAGE, description="Type of the element."
    )
    url: Optional[str] = Field(
        default=None, description="Direct URL to the image asset."
    )
    image_type: ImageType = Field(
        default=ImageType.NORMAL,
        description="Specifies the type of image (e.g., NORMAL, GIF).",
    )
    content_scale: Optional[ImageContentScale] = Field(
        default=ImageContentScale.FIT,
        description="How the image should scale to fit its bounds.",
    )
    tint: Optional[str] = Field(
        default=None, description="Tint color (hex or rgba) to apply over the image."
    )
    blur: Optional[ElementBlurDto] = Field(
        default=None, description="Optional blur effect applied to the image."
    )
    bg_overlay: bool = Field(
        default=False,
        description="If true, the base background property is rendered as an overlay above the image.",
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementImageDto":
        base = super().from_model(model)
        instance = ElementBaseDto.cast_model(cls, base)

        if not isinstance(model, ElementImage):
            return instance

        instance.url = model.url
        instance.image_type = model.image_type
        instance.content_scale = model.content_scale
        instance.tint = model.tint
        instance.blur = ElementBlurDto.from_model(model.blur) if model.blur else None
        instance.bg_overlay = model.bg_overlay

        return instance


class ElementIconDto(ElementBaseDto):
    """
    Represents an icon element, which can be either a predefined icon name or a custom image URL.
    """

    type: ElementType = Field(
        default=ElementType.ICON, description="Type of the element."
    )
    name: Optional[str] = Field(
        default=None,
        description="Name of the icon from a predefined icon set (e.g., 'check', 'close').",
    )
    image_url: Optional[str] = Field(
        default=None, description="URL to a custom image to use as the icon."
    )
    tint: Optional[str] = Field(
        default=None, description="Color tint to apply to the icon (hex or RGBA)."
    )
    scale: Optional[float] = Field(
        default=None,
        description="Scale factor to resize the icon relative to its dimension.",
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementIconDto":
        base = super().from_model(model)
        instance = ElementBaseDto.cast_model(cls, base)

        if not isinstance(model, ElementIcon):
            return instance

        instance.name = model.name
        instance.image_url = model.image_url
        instance.tint = model.tint
        instance.scale = model.scale

        return instance


class ElementShapeDto(ElementBaseDto):
    """
    Defines a drawable shape element that can be rendered on a canvas dynamically.
    """

    type: ElementType = Field(
        default=ElementType.SHAPE, description="Type of the element."
    )
    shape_type: ShapeType = Field(
        ..., description="Type of shape to render (e.g., RECTANGLE, CIRCLE, STAR)."
    )
    sides: Optional[int] = Field(
        default=None,
        description="Applicable for polygonal shapes like STAR or HEXAGON. Defines number of points/sides.",
    )
    path_data: Optional[str] = Field(
        default=None,
        description="Custom SVG path data (required for CUSTOM_PATH shape).",
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementShapeDto":
        base = super().from_model(model)
        instance = ElementBaseDto.cast_model(cls, base)

        if not isinstance(model, ElementShape):
            return instance

        instance.shape_type = model.shape_type
        instance.sides = model.sides
        instance.path_data = model.path_data

        return instance


class ElementGroupDto(ElementBaseDto):
    """
    A container element that holds multiple child elements and arranges them
    using a specified layout direction (row, column, stack, wrap).
    """

    type: ElementType = Field(
        default=ElementType.GROUP, description="Type of the element."
    )
    layout: ElementGroupLayout = Field(
        default=ElementGroupLayout.ROW,
        description="Layout direction of children (e.g., row, column, stack).",
    )
    spacing: Optional[float] = Field(
        default=None,
        description="Space between child elements in pixels (applies to ROW and COLUMN layouts).",
    )
    children: List[
        Union[
            ElementTextDto,
            ElementIconDto,
            ElementImageDto,
            ElementShapeDto,
            "ElementGroupDto",
        ]
    ] = Field(
        default_factory=list, description="List of elements contained in this group."
    )
    clip_children: bool = Field(
        default=False,
        description="Whether to clip overflowing children within the group's bounds.",
    )
    justify_content: Optional[HorizontalAlignment] = Field(
        default=None,
        description="Horizontal alignment of children (e.g., start, center, end).",
    )
    align_items: Optional[VerticalAlignment] = Field(
        default=None,
        description="Vertical alignment of children (e.g., top, center, bottom).",
    )

    @classmethod
    def from_model(cls, model: ElementBase) -> "ElementGroupDto":
        base = super().from_model(model)
        instance = ElementBaseDto.cast_model(cls, base)

        if not isinstance(model, ElementGroup):
            return instance

        instance.layout = model.layout
        instance.spacing = model.spacing
        instance.clip_children = model.clip_children
        instance.justify_content = model.justify_content
        instance.align_items = model.align_items

        instance.children = []
        for child in model.children:
            dto = None
            if child.type == ElementType.TEXT:
                dto = ElementTextDto.from_model(child)
            elif child.type == ElementType.ICON:
                dto = ElementIconDto.from_model(child)
            elif child.type == ElementType.SHAPE:
                dto = ElementShapeDto.from_model(child)
            elif child.type == ElementType.IMAGE:
                dto = ElementImageDto.from_model(child)
            elif child.type == ElementType.GROUP:
                dto = ElementGroupDto.from_model(child)
            if dto is None:
                continue

            instance.children.append(dto)

        return instance


ELEMENT_DTO_UNION = Union[
    ElementTextDto, ElementImageDto, ElementIconDto, ElementShapeDto, ElementGroupDto
]

# endregion


class TemplateConfig(BaseResponse):
    """
    Configuration model that defines how dynamic content should be visually mapped onto a template.

    This model allows enabling/disabling specific elements like display picture, name, designation,
    contact info, and social links. It also supports setting display priorities, element spacing,
    icon mappings, and content limits.
    """

    dp: Optional[ElementImageDto] = Field(
        default=None,
        description="Image element representing the main display picture or profile image.",
    )
    dp_enabled: bool = Field(
        default=True,
        description="Whether the display picture (dp) should be shown in the template.",
    )
    dp_priority: Optional[ImagePriority] = Field(
        default=None,
        description="Priority level for selecting the display picture (e.g., NORMAL, WITHOUT_BG, SELECTED).",
    )

    name: Optional[ElementTextDto] = Field(
        default=None, description="Text element used to render the person's name."
    )
    name_enabled: bool = Field(
        default=True,
        description="Whether the name should be displayed in the template.",
    )

    designation: Optional[ElementTextDto] = Field(
        default=None,
        description="Text element used to render the person's designation or professional title.",
    )
    designation_enabled: bool = Field(
        default=True,
        description="Whether the designation should be displayed in the template.",
    )

    social_link: Optional[Union[ElementTextDto, ElementGroupDto]] = Field(
        default=None,
        description="Element (text or group) representing a social media or web link collection.",
    )
    social_link_container: Optional[ElementGroupDto] = Field(
        default=None,
        description="Group container for social or web link elements.",
    )
    social_link_icon_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the social link icon element in the template.",
    )
    social_link_text_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the social link text element in the template.",
    )
    social_link_enabled: bool = Field(
        default=True,
        description="Whether social media or website links should be shown in the template.",
    )
    social_link_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of social links to display (e.g., limit to 3 icons).",
    )
    social_link_orders: Optional[List[str]] = Field(
        default=None,
        description="List of social link keys in the order they should appear.",
    )
    social_link_icons: Optional[Dict[str, str]] = Field(
        default=None,
        description="Mapping of social link keys to icon URLs (e.g., {'facebook': 'fb.svg'}).",
    )

    email_id: Optional[Union[ElementTextDto, ElementGroupDto]] = Field(
        default=None,
        description="Element (text or group) used to render an email address.",
    )
    phone_number: Optional[Union[ElementTextDto, ElementGroupDto]] = Field(
        default=None,
        description="Element (text or group) used to render a phone number.",
    )
    contacts_enabled: bool = Field(
        default=True,
        description="Whether phone number and email address should be shown.",
    )
    contacts_container: Optional[ElementGroupDto] = Field(
        default=None,
        description="Group container for contact elements (phone and email).",
    )
    contacts_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of contact fields (phone/email) to display.",
    )
    contacts_icon_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the contact icon element in the template.",
    )
    contacts_text_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the contact text element in the template.",
    )
    contacts_icons: Optional[Dict[str, str]] = Field(
        default=None,
        description="Mapping of contact keys to icon URLs.",
    )

    address: Optional[Union[ElementTextDto, ElementGroupDto]] = Field(
        default=None, description="Element (text or group) used to display an address."
    )
    address_enabled: bool = Field(
        default=True,
        description="Whether the address should be displayed in the template.",
    )
    address_text_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the address text element in the template.",
    )
    address_icon_key: Optional[str] = Field(
        default=None,
        description="Key used to reference the address icon element in the template.",
    )


class PoliticalConfig(BaseResponse):
    """
    Configuration specific to political templates, allowing customization
    for displaying iconic leader images and related party branding.
    """

    leaders_enabled: bool = Field(
        default=False,
        description="If true, iconic leader images can be displayed in the template.",
    )
    leaders_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of iconic leader images allowed in the template.",
    )
    leaders_image_type: Optional[IconicLeaderImageType] = Field(
        default=None, description="Specifies the allowed type of iconic leader images."
    )

    party_logo: Optional[ElementImageDto] = Field(
        default=None,
        description="Element representing the image of the political party logo.",
    )
    party_logo_enabled: bool = Field(
        default=False,
        description="If true, the political party logo will be displayed in the template.",
    )


class DateTagConfig(BaseResponse):
    """
    Configuration for displaying a dynamic date tag.
    """

    text: ElementTextDto = Field(
        ..., description="Text element used to visually display the date."
    )
    allow_toggle: bool = Field(
        default=False, description="If true, the date element will be rendered."
    )
    type: DateValueType = Field(
        default=DateValueType.PUBLISHED_AT,
        description="Source of the date: CREATED_AT, PUBLISHED_AT, or LOCAL_NOW.",
    )
    format: str = Field(
        default="dd MMM yyyy",
        description="Format string for rendering the date (e.g., 'dd MMM yyyy').",
    )


class DarshanTemplateConfig(BaseResponse):
    """
    Configuration for Darshan templates, defining how deity-related content
    such as names, titles, and date information is visually rendered.
    """

    element: ElementGroupDto = Field(
        ..., description="Root group element representing the overall visual layout."
    )

    god: str = Field(
        ..., description="Name of the deity to be displayed in the template."
    )
    god_key: str = Field(
        default=DARSHAN_CARD_GOD_ELEMENT_KEY,
        description="Element key used to identify the text element for the deity name.",
    )

    title: str = Field(
        ...,
        description="Religious title or designation to be shown, e.g., 'Shri', 'Bhagwan'.",
    )
    title_key: str = Field(
        default=DARSHAN_CARD_TITLE_ELEMENT_KEY,
        description="Element key used to identify the text element for the title.",
    )

    date_key: str = Field(
        default=DARSHAN_CARD_DATE_TEXT_ELEMENT_KEY,
        description="Element key used to identify the text element for the date.",
    )
    date_type: DateValueType = Field(
        default=DateValueType.LOCAL_NOW,
        description="Defines the source of the date value: CREATED_AT, PUBLISHED_AT, or LOCAL_NOW.",
    )
    date_format: str = Field(
        default="dd MMM yyyy",
        description="Date formatting pattern (e.g., 'dd MMM yyyy') used when rendering the date.",
    )


class OwnerDetail(BaseResponse):
    """
    Represents the details of an owner entity with an ID and display name.
    Typically used in API responses that return ownership metadata.
    """

    id: str = Field(..., description="Unique identifier of the owner")
    name: str = Field(..., description="Display name of the owner")


class PaginatedItem(BaseResponse):
    """
    Represents a poster item in a paginated collection, including metadata,
    media links, configuration, and creation details.
    """

    _cursor: Optional[Tuple[Optional[datetime], Optional[str]]] = PrivateAttr(
        default=None
    )

    id: str = Field(..., description="Unique identifier for the poster.")
    type: PosterType = Field(
        default=PosterType.PHOTO,
        description="Type of the poster content (e.g., PHOTO, VIDEO).",
    )
    title: str = Field(..., description="Title of the poster.")
    description: Optional[str] = Field(
        default=None, description="Brief description or summary of the poster."
    )
    poster_url: Optional[str] = Field(
        default=None, description="URL of the image or preview asset for the poster."
    )
    video_url: Optional[str] = Field(
        default=None, description="URL to stream the associated video content."
    )
    video_download_url: Optional[str] = Field(
        default=None, description="URL to download the video file if available."
    )
    is_premium: bool = Field(
        default=True,
        description="If true, access to this poster requires a premium subscription.",
    )
    template_ids: Optional[List[str]] = Field(
        default=None,
        description="List of template IDs associated with this poster.",
    )
    template_configs: Optional[Dict[str, TemplateConfig]] = Field(
        default=None,
        description="Mapping of template keys to their corresponding configuration.",
    )
    political_config: PoliticalConfig = Field(
        default_factory=PoliticalConfig,
        description="Configuration for political content (e.g., leaders, flags).",
    )
    date_tag_config: Optional[DateTagConfig] = Field(
        default=None, description="Configuration for rendering a date tag."
    )
    darshan_config: Optional[DarshanTemplateConfig] = Field(
        default=None,
        description="Configuration specific to Darshan-style religious poster templates.",
    )
    elements: Optional[List[ELEMENT_DTO_UNION]] = Field(
        default=None,
        description="List of visual elements used in this poster (text, image, shape, etc.).",
    )
    edit_separately: bool = Field(
        default=False,
        description="If true, this poster can be edited independently.",
    )
    width_px: Optional[float] = Field(
        default=None, description="Rendered width of the poster in pixels (optional)."
    )
    height_px: Optional[float] = Field(
        default=None, description="Rendered height of the poster in pixels (optional)."
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the poster was initially created."
    )
    published_at: datetime = Field(
        ..., description="Timestamp when the poster was made public or published."
    )
    owner: Optional[OwnerDetail] = Field(
        default=None,
        description="Owner information including ID and name, if available",
    )

    @property
    def cursor(self) -> Tuple[Optional[datetime], Optional[str]]:
        if self._cursor:
            return self._cursor
        return (None, None)

    @cursor.setter
    def cursor(self, value: Tuple[Optional[datetime], Optional[str]]) -> None:
        self._cursor = value
