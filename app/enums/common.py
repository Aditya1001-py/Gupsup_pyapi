from enum import Enum


class ApiClient(Enum):
    """
    Enum representing different types of API clients.

    This enum is used to differentiate between the various API clients that interact
    with the system, such as Android or other unknown clients.

    Attributes:
      Unknown (int): Represents an unknown or unrecognized API client (value 0).
      Android (int): Represents the Android API client (value 100).
    """

    UNKNOWN = 0
    ANDROID = 100
    WEBADMIN = 201
    SYSTEM = 500


class EnvironmentType(Enum):
    """
    Enum representing the type of deployment environment.

    This categorization helps configure and differentiate behavior based on
    whether the application is running in development, staging, or production mode.

    Attributes:
      DEVELOPMENT (int): Development environment (value = 100)
      STAGING (int): Staging environment (value = 101)
      PRODUCTION (int): Production environment (value = 200)
    """

    DEVELOPMENT = 100
    STAGING = 101
    PRODUCTION = 200


class AuthProvider(Enum):
    """
    Enum representing the type of authentication provider.

    This enum is used to specify the authentication provider being used for login or authorization.

    Attributes:
      Default (int): Represents the default authentication provider (value 100).
      Google (int): Represents the Google authentication provider (value 200).
      Facebook (int): Represents the Facebook authentication provider (value 201).
    """

    DEFAULT = 100
    GOOGLE = 200
    FACEBOOK = 201


class PasswordFormat(Enum):
    """
    Enum representing the format in which a password is stored.

    Attributes:
      CLEAR (int): Plain text password (value 100).
      HASHED (int): Password stored as a secure hash (value 200).
      ENCRYPTED (int): Password stored in encrypted form (value 201).
    """

    CLEAR = 100
    HASHED = 200
    ENCRYPTED = 201


class Visibility(Enum):
    """Defines visibility levels applicable to various entities."""

    PUBLIC = 1  # Accessible by everyone
    UNLISTED = 2  # Not publicly listed but accessible via direct reference
    PRIVATE = 3  # Restricted to the owner or specific users
    DRAFT = 4  # Incomplete or unpublished, visible only to the creator
    BANNED = 9  # Restricted or prohibited from access


class FontStyleType(Enum):
    """
    Enum for specifying font styles.

    This enum is used to define different font styles available for text formatting,
    ranging from regular to bold.

    Attributes:
      Regular (int): Represents the regular font style (value 100).
      Medium (int): Represents the medium font style (value 101).
      Bold (int): Represents the bold font style (value 102).
      Black (int): Represents the black font style (value 103).
    """

    REGULAR = 100
    MEDIUM = 101
    BOLD = 102
    BLACK = 103


class FontWeight(Enum):
    THIN = 100  # Ultra-thin weight (100)
    EXTRA_LIGHT = 200  # Extra-light weight (200)
    LIGHT = 300  # Light weight (300)
    NORMAL = 400  # Regular/normal weight (400)
    MEDIUM = 500  # Medium weight (500)
    SEMI_BOLD = 600  # Semi-bold weight (600)
    BOLD = 700  # Bold weight (700)
    EXTRA_BOLD = 800  # Extra-bold weight (800)
    BLACK = 900  # Black/heavy weight (900)


class FontStyle(Enum):
    NORMAL = 100  # Standard upright font style
    ITALIC = 101  # Slanted font style for emphasis


class TextAlignment(Enum):
    """
    Enum for text alignment options, where each option corresponds to an integer value.

    Attributes:
        LEFT (int): Represents left-aligned text (value 0).
        CENTER (int): Represents center-aligned text (value 1).
        RIGHT (int): Represents right-aligned text (value 2).
        JUSTIFY (int): Represents justified text (value 3).
    """

    LEFT = 0  # Text is aligned to the left
    CENTER = 1  # Text is centered
    RIGHT = 2  # Text is aligned to the right
    JUSTIFY = 3  # Text is justified (spread evenly across the line)


class TextOverflow(Enum):
    """
    Enum for text overflow behavior.

    Attributes:
        CLIP (int): Truncates text without any indicator.
        ELLIPSIS (int): Truncates with '...' at the end.
        VISIBLE (int): No truncation; text may overflow.
    """

    CLIP = 0  # No visual indicator, just cuts
    ELLIPSIS = 1  # Adds '...'
    VISIBLE = 2  # Shows full content


