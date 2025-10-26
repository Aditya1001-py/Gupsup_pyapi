from dataclasses import dataclass, field
from typing import Generic, List, Optional, TypeVar
from dataclasses_json import LetterCase, dataclass_json
from ..enums.common import FontStyle, FontWeight
from ..core.utils import enum_dataclass_json_config

T = TypeVar("T")


class Result:
    """
    Represents the outcome of an operation, indicating success or failure.

    Includes a success flag and optional messages to describe the result.
    """

    def __init__(self, succeeded: bool, messages: Optional[List[str]] = None) -> None:
        self.succeeded = succeeded
        self.messages = messages

    @staticmethod
    def fail(messages: Optional[List[str]] = None) -> "Result":
        """Returns a failed result with optional error messages."""
        return Result(succeeded=False, messages=messages)


class GenericResult(Result, Generic[T]):
    """
    A generic result wrapper that includes data along with success status and messages.
    """

    def __init__(
        self,
        succeeded: bool,
        messages: Optional[List[str]] = None,
        data: Optional[T] = None,
    ) -> None:
        super().__init__(succeeded, messages)
        self.data = data

    @staticmethod
    def fail(messages: Optional[List[str]] = None) -> "GenericResult":
        """Returns a failed result with optional error messages."""
        return GenericResult(succeeded=False, messages=messages)


class PagedList(Generic[T]):
    """
    A generic paginated list that helps manage data split across pages.

    Useful for APIs or UIs to represent a slice of data along with pagination metadata
    like total count, current page, page size, and total pages.
    """

    def __init__(
        self,
        items: List[T],
        total_count: int = 0,
        page_index: int = 0,
        page_size: int = 20,
    ) -> None:
        self.items = items if items is not None else []
        self.total_count = total_count
        self.page_index = page_index
        self.page_size = page_size
        self.total_pages = (total_count + page_size - 1) // page_size


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class FontVariant:
    """
    Represents a single variant of a font family, including weight and style.

    Attributes:
      weight (FontWeight): Numeric font weight (e.g., 400 for Normal, 700 for Bold).
      url (str): URL to the TTF or WOFF2 file for this specific variant.
      style (FontStyle): The style of the font (Normal or Italic).
    """

    url: str
    weight: FontWeight = field(
        default=FontWeight.NORMAL, metadata=enum_dataclass_json_config(FontWeight)
    )
    style: FontStyle = field(
        default=FontStyle.NORMAL, metadata=enum_dataclass_json_config(FontStyle)
    )


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class FontFamily:
    """
    Represents metadata for a font family used in font selection and preview UI.

    Attributes:
      key (str): Internal font key identifier (e.g., "ROBOTO").
      name (str): Display name for the font shown in dropdowns or UI (e.g., "Roboto").
      font_family (str): CSS-compatible font-family name (e.g., "Roboto", "Anek Devanagari").
      variants (List[FontVariant]): List of available weight/style variants for this font.
    """

    key: str
    name: str
    font_family: str
    variants: List[FontVariant] = field(default_factory=list)

    def get_variant(
        self, weight: FontWeight, style: FontStyle = FontStyle.NORMAL
    ) -> Optional[FontVariant]:
        """
        Returns the font variant matching the given weight and style.
        If not found, returns the first available variant as a fallback.

        Args:
            weight (FontWeight): The desired font weight.
            style (FontStyle): The desired font style (default is Normal).

        Returns:
            FontVariant | None: The matching variant, or the first variant if not found.
        """
        for variant in self.variants:
            if variant.weight == weight and variant.style == style:
                return variant

        return self.variants[0] if self.variants else None


ALL_FONT_FAMILIES: List[FontFamily] = [
    FontFamily(
        key="ANANDA",
        name="Ananda",
        font_family="Ananda",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="POPPINS",
        name="Poppins",
        font_family="Poppins",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ROBOTO",
        name="Roboto",
        font_family="Roboto",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ANEK_DEV",
        name="Anek Dev",
        font_family="Anek Devanagari",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ANEK_DEV_CONDENSED",
        name="Anek Dev Condensed",
        font_family="Anek Devanagari Condensed",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ANEK_DEV_EXPANDED",
        name="Anek Dev Expanded",
        font_family="Anek Devanagari Expanded",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ANEK_DEV_SEMI_CONDENSED",
        name="Anek Dev Semi Condensed",
        font_family="Anek Devanagari Semi Condensed",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ANEK_DEV_SEMI_EXPANDED",
        name="Anek Dev Semi Expanded",
        font_family="Anek Devanagari Semi Expanded",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="APARAJITA",
        name="Aparajita",
        font_family="Aparajita",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ARYA",
        name="Arya",
        font_family="Arya",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="BACK_TO_BLACK",
        name="Back To Black",
        font_family="Back To Black",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="BIRDS_OF_PARADISE",
        name="Birds of Paradise",
        font_family="Birds of Paradise",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="BORGSQUAD",
        name="Borgsquad",
        font_family="Borgsquad",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="BORGSQUAD_CONDENSED",
        name="Borgsquad Condensed",
        font_family="Borgsquad Condensed",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="BORGSQUAD_EXPANDED",
        name="Borgsquad Expanded",
        font_family="Borgsquad Expanded",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="CAMPANA_SCRIPT",
        name="Campana Script",
        font_family="Campana Script",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="CREAM_CAKE",
        name="Cream Cake",
        font_family="Cream Cake",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="FAIR_PROSPER",
        name="Fair Prosper",
        font_family="Fair Prosper",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="GIST_DVOT_MOHINI",
        name="Gist Dvot Mohini",
        font_family="Gist Dvot Mohini",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="HELLO_VALENTINA",
        name="Hello Valentina",
        font_family="Hello Valentina",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="HUNTERS",
        name="Hunters",
        font_family="Hunters",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="MANGAL",
        name="Mangal",
        font_family="Mangal",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="MARLOS",
        name="Marlos",
        font_family="Marlos",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="RHODIUM_LIBRE",
        name="Rhodium Libre",
        font_family="Rhodium Libre",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="ROZHA_ONE",
        name="Rozha One",
        font_family="Rozha One",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="SAKITU_BAELAH_CLEAN",
        name="Sakitu Baelah Clean",
        font_family="Sakitu Baelah Clean",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="SAMYAK_DEVANAGARI",
        name="Samyak Devanagari",
        font_family="Samyak Devanagari",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="SANSKRIT_2003",
        name="Sanskrit2003",
        font_family="Sanskrit2003",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="SIGNATURE",
        name="Signature",
        font_family="Signature",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="STORY_OF_BELA",
        name="Story Of Bela",
        font_family="Story Of Bela",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
    FontFamily(
        key="YATRA_ONE",
        name="Yatra One",
        font_family="Yatra One",
        variants=[
            FontVariant(
                weight=FontWeight.BLACK,
                url="https://drawfixpub.b-cdn.net/fonts/20250626/ananda-black.ttf",
            )
        ],
    ),
]
