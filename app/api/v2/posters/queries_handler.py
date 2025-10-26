from datetime import datetime
from enum import Enum
from uuid import uuid4
from bson import ObjectId
from random import shuffle
from pymongo import DESCENDING
from pprint import pformat
from typing import Any, Dict, List, Optional, Tuple, Union, TypeVar
from json import dumps as json_dumps

from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.cache import CacheKey, ICacheStore, ICacheKeyService
from ....core.utils import (
    parse_bool,
    parse_enum,
    json_to_type,
    datetime_now,
    json_default,
    get_short_id,
    build_cursor_paging,
)
from ....core.base import BaseQueryHandler
from ....dtos.common import GenericResult
from ....models.category import CategoryExtendedAttribute
from ....models.iconicleader import IconicLeaderImageType
from ....models.poster import (
    ELEMENT_UNION,
    Poster,
    PosterType,
    PosterExtendedAttribute,
    PosterComponent,
    PosterElement,
    PosterComponentType,
    PosterElementType,
    PosterCategoryMap,
    ElementType,
    PosterDateTagConfigModel,
    PosterDarshanCardConfigModel,
    PosterTemplateConfigModel,
    ElementText,
    ElementImage,
    ElementGroup,
    ElementShape,
    ElementIcon,
)
from ....models.politicalparty import PoliticalParty, PoliticalPartyPoster
from ....schemas.responses import PaginatedResponse, PaginatedTokenPageInfo
from ....enums.common import BackgroundFillType
from .queries import PaginatedByTokenQuery
from .responses import (
    ElementGroupDto,
    ElementTextDto,
    ElementImageDto,
    ElementShapeDto,
    ElementIconDto,
    ELEMENT_DTO_UNION,
    DateTagConfig,
    PaginatedItem,
    TemplateConfig,
    PoliticalConfig,
    DarshanTemplateConfig,
    OwnerDetail,
)

T = TypeVar("T")
_LOGGER = get_logger(__name__)


class _QueryType(Enum):
    NORMAL = 0
    CATEGORY = 1
    PARTY = 2


class _PaginationToken:
    def __init__(self, page: int, direction: str, token: Optional[dict] = None) -> None:
        self.raw = token or {}

        self.page = page
        self.direction = direction
        self.sort_randomly: bool = bool(self.raw.get("sr", False))
        self.pinned_ids: List[str] = self.raw.get("pids", []) or []
        self.pinned_done: bool = bool(self.raw.get("pd", False))
        self.init_published_at = self.raw.get("ipa", datetime_now())

        self._cursor = self._parse_cursor("c")
        self._pinned_cursor = self._parse_cursor("pc")

        self._cursor_next = None
        self._cursor_prev = None
        self._pinned_cursor_next = None
        self._pinned_cursor_prev = None

    def _parse_cursor(self, key: str) -> List[Optional[Union[datetime, str]]]:
        raw_cursor = self.raw.get(key, [])
        if isinstance(raw_cursor, list) and len(raw_cursor) == 2:
            return [raw_cursor[0], raw_cursor[1]]
        return [None, None]

    def update_cursor(
        self,
        items: List[PaginatedItem],
        pinned: bool = False,
    ) -> None:
        if not items:
            return

        _LOGGER.debug("Cursors: %s", [x.cursor for x in items])
        prefix = "_pinned_cursor" if pinned else "_cursor"

        next_cursor = items[-1].cursor
        if next_cursor[0] is not None and next_cursor[1] is not None:
            setattr(self, f"{prefix}_next", list(next_cursor))

        prev_cursor = items[0].cursor
        if prev_cursor[0] is not None and prev_cursor[1] is not None:
            setattr(self, f"{prefix}_prev", list(prev_cursor))

    def get_id(self, pinned: bool = False) -> Optional[str]:
        cursor = self._pinned_cursor if pinned else self._cursor
        return cursor[1] if isinstance(cursor[1], (str, type(None))) else None

    def get_publised_at(self, pinned: bool = False) -> Optional[datetime]:
        cursor = self._pinned_cursor if pinned else self._cursor
        return cursor[0] if isinstance(cursor[0], (datetime, type(None))) else None

    def has_cursor(self, pinned: bool = False) -> bool:
        """Check if a valid cursor (published, id) exists."""
        published, id_ = self._pinned_cursor if pinned else self._cursor
        return published is not None and id_ is not None

    def get_token_cursor(
        self, pinned: bool = False, _type: _QueryType = _QueryType.NORMAL
    ) -> Optional[Dict[str, Any]]:

        cursor_items = self._pinned_cursor if pinned else self._cursor
        if any(x is None for x in cursor_items):
            return None

        published = cursor_items[0]
        _id = cursor_items[1]
        field_map = {
            _QueryType.NORMAL: {
                Poster.Fields.PUBLISHED_AT: published,
                Poster.Fields.ID: _id,
            },
            _QueryType.PARTY: {
                PoliticalPartyPoster.Fields.PUBLISHED_AT: published,
                PoliticalPartyPoster.Fields.ID: _id,
            },
            _QueryType.CATEGORY: {
                PosterCategoryMap.Fields.PUBLISHED_AT: published,
                PosterCategoryMap.Fields.ID: _id,
            },
        }

        return field_map.get(_type)

    def get_token_payload(self, direction: str = "next") -> Optional[Dict[str, Any]]:
        token_data = {
            "sr": self.sort_randomly,
            "pd": self.pinned_done,
            "pids": self.pinned_ids,
            "ipa": self.init_published_at,
        }

        cursor = self._cursor_next if direction == "next" else self._cursor_prev
        if cursor is not None:
            token_data["c"] = cursor

        pinned_cursor = (
            self._pinned_cursor_next
            if direction == "next"
            else self._pinned_cursor_prev
        )
        if direction == self.direction and pinned_cursor is None:
            pinned_cursor = self._pinned_cursor
        if pinned_cursor is not None:
            token_data["pc"] = pinned_cursor

        _LOGGER.debug("Token payload(%s):  %s", direction, token_data)
        return token_data


class PaginatedByTokenQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        poster_repo: Repository[Poster],
        poster_element_repo: Repository[PosterElement],
        poster_component_repo: Repository[PosterComponent],
        poster_category_map_repo: Repository[PosterCategoryMap],
        poster_attribute_repo: Repository[PosterExtendedAttribute],
        category_attr_repo: Repository[CategoryExtendedAttribute],
        party_repo: Repository[PoliticalParty],
        party_poster_repo: Repository[PoliticalPartyPoster],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._poster_repo = poster_repo
        self._poster_attribute_repo = poster_attribute_repo
        self._poster_element_repo = poster_element_repo
        self._poster_component_repo = poster_component_repo
        self._poster_category_map_repo = poster_category_map_repo
        self._category_attr_repo = category_attr_repo
        self._party_repo = party_repo
        self._party_poster_repo = party_poster_repo

    def _validate_item(self, value: Dict[str, Any]) -> Optional[PaginatedItem]:
        id = value.get(Poster.Fields.ID)
        title = value.get(Poster.Fields.TITLE)
        created_at = value.get(Poster.Fields.CREATED_AT)
        published_at = value.get(Poster.Fields.PUBLISHED_AT)
        created_by = value.get(Poster.Fields.CREATED_BY)

        if not all(
            [
                isinstance(id, str),
                isinstance(title, str),
                isinstance(created_at, datetime),
                isinstance(published_at, datetime),
            ]
        ):
            _LOGGER.debug(
                "Validation failed for poster fields: id=%s (type=%s), title=%s (type=%s), "
                "created_at=%s (type=%s), published_at=%s (type=%s)",
                id,
                type(id),
                title,
                type(title),
                created_at,
                type(created_at),
                published_at,
                type(published_at),
            )
            return None

        _LOGGER.debug("Poster validated: id=%s, title=%s", id, title)

        short_id = ObjectId(created_by) if created_by else uuid4()
        return PaginatedItem(
            id=id,  # type: ignore
            title=title,  # type: ignore
            created_at=created_at,  # type: ignore
            published_at=published_at,  # type: ignore
            owner=OwnerDetail(
                id=created_by, name=get_short_id(short_id)  # type: ignore
            ),
        )

    def _get_element_instance(
        self, element: PosterElement, component: Optional[PosterComponent]
    ) -> Optional[ELEMENT_UNION]:
        if element.type == PosterElementType.NORMAL:
            if not element.element_type:
                return None

            match element.element_type:
                case ElementType.TEXT:
                    return element.text_element
                case ElementType.IMAGE:
                    return element.image_element
                case ElementType.ICON:
                    return element.icon_element
                case ElementType.SHAPE:
                    return element.shape_element
                case ElementType.GROUP:
                    return element.group_element
            return None

        if not component:
            _LOGGER.debug("Invalid component entity for element id %s", element.id)
            return None

        if element.component_customized:
            _LOGGER.debug(
                "Using customized component element for element_id=%s", element.id
            )
            match component.element_type:
                case ElementType.TEXT:
                    return element.text_element
                case ElementType.IMAGE:
                    return element.image_element
                case ElementType.ICON:
                    return element.icon_element
                case ElementType.SHAPE:
                    return element.shape_element
                case ElementType.GROUP:
                    return element.group_element
            return None

        _LOGGER.debug(
            "Fetching component element by type=%s for element_id=%s",
            component.element_type,
            element.id,
        )

        match component.element_type:
            case ElementType.TEXT:
                return component.text_element
            case ElementType.IMAGE:
                return component.image_element
            case ElementType.ICON:
                return component.icon_element
            case ElementType.SHAPE:
                return component.shape_element
            case ElementType.GROUP:
                return component.group_element
        return None

    def _get_element_dto_instance(
        self, element: ELEMENT_UNION
    ) -> Optional[ELEMENT_DTO_UNION]:

        if isinstance(element, ElementText):
            return ElementTextDto.from_model(element)

        if isinstance(element, ElementImage):
            return ElementImageDto.from_model(element)

        if isinstance(element, ElementShape):
            return ElementShapeDto.from_model(element)

        if isinstance(element, ElementIcon):
            return ElementIconDto.from_model(element)

        if isinstance(element, ElementGroup):
            return ElementGroupDto.from_model(element)

        return None

    def _get_template_configs(
        self,
        attributes: List[PosterExtendedAttribute],
        elements_with_component: List[Tuple[PosterElement, Optional[PosterComponent]]],
        template_ids: Optional[List[str]] = None,
    ) -> Optional[Dict[str, TemplateConfig]]:

        if not template_ids:
            _LOGGER.debug("No template_ids provided.")
            return None

        if not (
            configs := [
                (x.external_id, _cnf)
                for x in attributes
                if x.key == PosterExtendedAttribute.Keys.TEMPLATE_CONFIG
                and x.json_val
                and x.external_id in template_ids
                and (_cnf := json_to_type(PosterTemplateConfigModel, x.json_val))
            ]
        ):
            _LOGGER.debug(
                "No valid template configs found for template_ids: %s", template_ids
            )
            return None

        if not (
            elements := {
                _el.id: _instance
                for _el, _comp in elements_with_component
                if _el.is_template_element
                and (_instance := self._get_element_instance(_el, _comp))
            }
        ):
            _LOGGER.debug(
                "No template elements found for template_ids: %s", template_ids
            )
            return None

        _LOGGER.debug("Processing %d template configs", len(configs))

        template_configs: Dict[str, TemplateConfig] = {}
        for template_id, config in configs:
            _LOGGER.debug("Creating TemplateConfig for template_id: %s", template_id)

            template_config = TemplateConfig(
                dp_enabled=config.dp_enabled,
                dp_priority=config.dp_priority,
                name_enabled=config.name_enabled,
                designation_enabled=config.designation_enabled,
                contacts_enabled=config.contacts_enabled,
                contacts_icon_key=config.contacts_icon_key,
                contacts_text_key=config.contacts_text_key,
                contacts_limit=config.contacts_limit,
                contacts_icons=config.contacts_icons,
                social_link_enabled=config.social_link_enabled,
                social_link_icon_key=config.social_link_icon_key,
                social_link_text_key=config.social_link_text_key,
                social_link_orders=config.social_link_orders,
                social_link_icons=config.social_link_icons,
                social_link_limit=config.social_link_limit,
                address_enabled=config.address_enabled,
                address_icon_key=config.address_icon_key,
                address_text_key=config.address_text_key,
            )

            if (
                template_config.dp_enabled
                and config.dp_element_id
                and (_element := elements.get(config.dp_element_id))
            ):
                _LOGGER.debug("Loading Dp element for template_id: %s", template_id)
                template_config.dp = ElementImageDto.from_model(_element)  # type: ignore

            if (
                template_config.name_enabled
                and config.name_element_id
                and (_element := elements.get(config.name_element_id))
            ):
                _LOGGER.debug(
                    "Loading DisplayName element for template_id: %s", template_id
                )
                template_config.name = ElementTextDto.from_model(_element)

            if (
                template_config.designation_enabled
                and config.designation_element_id
                and (_element := elements.get(config.designation_element_id))
            ):
                _LOGGER.debug(
                    "Loading Designation element for template_id: %s", template_id
                )
                template_config.designation = ElementTextDto.from_model(_element)

            if (
                template_config.social_link_enabled
                and config.social_link_container_element_id
                and (
                    _container := elements.get(config.social_link_container_element_id)
                )
                and config.social_link_element_id
                and (_element := elements.get(config.social_link_element_id))
            ):
                _LOGGER.debug(
                    "Loading SocialLink element for template_id: %s", template_id
                )
                template_config.social_link_container = ElementGroupDto.from_model(
                    _container
                )
                template_config.social_link = (
                    ElementTextDto.from_model(_element)
                    if isinstance(_element, ElementText)
                    else ElementGroupDto.from_model(_element)
                )

            if (
                template_config.contacts_enabled
                and config.contacts_container_element_id
                and (_container := elements.get(config.contacts_container_element_id))
            ):
                template_config.contacts_container = ElementGroupDto.from_model(
                    _container
                )

                if config.contacts_phone_element_id and (
                    _element := elements.get(config.contacts_phone_element_id)
                ):
                    _LOGGER.debug(
                        "Loading PhoneNumber element for template_id: %s", template_id
                    )
                    template_config.phone_number = (
                        ElementTextDto.from_model(_element)
                        if isinstance(_element, ElementText)
                        else ElementGroupDto.from_model(_element)
                    )

                if config.contacts_email_element_id and (
                    _element := elements.get(config.contacts_email_element_id)
                ):
                    _LOGGER.debug(
                        "Loading EmailId element for template_id: %s", template_id
                    )
                    template_config.email_id = (
                        ElementTextDto.from_model(_element)
                        if isinstance(_element, ElementText)
                        else ElementGroupDto.from_model(_element)
                    )

            if (
                template_config.address_enabled
                and config.address_element_id
                and (_element := elements.get(config.address_element_id))
            ):
                _LOGGER.debug(
                    "Loading Address element for template_id: %s", template_id
                )
                template_config.address = (
                    ElementTextDto.from_model(_element)
                    if isinstance(_element, ElementText)
                    else ElementGroupDto.from_model(_element)
                )

            template_configs[template_id] = template_config

        return template_configs

    def _get_darshan_config(
        self,
        attributes: List[PosterExtendedAttribute],
        elements_with_component: List[Tuple[PosterElement, Any]],
    ) -> Optional[DarshanTemplateConfig]:

        if not (
            element := next(
                (
                    self._get_element_instance(ele, comp)
                    for ele, comp in elements_with_component
                    if ele.type == PosterElementType.COMPONENT
                    and not ele.is_template_element
                    and ele.component_id
                    and ele.component_type == PosterComponentType.DARSHAN_CARD
                    and comp
                ),
                None,
            )
        ):
            _LOGGER.debug("No DARSHAN_CARD component found in elements.")
            return None

        if not isinstance(element, ElementGroup) or not (
            config := next(
                (
                    y
                    for x in attributes
                    if x.key == PosterExtendedAttribute.Keys.DARSHAN_CONFIG
                    and x.json_val
                    and (y := json_to_type(PosterDarshanCardConfigModel, x.json_val))
                ),
                None,
            )
        ):
            _LOGGER.debug(
                "Element is not ElementGroup or no valid DARSHAN_CONFIG found."
            )
            return None

        _LOGGER.debug(
            "Loaded DARSHAN_CONFIG: god=%s, title=%s", config.god, config.title
        )

        return DarshanTemplateConfig(
            element=ElementGroupDto.from_model(element),
            god=config.god,
            god_key=config.god_key,
            title=config.title,
            title_key=config.title_key,
            date_key=config.date_key,
            date_type=config.date_type,
            date_format=config.date_format,
        )

    def _get_date_tag_config(
        self,
        attributes: List[PosterExtendedAttribute],
        elements_with_component: List[Tuple[PosterElement, Optional[PosterComponent]]],
    ) -> Optional[DateTagConfig]:

        if not (
            element := next(
                (
                    self._get_element_instance(ele, comp)
                    for ele, comp in elements_with_component
                    if ele.type == PosterElementType.COMPONENT
                    and not ele.is_template_element
                    and ele.component_id
                    and ele.component_type == PosterComponentType.DATE_TAG
                    and comp
                ),
                None,
            )
        ):
            _LOGGER.debug("No DATE_TAG component found in elements.")
            return None

        if not isinstance(element, ElementText):
            _LOGGER.debug(
                "DATE_TAG element is not of type ElementText: got %s", type(element)
            )
            return None

        config = next(
            (
                _config
                for x in attributes
                if x.key == PosterExtendedAttribute.Keys.DATE_TAG_CONFIG
                and x.json_val
                and (_config := json_to_type(PosterDateTagConfigModel, x.json_val))
            ),
            PosterDateTagConfigModel(),
        )

        _LOGGER.debug(
            "Loaded DATE_TAG config: type=%s, format=%s",
            config.date_type,
            config.date_format,
        )

        if (
            config.bg_image_url
            and element.background
            and element.background.fill_type == BackgroundFillType.IMAGE
        ):
            _LOGGER.debug("Overriding DATE_TAG background image with config URL.")
            element.background.image_url = config.bg_image_url

        return DateTagConfig(
            text=ElementTextDto.from_model(element),
            allow_toggle=config.allow_toggle,
            type=config.date_type,
            format=config.date_format,
        )

    def _get_party_logo_element(
        self,
        elements_with_component: List[Tuple[PosterElement, Optional[PosterComponent]]],
    ) -> Optional[ElementImageDto]:

        if not (
            element := next(
                (
                    self._get_element_instance(ele, comp)
                    for ele, comp in elements_with_component
                    if ele.type == PosterElementType.COMPONENT
                    and not ele.is_template_element
                    and ele.component_id
                    and ele.component_type == PosterComponentType.PARTY_LOGO
                    and comp
                ),
                None,
            )
        ):
            _LOGGER.debug("No PARTY_LOGO component found in elements.")
            return None

        if not isinstance(element, ElementImage):
            _LOGGER.debug(
                "PARTY_LOGO element is not of type ElementImage: got %s", type(element)
            )
            return None

        return ElementImageDto.from_model(element)

    def _get_elements(
        self, elements: List[Tuple[PosterElement, Optional[PosterComponent]]]
    ) -> Optional[List[ELEMENT_DTO_UNION]]:
        items: List[ELEMENT_DTO_UNION] = []

        for ele, comp in elements:
            if ele.is_template_element:
                continue

            if ele.type == PosterElementType.COMPONENT:
                if not comp or comp.type != PosterComponentType.CUSTOM:
                    continue

            _LOGGER.debug(
                "Processing NORMAL element: id=%s, type=%s", ele.id, ele.element_type
            )

            if not (element := self._get_element_instance(ele, comp)):
                _LOGGER.debug(
                    "No element instance created for element_id=%s with type=%s",
                    ele.id,
                    ele.type,
                )
                continue

            if not (dto := self._get_element_dto_instance(element)):
                _LOGGER.debug(
                    "No DTO created for element_id=%s with type=%s",
                    ele.id,
                    ele.element_type,
                )
                continue

            items.append(dto)

        return items if items else None

    def _process_items(
        self,
        items: List[Any],
        key: str = "poster",
        query_type: _QueryType = _QueryType.NORMAL,
        max_count: Optional[int] = None,
    ) -> List[PaginatedItem]:
        paginated_items: List[PaginatedItem] = []

        for it in items:
            if max_count and len(paginated_items) >= max_count:
                break

            if not isinstance(it, dict):
                _LOGGER.warning("Skipped non-dict item: %s", type(it))
                continue

            if not (pit := it.get(key)) or not isinstance(pit, dict):
                _LOGGER.debug("Skipped item with missing or invalid key: %s", key)
                continue

            if not (model := self._validate_item(pit)):
                continue

            model.width_px = pit.get(Poster.Fields.WIDTH_PX, 1440)
            model.height_px = pit.get(Poster.Fields.HEIGHT_PX, 1440)
            model.poster_url = pit.get(Poster.Fields.POSTER_URL)
            model.video_url = pit.get(Poster.Fields.VIDEO_URL)
            model.video_download_url = pit.get(Poster.Fields.VIDEO_DOWNLOAD_URL)
            model.template_ids = (
                template_ids
                if query_type == _QueryType.PARTY
                and (template_ids := it.get(PoliticalPartyPoster.Fields.TEMPLATE_IDS))
                else pit.get(Poster.Fields.TEMPLATE_IDS)
            )

            model.type = parse_enum(
                PosterType, pit.get(Poster.Fields.TYPE_ID, PosterType.PHOTO.value)
            )
            model.is_premium = parse_bool(pit.get(Poster.Fields.IS_PREMIUM), True)
            model.edit_separately = parse_bool(
                pit.get(Poster.Fields.EDIT_SEPARATELY), False
            )

            attributes = [
                attr
                for x in it.get("attributes", [])
                if (attr := self._poster_attribute_repo.to_entity(x))
            ]
            _LOGGER.debug(
                "Parsed %d attributes for poster_id=%s", len(attributes), model.id
            )

            elements_with_component = [
                (
                    ele,
                    self._poster_component_repo.to_entity(
                        next(iter(x.get("components", [])), None)
                    ),
                )
                for x in it.get("elements", [])
                if x and (ele := self._poster_element_repo.to_entity(x))
            ]
            _LOGGER.debug(
                "Parsed %d elements for poster_id=%s",
                len(elements_with_component),
                model.id,
            )

            model.template_configs = self._get_template_configs(
                template_ids=model.template_ids,
                attributes=attributes,
                elements_with_component=elements_with_component,
            )
            model.elements = self._get_elements(elements_with_component)
            model.darshan_config = self._get_darshan_config(
                attributes=attributes, elements_with_component=elements_with_component
            )
            model.date_tag_config = self._get_date_tag_config(
                attributes=attributes, elements_with_component=elements_with_component
            )

            party_logo = self._get_party_logo_element(elements_with_component)
            model.political_config = PoliticalConfig(
                leaders_enabled=parse_bool(
                    pit.get(Poster.Fields.ALLOW_ICONIC_LEADERS), False
                ),
                leaders_limit=pit.get(Poster.Fields.ICONIC_LEADERS_LIMIT),
                leaders_image_type=parse_enum(
                    IconicLeaderImageType,
                    pit.get(
                        Poster.Fields.ICONIC_LEADERS_IMAGE_TYPE,
                        IconicLeaderImageType.RECTANGLE.value,
                    ),
                ),
                party_logo=party_logo,
                party_logo_enabled=party_logo is not None,
            )

            cursor_mapping = {
                _QueryType.PARTY: (
                    it.get(PoliticalPartyPoster.Fields.PUBLISHED_AT),
                    it.get(PoliticalPartyPoster.Fields.ID),
                ),
                _QueryType.CATEGORY: (
                    it.get(PosterCategoryMap.Fields.PUBLISHED_AT),
                    it.get(PosterCategoryMap.Fields.ID),
                ),
                _QueryType.NORMAL: (
                    it.get(Poster.Fields.PUBLISHED_AT),
                    it.get(Poster.Fields.ID),
                ),
            }
            model.cursor = cursor_mapping.get(query_type, (None, None))

            _LOGGER.debug("Finished processing poster_id=%s", model.id)
            paginated_items.append(model)

        return paginated_items

    async def _get_party_posters(
        self,
        cache_key: CacheKey,
        query: PaginatedByTokenQuery,
        poster_filter: Dict[str, Any],
        poster_projection: Dict[str, Union[int, str]],
        attribute_keys: List[str],
    ) -> GenericResult[PaginatedResponse[PaginatedItem]]:
        try:
            token = _PaginationToken(query.page, query.direction, query.token)
            _LOGGER.debug("PageToken: %s", query.token)

            if not query.token and (
                party := await self._party_repo.get_async_collection().find_one(
                    {
                        PoliticalParty.Fields.IS_ACTIVE: True,
                        PoliticalParty.Fields.DELETED: False,
                        PoliticalParty.Fields.ID: query.party_id,
                    },
                    {
                        PoliticalParty.Fields.ID: 1,
                        PoliticalParty.Fields.PINNED_POSTER_IDS: 1,
                        PoliticalParty.Fields.PINNED_POSTER_STATE_MAPS: 1,
                    },
                )
            ):
                _state_maps = party.get(
                    PoliticalParty.Fields.PINNED_POSTER_STATE_MAPS, {}
                )

                token.pinned_ids = [
                    pid
                    for pid in party.get(PoliticalParty.Fields.PINNED_POSTER_IDS, [])
                    if pid not in _state_maps
                    or query.state_id in _state_maps.get(pid, [])
                ]

                _LOGGER.debug(
                    "Resolved pinned_ids from party: %s", pformat(token.pinned_ids)
                )

            and_filter: List[Dict[str, Any]] = [
                {
                    "$or": [
                        {PoliticalPartyPoster.Fields.EXPIRED_AT: {"$exists": False}},
                        {
                            PoliticalPartyPoster.Fields.EXPIRED_AT: {
                                "$gt": datetime_now()
                            }
                        },
                    ]
                },
                {
                    "$or": [
                        {PoliticalPartyPoster.Fields.STATE_IDS: {"$exists": False}},
                        {PoliticalPartyPoster.Fields.STATE_IDS: {"$size": 0}},
                        {
                            PoliticalPartyPoster.Fields.STATE_IDS: {
                                "$in": [query.state_id]
                            }
                        },
                    ],
                },
            ]

            if query.has_valid_language_id():
                and_filter.append(
                    {
                        "$or": [
                            {
                                PoliticalPartyPoster.Fields.LANGUAGE_IDS: {
                                    "$exists": False
                                }
                            },
                            {PoliticalPartyPoster.Fields.LANGUAGE_IDS: {"$size": 0}},
                            {
                                PoliticalPartyPoster.Fields.LANGUAGE_IDS: query.language_id
                            },
                        ]
                    }
                )

            data_facet = [
                {
                    "$lookup": {
                        "from": Poster.__collection__,
                        "localField": PoliticalPartyPoster.Fields.POSTER_ID,
                        "foreignField": Poster.Fields.ID,
                        "pipeline": [
                            {"$match": poster_filter},
                            {"$project": poster_projection},
                        ],
                        "as": "poster",
                    }
                },
                {"$unwind": "$poster"},
                {
                    "$lookup": {
                        "from": PosterElement.__collection__,
                        "localField": PoliticalPartyPoster.Fields.POSTER_ID,
                        "foreignField": PosterElement.F.POSTER_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    PosterElement.F.IS_ACTIVE: True,
                                    PosterElement.F.DELETED: False,
                                }
                            },
                            {
                                "$lookup": {
                                    "from": PosterComponent.__collection__,
                                    "localField": PosterElement.F.COMPONENT_ID,
                                    "foreignField": PosterComponent.F.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                PosterComponent.F.IS_ACTIVE: True,
                                                PosterComponent.F.DELETED: False,
                                            }
                                        }
                                    ],
                                    "as": "components",
                                }
                            },
                        ],
                        "as": "elements",
                    }
                },
                {
                    "$lookup": {
                        "from": PosterExtendedAttribute.__collection__,
                        "localField": PoliticalPartyPoster.Fields.POSTER_ID,
                        "foreignField": PosterExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    PosterExtendedAttribute.Fields.IS_ACTIVE: True,
                                    PosterExtendedAttribute.Fields.KEY: {
                                        "$in": attribute_keys
                                    },
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
            ]

            party_poster_coll = self._party_poster_repo.get_async_collection()
            sort_specs = [(PoliticalPartyPoster.Fields.PUBLISHED_AT, DESCENDING)]
            tie_breakers = [(PoliticalPartyPoster.Fields.ID, DESCENDING)]

            async def _load_items(
                max_results: int, load_pinned: bool = False
            ) -> List[PaginatedItem]:
                list_items: List[PaginatedItem] = []
                filters = {
                    PoliticalPartyPoster.Fields.DELETED: False,
                    PoliticalPartyPoster.Fields.IS_ACTIVE: True,
                    PoliticalPartyPoster.Fields.IS_PUBLISHED: True,
                    PoliticalPartyPoster.Fields.PARTY_ID: query.party_id,
                    PoliticalPartyPoster.Fields.PUBLISHED_AT: {
                        "$exists": True,
                        "$lte": token.init_published_at,
                    },
                }

                if load_pinned and token.pinned_ids:
                    filters[PoliticalPartyPoster.Fields.POSTER_ID] = {
                        "$in": token.pinned_ids
                    }
                    _LOGGER.debug(
                        "Loading pinned posters with IDs: %s", pformat(token.pinned_ids)
                    )
                elif token.pinned_ids:
                    filters[PoliticalPartyPoster.Fields.POSTER_ID] = {
                        "$nin": token.pinned_ids
                    }
                    _LOGGER.debug(
                        "Excluding pinned posters: %s", pformat(token.pinned_ids)
                    )

                cursor_filter, cursor_sort = build_cursor_paging(
                    direction=query.direction,
                    sort_spec=sort_specs,
                    tie_breakers=tie_breakers,
                    cursor=token.get_token_cursor(load_pinned, _QueryType.PARTY),
                )

                while True:
                    _and_filters = [*and_filter]

                    if cursor_filter:
                        _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                        _and_filters.append(cursor_filter)

                    pipeline = [
                        {"$match": {**filters, "$and": _and_filters}},
                        {"$sort": dict(cursor_sort)},
                        {"$limit": max_results},
                        {
                            "$project": {
                                PoliticalPartyPoster.Fields.ID: 1,
                                PoliticalPartyPoster.Fields.POSTER_ID: 1,
                                PoliticalPartyPoster.Fields.PUBLISHED_AT: 1,
                                PoliticalPartyPoster.Fields.TEMPLATE_IDS: 1,
                            }
                        },
                        {
                            "$facet": {
                                "data": data_facet,
                                "lastSeen": [
                                    {
                                        "$group": {
                                            "_id": None,
                                            "last": {"$last": "$$ROOT"},
                                        }
                                    },
                                    {"$replaceWith": "$last"},
                                    {
                                        "$project": {
                                            PoliticalPartyPoster.Fields.ID: 1,
                                            PoliticalPartyPoster.Fields.PUBLISHED_AT: 1,
                                        }
                                    },
                                ],
                            }
                        },
                    ]

                    _LOGGER.debug(
                        "Running aggregation pipeline: %s",
                        json_dumps(pipeline, default=json_default),
                    )
                    command_cursor = party_poster_coll.aggregate(pipeline)
                    result = next(iter(await command_cursor.to_list(None)), {})
                    last_seen = next(iter(result.get("lastSeen", [])), None)
                    if not result or not last_seen:
                        _LOGGER.info(
                            "No results returned from aggregation. Breaking pagination loop."
                        )
                        break

                    processed_items = self._process_items(
                        query_type=_QueryType.CATEGORY,
                        items=result.get("data", []),
                        max_count=(max_results - len(list_items)),
                    )
                    _LOGGER.debug("Fetched %d posters", len(processed_items))
                    list_items.extend(processed_items)

                    if len(list_items) >= max_results:
                        list_items = list_items[: query.max_results]
                        _LOGGER.info("Reached max results limit.")
                        break

                    cursor_filter, cursor_sort = build_cursor_paging(
                        direction=query.direction,
                        sort_spec=sort_specs,
                        tie_breakers=tie_breakers,
                        cursor=(
                            {
                                PoliticalPartyPoster.Fields.PUBLISHED_AT: last_seen.get(
                                    PoliticalPartyPoster.Fields.PUBLISHED_AT
                                ),
                                PoliticalPartyPoster.Fields.ID: last_seen.get(
                                    PoliticalPartyPoster.Fields.ID
                                ),
                            }
                            if isinstance(last_seen, dict)
                            else None
                        ),
                    )
                    _LOGGER.debug(
                        "Continuing pagination with filter: %s | sort: %s",
                        cursor_filter,
                        cursor_sort,
                    )

                return list_items

            merged_items: List[PaginatedItem] = []
            if query.direction == "next":
                token.page += 1
                if token.pinned_ids and not token.pinned_done:
                    items = await _load_items(len(token.pinned_ids), True)

                    token.update_cursor(items, True)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < query.max_results:
                    token.pinned_done = True
                    remaining_count = query.max_results - fetched_count
                    items = await _load_items(remaining_count)
                    token.update_cursor(items)
                    merged_items.extend(items)

            elif query.direction == "prev":
                token.page -= 1
                if token.has_cursor():
                    items = await _load_items(query.max_results)
                    items.reverse()
                    token.update_cursor(items)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < query.max_results and token.pinned_ids:
                    remaining_count = query.max_results - fetched_count
                    items = await _load_items(remaining_count, True)
                    items.reverse()
                    token.update_cursor(items, True)
                    merged_items[:0] = items

            response = PaginatedResponse.success(
                items=merged_items,
                info_type=PaginatedTokenPageInfo,
                next_page_token=(
                    query.generate_token(
                        payload=token.get_token_payload("next"), direction="next"
                    )
                    if len(merged_items) >= query.max_results
                    else None
                ),
                previous_page_token=(
                    query.generate_token(
                        payload=token.get_token_payload("prev"), direction="prev"
                    )
                    if query.token and token.page != 1
                    else None
                ),
            )

            await self._cache_store.set_async(cache_key, response)
            return GenericResult(succeeded=True, data=response)

        except Exception as exc:
            _LOGGER.exception("Error while fetching party posters")
            return GenericResult.fail(["Failed to fetch posters", str(exc)])

    async def _get_category_posters(
        self,
        cache_key: CacheKey,
        query: PaginatedByTokenQuery,
        poster_filter: Dict[str, Any],
        poster_projection: Dict[str, Union[int, str]],
        attribute_keys: List[str],
    ) -> GenericResult[PaginatedResponse[PaginatedItem]]:
        try:
            token = _PaginationToken(query.page, query.direction, query.token)
            _LOGGER.debug("PageToken: %s", query.token)
            current_time = datetime_now()

            if not query.token and (
                entities := await self._category_attr_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        CategoryExtendedAttribute.Fields.IS_ACTIVE: True,
                        CategoryExtendedAttribute.Fields.ENTITY_ID: {
                            "$in": query.category_ids
                        },
                        CategoryExtendedAttribute.Fields.KEY: {
                            "$in": [
                                CategoryExtendedAttribute.K.PC.PINNED_POSTER_ID,
                                CategoryExtendedAttribute.K.PC.ENABLE_POSTER_RANDOM_SORTING,
                            ]
                        },
                    }
                )
            ):

                token.pinned_ids = [
                    x.text
                    for x in entities
                    if x.key == CategoryExtendedAttribute.K.PC.PINNED_POSTER_ID
                    and x.text
                    and len(x.text) == 24
                ]

                token.sort_randomly = next(
                    (
                        x.boolean
                        for x in entities
                        if x.key
                        == CategoryExtendedAttribute.K.PC.ENABLE_POSTER_RANDOM_SORTING
                        and x.boolean is not None
                    ),
                    False,
                )

                _LOGGER.debug(
                    "Resolved pinned_ids from category: %s", pformat(token.pinned_ids)
                )

            and_filter = [
                {
                    "$or": [
                        {PosterCategoryMap.Fields.EXPIRED_AT: {"$exists": False}},
                        {PosterCategoryMap.Fields.EXPIRED_AT: {"$gt": current_time}},
                    ]
                },
            ]

            if query.has_valid_language_id():
                and_filter.append(
                    {
                        "$or": [
                            {PosterCategoryMap.Fields.LANGUAGE_IDS: {"$exists": False}},
                            {PosterCategoryMap.Fields.LANGUAGE_IDS: {"$size": 0}},
                            {PosterCategoryMap.Fields.LANGUAGE_IDS: query.language_id},
                        ]
                    }
                )

            data_facet = [
                {
                    "$lookup": {
                        "from": Poster.__collection__,
                        "localField": PosterCategoryMap.Fields.POSTER_ID,
                        "foreignField": Poster.Fields.ID,
                        "pipeline": [
                            {"$match": poster_filter},
                            {"$project": poster_projection},
                        ],
                        "as": "poster",
                    }
                },
                {"$unwind": "$poster"},
                {
                    "$lookup": {
                        "from": PosterElement.__collection__,
                        "localField": PosterCategoryMap.Fields.POSTER_ID,
                        "foreignField": PosterElement.F.POSTER_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    PosterElement.F.IS_ACTIVE: True,
                                    PosterElement.F.DELETED: False,
                                }
                            },
                            {
                                "$lookup": {
                                    "from": PosterComponent.__collection__,
                                    "localField": PosterElement.F.COMPONENT_ID,
                                    "foreignField": PosterComponent.F.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                PosterComponent.F.IS_ACTIVE: True,
                                                PosterComponent.F.DELETED: False,
                                            }
                                        }
                                    ],
                                    "as": "components",
                                }
                            },
                        ],
                        "as": "elements",
                    }
                },
                {
                    "$lookup": {
                        "from": PosterExtendedAttribute.__collection__,
                        "localField": PosterCategoryMap.Fields.POSTER_ID,
                        "foreignField": PosterExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    PosterExtendedAttribute.Fields.IS_ACTIVE: True,
                                    PosterExtendedAttribute.Fields.KEY: {
                                        "$in": attribute_keys
                                    },
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
            ]

            category_map_coll = self._poster_category_map_repo.get_async_collection()
            sort_specs = [(PosterCategoryMap.Fields.PUBLISHED_AT, DESCENDING)]
            tie_breakers = [(PosterCategoryMap.Fields.ID, DESCENDING)]

            async def _load_items(
                max_results: int, load_pinned: bool = False
            ) -> List[PaginatedItem]:
                list_items: List[PaginatedItem] = []

                filters = {
                    PosterCategoryMap.Fields.DELETED: False,
                    PosterCategoryMap.Fields.IS_ACTIVE: True,
                    PosterCategoryMap.Fields.IS_PUBLISHED: True,
                    PosterCategoryMap.Fields.CATEGORY_ID: {"$in": query.category_ids},
                    PosterCategoryMap.Fields.PUBLISHED_AT: {
                        "$exists": True,
                        "$lte": token.init_published_at,
                    },
                }

                if load_pinned and token.pinned_ids:
                    filters[PosterCategoryMap.Fields.POSTER_ID] = {
                        "$in": token.pinned_ids
                    }
                    _LOGGER.debug(
                        "Loading pinned posters with IDs: %s", pformat(token.pinned_ids)
                    )
                elif token.pinned_ids:
                    filters[PosterCategoryMap.Fields.POSTER_ID] = {
                        "$nin": token.pinned_ids
                    }
                    _LOGGER.debug(
                        "Excluding pinned posters: %s", pformat(token.pinned_ids)
                    )

                cursor_filter, cursor_sort = build_cursor_paging(
                    direction=query.direction,
                    sort_spec=sort_specs,
                    tie_breakers=tie_breakers,
                    cursor=token.get_token_cursor(load_pinned, _QueryType.CATEGORY),
                )
                while True:
                    _and_filters = [*and_filter]

                    if cursor_filter:
                        _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                        _and_filters.append(cursor_filter)

                    pipeline = [
                        {"$match": {**filters, "$and": _and_filters}},
                        {"$sort": dict(cursor_sort)},
                        {"$limit": max_results},
                        {
                            "$project": {
                                PosterCategoryMap.Fields.ID: 1,
                                PosterCategoryMap.Fields.POSTER_ID: 1,
                                PosterCategoryMap.Fields.PUBLISHED_AT: 1,
                            }
                        },
                        {
                            "$facet": {
                                "data": data_facet,
                                "lastSeen": [
                                    {
                                        "$group": {
                                            "_id": None,
                                            "last": {"$last": "$$ROOT"},
                                        }
                                    },
                                    {"$replaceWith": "$last"},
                                    {
                                        "$project": {
                                            PosterCategoryMap.Fields.ID: 1,
                                            PosterCategoryMap.Fields.PUBLISHED_AT: 1,
                                        }
                                    },
                                ],
                            }
                        },
                    ]

                    _LOGGER.debug(
                        "Running aggregation pipeline: %s",
                        json_dumps(pipeline, default=json_default),
                    )

                    command_cursor = category_map_coll.aggregate(pipeline)
                    result = next(iter(await command_cursor.to_list(None)), {})
                    last_seen = next(iter(result.get("lastSeen", [])), None)
                    if not result or not last_seen:
                        _LOGGER.info(
                            "No results returned from aggregation. Breaking pagination loop."
                        )
                        break

                    processed_items = self._process_items(
                        query_type=_QueryType.CATEGORY,
                        items=result.get("data", []),
                        max_count=(max_results - len(list_items)),
                    )
                    _LOGGER.debug("Fetched %d posters", len(processed_items))
                    list_items.extend(processed_items)

                    if len(list_items) >= max_results:
                        list_items = list_items[: query.max_results]
                        _LOGGER.info("Reached max results limit.")
                        break

                    cursor_filter, cursor_sort = build_cursor_paging(
                        direction=query.direction,
                        sort_spec=sort_specs,
                        tie_breakers=tie_breakers,
                        cursor=(
                            {
                                PosterCategoryMap.Fields.PUBLISHED_AT: last_seen.get(
                                    PosterCategoryMap.Fields.PUBLISHED_AT
                                ),
                                PosterCategoryMap.Fields.ID: last_seen.get(
                                    PosterCategoryMap.Fields.ID
                                ),
                            }
                            if isinstance(last_seen, dict)
                            else None
                        ),
                    )
                    _LOGGER.debug(
                        "Continuing pagination with filter: %s | sort: %s",
                        cursor_filter,
                        cursor_sort,
                    )

                return list_items

            merged_items: List[PaginatedItem] = []
            if query.direction == "next":
                token.page += 1
                if token.pinned_ids and not token.pinned_done:
                    items = await _load_items(len(token.pinned_ids), True)

                    token.update_cursor(items, True)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < query.max_results:
                    token.pinned_done = True
                    remaining_count = query.max_results - fetched_count
                    items = await _load_items(remaining_count)
                    token.update_cursor(items)
                    merged_items.extend(items)

            elif query.direction == "prev":
                token.page -= 1
                if token.has_cursor():
                    items = await _load_items(query.max_results)
                    items.reverse()
                    token.update_cursor(items)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if (
                    fetched_count < query.max_results
                    and token.pinned_ids
                ):
                    remaining_count = query.max_results - fetched_count
                    items = await _load_items(remaining_count, True)
                    items.reverse()
                    token.update_cursor(items, True)
                    merged_items[:0] = items


            if token.sort_randomly:
                shuffle(merged_items)
            
            response = PaginatedResponse.success(
                items=merged_items,
                info_type=PaginatedTokenPageInfo,
                next_page_token=(
                    query.generate_token(
                        payload=token.get_token_payload("next"), direction="next"
                    )
                    if len(merged_items) >= query.max_results
                    else None
                ),
                previous_page_token=(
                    query.generate_token(
                        payload=token.get_token_payload("prev"), direction="prev"
                    )
                    if query.token and token.page != 1
                    else None
                ),
            )

            await self._cache_store.set_async(cache_key, response)
            return GenericResult(succeeded=True, data=response)

        except Exception as exc:
            _LOGGER.exception("Error while fetching party posters")
            return GenericResult.fail(["Failed to fetch posters", str(exc)])

    async def handle(
        self, query: PaginatedByTokenQuery
    ) -> GenericResult[PaginatedResponse[PaginatedItem]]:
        """
        Handles the retrieval of paginated posters based on the given query.

        This method first checks the cache using the provided cache key unless explicitly bypassed.
        If no cached result is found, it constructs the appropriate filters and projection
        for posters and delegates to the relevant method based on query type:

        - `_get_party_posters` if both party_id and state_id are present.
        - `_get_category_posters` if category_ids are provided.

        Returns:
            GenericResult containing a PaginatedResponse of PaginatedItem.
            If no valid dependency filter is found, returns a failed result.
        """
        cache_key = query.prepare_cache_key(self._cache_store)
        if not query.bypass_cache:
            if response := await self._cache_store.get_async(cache_key):
                _LOGGER.debug("Returning posters from cache: key=%s", cache_key.key)
                return GenericResult(
                    succeeded=True,
                    data=response,
                )

        _LOGGER.debug("Cache miss or bypassed. Fetching posters from DB.")

        poster_and_filters = [
            {
                "$or": [
                    {Poster.Fields.EXPIRED_AT: {"$exists": False}},
                    {Poster.Fields.EXPIRED_AT: {"$gt": datetime_now()}},
                ]
            },
        ]
        if query.has_valid_language_id():
            poster_and_filters.append(
                {
                    "$or": [
                        {Poster.Fields.LANGUAGE_IDS: {"$exists": False}},
                        {Poster.Fields.LANGUAGE_IDS: {"$size": 0}},
                        {Poster.Fields.LANGUAGE_IDS: {"$in": [query.language_id]}},
                    ]
                }
            )

        poster_filter: Dict[str, Any] = {
            Poster.Fields.DELETED: False,
            Poster.Fields.IS_ACTIVE: True,
            Poster.Fields.IS_PUBLISHED: True,
            Poster.Fields.IS_PRIVATE: False,
            Poster.Fields.PUBLISHED_AT: {"$exists": True, "$lte": datetime_now()},
            "$and": poster_and_filters,
        }

        poster_projection: Dict[str, Any] = {
            Poster.Fields.ID: 1,
            Poster.Fields.TITLE: 1,
            Poster.Fields.TYPE_ID: 1,
            Poster.Fields.DESCRIPTION: 1,
            Poster.Fields.POSTER_URL: 1,
            Poster.Fields.VIDEO_URL: 1,
            Poster.Fields.VIDEO_DOWNLOAD_URL: 1,
            Poster.Fields.ALLOW_ICONIC_LEADERS: 1,
            Poster.Fields.ICONIC_LEADERS_LIMIT: 1,
            Poster.Fields.ICONIC_LEADERS_IMAGE_TYPE: 1,
            Poster.Fields.TEMPLATE_IDS: 1,
            Poster.Fields.CREATED_AT: 1,
            Poster.Fields.CREATED_BY: 1,
            Poster.Fields.PUBLISHED_AT: 1,
            Poster.Fields.IS_PREMIUM: 1,
            Poster.Fields.EDIT_SEPARATELY: 1,
            Poster.Fields.WIDTH_PX: 1,
            Poster.Fields.HEIGHT_PX: 1,
        }

        poster_attribute_keys = [
            PosterExtendedAttribute.Keys.TEMPLATE_CONFIG,
            PosterExtendedAttribute.Keys.DARSHAN_CONFIG,
            PosterExtendedAttribute.Keys.DATE_TAG_CONFIG,
            PosterExtendedAttribute.Keys.POLITICAL_CONFIG,
        ]

        if query.party_id and query.state_id:
            _LOGGER.debug(
                "Query has party_id=%s and state_id=%s. Fetching party posters.",
                query.party_id,
                query.state_id,
            )
            return await self._get_party_posters(
                cache_key=cache_key,
                query=query,
                poster_filter=poster_filter,
                poster_projection=poster_projection,
                attribute_keys=poster_attribute_keys,
            )
        elif query.category_ids:
            _LOGGER.debug(
                f"Query has category_ids:[{','.join(query.category_ids)}]."
                " Fetching category posters."
            )
            return await self._get_category_posters(
                cache_key=cache_key,
                query=query,
                poster_filter=poster_filter,
                poster_projection=poster_projection,
                attribute_keys=poster_attribute_keys,
            )

        return GenericResult.fail(
            [
                "Missing required filters: provide either party with state or category IDs."
            ]
        )