class TextDecoration(Enum):
    """
    Enum for text decoration styles.

    Attributes:
        NONE (int): No decoration.
        UNDERLINE (int): Underlines the text.
        STRIKETHROUGH (int): Draws a line through the text.
    """

    NONE = 0  # No decoration
    UNDERLINE = 1  # Underline the text
    STRIKETHROUGH = 2  # Strike through the text


class BorderStyle(Enum):
    """
    Enum for border style options, where each option corresponds to an integer value.

    Attributes:
        SOLID (int): A single solid line (value 1).
        DOTTED (int): A series of round dots (value 2).
        DASHED (int): A series of short dashes (value 3).
        DOUBLE (int): Two solid lines with space between (value 4).
    """

    SOLID = 1  # A single solid line
    DOTTED = 2  # A series of round dots
    DASHED = 3  # A series of short dashes
    DOUBLE = 4  # Two solid lines with space between


class ImageType(Enum):
    """
    Enum for image types, each represented by a specific integer value.

    Attributes:
        NORMAL (int): Standard static image (value 0).
        GIF (int): Animated GIF image (value 1).
    """

    NORMAL = 0  # Standard static image
    GIF = 1  # Animated GIF image


class ImagePriority(Enum):
    """
    Enum for image processing/rendering priority.

    Attributes:
        NORMAL (int): Standard image with background (default).
        WITHOUT_BG (int): Image without background, higher priority.
        SELECTED (int): Image is selected or explicitly marked as important.
    """

    NORMAL = 100  # Standard image with background (default).
    WITHOUT_BG = 101  # Image without background, higher priority.
    SELECTED = 102  # Image is selected or explicitly marked as important.


class DimensionUnit(Enum):
    """
    Enum for supported dimension units in UI layout systems, each mapped to an integer.

    Attributes:
        PX (int): Pixels (value 0).
        DP (int): Density-independent pixels, standard for Android layouts (value 1).
        SP (int): Scale-independent pixels, used for font sizes (value 2).
        PERCENT (int): Percentage relative to parent size (value 3).
        EM (int): Relative to the font size of the element (value 4).
        VW (int): Relative to the viewport width (value 5).
        VH (int): Relative to the viewport height (value 6).
    """

    PX = 0  # Pixels
    DP = 1  # Density-independent Pixels (Android standard)
    SP = 2  # Scale-independent Pixels (used for text)
    PERCENT = 3  # Percentage relative to parent
    EM = 4  # Relative to font size (web usage)
    VW = 5  # Viewport width
    VH = 6  # Viewport height


class HorizontalAlignment(Enum):
    """
    Enum for horizontal alignment options, each with a specific integer value.

    Attributes:
        START (int): Align to the start of the container (value 0).
        CENTER (int): Align to the horizontal center (value 1).
        END (int): Align to the end of the container (value 2).
    """

    START = 0  # Align to the start
    CENTER = 1  # Align to center
    END = 2  # Align to end


class VerticalAlignment(Enum):
    """
    Enum for vertical alignment options, each with a specific integer value.

    Attributes:
        TOP (int): Align to the top of the container (value 0).
        CENTER (int): Align to the vertical center (value 1).
        BOTTOM (int): Align to the bottom of the container (value 2).
    """

    TOP = 0  # Align to top
    CENTER = 1  # Align to center
    BOTTOM = 2  # Align to bottom


class BackgroundFillType(Enum):
    """
    Enum for background fill types, each mapped to an integer value.

    Attributes:
        NONE (int): No background applied (value 0).
        COLOR (int): Solid color (hex or RGBA) background (value 1).
        GRADIENT (int): Gradient fill (e.g., linear or radial) (value 2).
        IMAGE (int): Image-based background (value 3).
    """

    NONE = 0  # No background
    COLOR = 1  # Solid color
    GRADIENT = 2  # Gradient fill
    IMAGE = 3  # Background image


class AnimationType(Enum):
    """
    Enum for generalized animation types.

    Attributes:
        FADE (int): Fade in/out (value 1).
        SLIDE (int): Slide in/out (value 2).
        SCALE (int): Scale up/down (value 3).
        ZOOM (int): Zoom in/out (value 4).
        BOUNCE (int): Bounce effect (value 5).
        ROTATE (int): Rotation animation (value 6).
        BLUR (int): Blur in/out (value 7).
        SHAKE (int): Shake or jitter effect (value 8).
        WIPE (int): Wipe transition (value 9).
    """

    FADE = 1  # Fade in/out
    SLIDE = 2  # Slide in or out from a direction
    SCALE = 3  # Scale (zoom-like) in or out
    ZOOM = 4  # Zoom in/out (similar to scale with focus)
    BOUNCE = 5  # Bounce animation
    ROTATE = 6  # Rotation effect
    BLUR = 7  # Blur to/from clear
    SHAKE = 8  # Shake/jitter effect
    WIPE = 9  # Wipe transition (e.g., with xfade in FFmpeg)


class AnimationDirection(Enum):
    """
    Enum for animation directions.

    Attributes:
        LEFT (int): Right to left (value 0).
        RIGHT (int): Left to right (value 1).
        UP (int): Bottom to top (value 2).
        DOWN (int): Top to bottom (value 3).
        IN (int): Inward zoom/scale (value 4).
        OUT (int): Outward zoom/scale (value 5).
    """

    LEFT = 0  # Right to left
    RIGHT = 1  # Left to right
    UP = 2  # Bottom to top
    DOWN = 3  # Top to bottom
    IN = 4  # Zoom or scale inward
    OUT = 5  # Zoom or scale outward


class AnimationEasing(Enum):
    """
    Enum for easing functions that define animation timing curves.

    Attributes:
        LINEAR (int): Constant speed throughout (value 0).
        EASE_IN (int): Accelerates from zero velocity (value 1).
        EASE_OUT (int): Decelerates to zero velocity (value 2).
        EASE_IN_OUT (int): Accelerates then decelerates (value 3).
        BOUNCE (int): Ends with a bounce effect (value 4).
        SPRING (int): Spring-damping motion (value 5).
        CUSTOM (int): Custom cubic-bezier or timing function (value 6).
    """

    LINEAR = 0  # Constant speed
    EASE_IN = 1  # Accelerates from zero velocity
    EASE_OUT = 2  # Decelerates to zero velocity
    EASE_IN_OUT = 3  # Accelerates then decelerates
    BOUNCE = 4  # Bounce effect at end
    SPRING = 5  # Spring-like damping motion
    CUSTOM = 6  # Custom curve (e.g., cubic-bezier)


class AnimationStrategy(Enum):
    """
    Enum for animation run strategies, each mapped to a unique integer.

    Attributes:
        PARALLEL (int): All animations run simultaneously (value 100).
        SEQUENTIAL (int): Animations run one after another (value 101).
        LOOP (int): Animation group repeats infinitely (value 102).
        ONCE (int): Animation group runs once and stops (value 103).
    """

    PARALLEL = 100  # All animations run together
    SEQUENTIAL = 101  # Animations run one by one
    LOOP = 102  # Repeat animation group infinitely
    ONCE = 103  # Run group once then stop


class AnimationProperty(Enum):
    """
    Enum for supported animatable properties, each mapped to a unique integer ID.

    Attributes:
        OPACITY (int): Transparency of the element (0 to 1).
        SCALE (int): Uniform scaling factor for X and Y.
        SCALE_X (int): Horizontal scale factor.
        SCALE_Y (int): Vertical scale factor.
        TRANSLATE_X (int): Horizontal position offset.
        TRANSLATE_Y (int): Vertical position offset.
        ROTATION (int): Rotation angle in degrees.
        BLUR (int): Blur radius in pixels.
    """

    OPACITY = 1  # opacity: 0.0 to 1.0
    SCALE = 2  # scale uniformly
    SCALE_X = 3  # horizontal scaling only
    SCALE_Y = 4  # vertical scaling only
    TRANSLATE_X = 5  # move along X-axis
    TRANSLATE_Y = 6  # move along Y-axis
    ROTATION = 7  # degrees
    BLUR = 8  # blur radius


class ImageContentScale(Enum):
    """
    Enum for image scaling behavior inside a container.

    Attributes:
        FIT (int): Preserve aspect ratio and fit entire image (value 0).
        FILL (int): Fill the container completely, may distort (value 1).
        CROP (int): Crop the image to fully cover the container (value 2).
        INSIDE (int): Fit inside container without cropping, maintain ratio (value 3).
        NONE (int): No scaling; image rendered at original size (value 4).
    """

    FIT = 0  # Preserve aspect ratio and fit entire image
    FILL = 1  # Fill the container completely, may distort
    CROP = 2  # Crop the image to fully cover the container
    INSIDE = 3  # Fit inside container without cropping, maintain ratio
    NONE = 4  # No scaling; image rendered at original size


class BlurDirection(Enum):
    """
    Enum for blur direction options used in image or background effects.

    Attributes:
        ALL (int): Apply blur uniformly in all directions (value 0).
        LEFT (int): Apply blur from left edge only (value 1).
        RIGHT (int): Apply blur from right edge only (value 2).
        TOP (int): Apply blur from top edge only (value 3).
        BOTTOM (int): Apply blur from bottom edge only (value 4).
        HORIZONTAL (int): Apply horizontal blur (left + right, value 5).
        VERTICAL (int): Apply vertical blur (top + bottom, value 6).
    """

    ALL = 0  # Apply blur in all directions
    LEFT = 1  # Blur from left edge
    RIGHT = 2  # Blur from right edge
    TOP = 3  # Blur from top edge
    BOTTOM = 4  # Blur from bottom edge
    HORIZONTAL = 5  # Blur along horizontal axis (X)
    VERTICAL = 6  # Blur along vertical axis (Y)


class ShapeType(Enum):
    """
    Enum for drawable shape types used in Jetpack Compose canvas rendering.

    Attributes:
        RECTANGLE (int): Standard rectangle (value 0).
        ROUNDED_RECTANGLE (int): Rectangle with rounded corners (value 1).
        CIRCLE (int): Perfect circle (value 2).
        OVAL (int): Elliptical shape stretched in width or height (value 3).
        LINE (int): Straight horizontal or vertical line (value 4).
        TRIANGLE (int): Three-sided shape (e.g., equilateral or custom) (value 5).
        DIAMOND (int): Rhombus-like diamond shape (value 6).
        STAR (int): N-pointed star shape (value 7).
        HEXAGON (int): Six-sided regular polygon (value 8).
        CUSTOM_PATH (int): Custom path-based or SVG-drawn shape (value 9).
    """

    RECTANGLE = 0  # Standard rectangle
    ROUNDED_RECTANGLE = 1  # Rectangle with corner radius
    CIRCLE = 2  # Perfect circle
    OVAL = 3  # Elliptical shape
    LINE = 4  # Straight line
    TRIANGLE = 5  # Triangle shape
    DIAMOND = 6  # Diamond shape
    STAR = 7  # Star shape
    HEXAGON = 8  # Hexagon shape
    CUSTOM_PATH = 9  # Custom path or SVG shape


class ElementGroupLayout(Enum):
    """
    Enum for layout direction of grouped elements.

    Attributes:
        ROW (int): Children are arranged horizontally in a row (value 0).
        COLUMN (int): Children are arranged vertically in a column (value 1).
        STACK (int): Children are stacked on top of each other (value 2).
        WRAP (int): Children wrap to a new line when space overflows (value 3).
    """

    ROW = 0  # Horizontal layout
    COLUMN = 1  # Vertical layout
    STACK = 2  # Overlapping layout
    WRAP = 3  # Wrap to next line


class DateValueType(Enum):
    """
    Enum for date types used across UI or content rendering systems.

    Attributes:
        CREATED_AT (int): Timestamp when the item was created (value 100).
        PUBLISHED_AT (int): Timestamp when the item was published or made live (value 101).
        LOCAL_NOW (int): Current system date/time at the moment of rendering (value 103).
    """

    CREATED_AT = 100  # Created date
    PUBLISHED_AT = 101  # Published/live date
    LOCAL_NOW = 103  # Local system date/time


class SortingOrder(Enum):
    """
    Enum for sorting order used across queries or content rendering systems.

    Attributes:
        DESCENDING (int): Sort items in descending order (value 1).
        ASCENDING (int): Sort items in ascending order (value 2).
    """

    DESCENDING = 1
    ASCENDING  = 2
