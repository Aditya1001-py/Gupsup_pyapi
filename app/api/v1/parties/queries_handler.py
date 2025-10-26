from typing import Dict
from pprint import pformat
from ....db.repository import Repository
from ....dtos.common import GenericResult, Result
from ....core.cache import ICacheStore
from ....core.utils import json_to_type
from ....core.base import BaseQueryHandler
from ....core.logging import get_logger
from ....models.countrystate import CountryStateParty, CountryState
from ....models.politicalparty import (
    PoliticalParty,
    PoliticalPartyLeader,
    PoliticalPartyTemplate,
    PoliticalPartyTemplateColorsJsonModel,
)
from ....models.poster import PosterTemplate, PosterTemplateColors
from ....services.parties import IPartyService
from .queries import GetByIdQuery
from .responses import (
    ByIdResponse,
    ByIdLeaderItem,
    ByIdTemplateItem,
    LeaderImage,
    TemplateColors,
)

_LOGGER = get_logger(__name__)

class GetByIdQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        party_service: IPartyService,
        party_repo: Repository[PoliticalParty],
        party_leader_repo: Repository[PoliticalPartyLeader],
        state_party_repo: Repository[CountryStateParty],
    ) -> None:
        self._cache_store = cache_store
        self._party_service = party_service
        self._party_repo = party_repo
        self._party_leader_repo = party_leader_repo
        self._state_party_repo = state_party_repo

    async def _validate_party_state(self, party_id: str, state_id: str) -> Result:
        _LOGGER.debug("Validating relationship party=%s state=%s", party_id, state_id)
        
        try:

            pipeline = [
                {
                    "$match": {
                        CountryStateParty.Fields.IS_ACTIVE: True,
                        CountryStateParty.Fields.STATE_ID: state_id,
                        CountryStateParty.Fields.PARTY_ID: party_id,
                    }
                },
                {
                    "$lookup": {
                        "from": CountryState.__collection__,
                        "let": {"stateId": f"${CountryStateParty.Fields.STATE_ID}"},
                        "pipeline": [
                            {
                                "$match": {
                                    CountryState.Fields.DELETED: False,
                                    CountryState.Fields.IS_ACTIVE: True,
                                    "$expr": {
                                        "$eq": [
                                            f"${CountryState.Fields.ID}",
                                            "$$stateId",
                                        ]
                                    },
                                }
                            },
                            {"$project": {CountryState.Fields.ID: 1}},
                        ],
                        "as": "states",
                    }
                },
                {"$unwind": {"path": "$states", "preserveNullAndEmptyArrays": False}},
                {"$project": {CountryStateParty.Fields.STATE_ID: 1}},
            ]
            _LOGGER.debug("Running aggregation pipeline: %s", pformat(pipeline))
            cursor = self._state_party_repo.get_async_collection().aggregate(pipeline)
            if not await cursor.to_list(None):
                _LOGGER.debug("No party-state relation found")
                return Result.fail(["No relationship found."])

            _LOGGER.debug("Party-state relation confirmed")
            return Result(succeeded=True)
        except Exception as e:
            _LOGGER.exception("Error while validating party-state relation")
            return Result.fail(
                ["Failed to validate party state. Please try again.", str(e)]
            )

    async def handle(self, query: GetByIdQuery) -> GenericResult[ByIdResponse]:
        _LOGGER.debug("Handling GetByIdQuery:%s", pformat(query))
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    result = await self._validate_party_state(query.id, query.state_id)
                    if not result.succeeded:
                        return GenericResult.fail(messages=result.messages)

                    result = await self._party_service.get_leaders(
                        party_id=query.id,
                        state_id=query.state_id,
                        bypass_cache=query.bypass_cache,
                    )
                    if not result.succeeded or result.data is None:
                        return GenericResult.fail(messages=result.messages)

                    response.leaders = [
                        ByIdLeaderItem(
                            id=x.id,
                            name=x.name,
                            is_private=x.is_private,
                            images=[
                                LeaderImage(type_id=tid, image_url=url)
                                for tid, url in x.images
                            ],
                        )
                        for x in result.data
                    ]
                    return GenericResult(succeeded=True, data=response)

            result = await self._validate_party_state(query.id, query.state_id)
            if not result.succeeded:
                return GenericResult.fail(messages=result.messages)

            pipeline = [
                {
                    "$match": {
                        PoliticalParty.Fields.ID: query.id,
                        PoliticalParty.Fields.IS_ACTIVE: True,
                        PoliticalParty.Fields.DELETED: False,
                    }
                },
                {
                    "$lookup": {
                        "from": PoliticalPartyTemplate.__collection__,
                        "let": {"partyId": f"${PoliticalParty.Fields.ID}"},
                        "pipeline": [
                            {
                                "$match": {
                                    PoliticalPartyTemplate.Fields.DELETED: False,
                                    PoliticalPartyTemplate.Fields.IS_ACTIVE: True,
                                    "$expr": {
                                        "$eq": [
                                            f"${PoliticalPartyTemplate.Fields.PARTY_ID}",
                                            "$$partyId",
                                        ]
                                    },
                                }
                            },
                            {
                                "$lookup": {
                                    "from": PosterTemplate.__collection__,
                                    "let": {
                                        "templateId": f"${PoliticalPartyTemplate.Fields.TEMPLATE_ID}"
                                    },
                                    "pipeline": [
                                        {
                                            "$match": {
                                                PosterTemplate.Fields.DELETED: False,
                                                PosterTemplate.Fields.IS_ACTIVE: True,
                                                "$expr": {
                                                    "$eq": [
                                                        f"${PosterTemplate.Fields.ID}",
                                                        "$$templateId",
                                                    ]
                                                },
                                            }
                                        },
                                        {
                                            "$project": {
                                                PosterTemplate.Fields.ID: 1,
                                                PosterTemplate.Fields.TEMPLATE_COLORS: 1,
                                            }
                                        },
                                    ],
                                    "as": "templateData",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$templateData",
                                    "preserveNullAndEmptyArrays": False,
                                }
                            },
                            {
                                "$project": {
                                    PoliticalPartyTemplate.Fields.TEMPLATE_ID: 1,
                                    PoliticalPartyTemplate.Fields.TEMPLATE_COLORS: 1,
                                    PoliticalPartyTemplate.Fields.SORTING_ORDER: 1,
                                    "parentTemplateColors": f"$templateData.{PosterTemplate.Fields.TEMPLATE_COLORS}",
                                }
                            },
                        ],
                        "as": "templates",
                    }
                },
                {
                    "$project": {
                        PoliticalParty.Fields.ID: 1,
                        PoliticalParty.Fields.NAME: 1,
                        PoliticalParty.Fields.SHORT_NAME: 1,
                        PoliticalParty.Fields.LOGO_URL: 1,
                        PoliticalParty.Fields.DESCRIPTION: 1,
                        "templates": 1,
                    }
                },
            ]

            _LOGGER.debug("Running aggregation pipeline: %s", pformat(pipeline))
            
            cursor = self._party_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list(None)), None)
            if not entity:
                _LOGGER.debug("No party data found.")
                return GenericResult.fail(
                    [f"No party found with the provided ID [{query.id}]."]
                )

            response = ByIdResponse(
                id=query.id,
                name=entity.get(PoliticalParty.Fields.NAME),
                short_name=entity.get(PoliticalParty.Fields.SHORT_NAME),
                logo_url=entity.get(PoliticalParty.Fields.LOGO_URL),
            )

            template_sets: Dict[str, ByIdTemplateItem] = {}
            for x in entity.get("templates", []):
                model = ByIdTemplateItem(
                    id=x.get(PoliticalPartyTemplate.Fields.TEMPLATE_ID),
                    order=x.get(PoliticalPartyTemplate.Fields.SORTING_ORDER, 0),
                )
                color_json = x.get(PoliticalPartyTemplate.Fields.TEMPLATE_COLORS)
                if color_json:
                    color_model = json_to_type(
                        PoliticalPartyTemplateColorsJsonModel, color_json
                    )
                    model.colors = TemplateColors(
                        name=color_model.name,
                        contacts=color_model.contacts,
                        designation=color_model.designation,
                        social_links=color_model.social_links,
                        backgrounds=color_model.backgrounds,
                        others=color_model.others,
                    )
                else:
                    parent_colors = x.get("parentTemplateColors", {})
                    model.colors = TemplateColors(
                        name=parent_colors.get(
                            PosterTemplateColors.Fields.NAME, "#000000"
                        ),
                        contacts=parent_colors.get(
                            PosterTemplateColors.Fields.CONTACTS, "#000000"
                        ),
                        designation=parent_colors.get(
                            PosterTemplateColors.Fields.DESIGNATION, "#000000"
                        ),
                        social_links=parent_colors.get(
                            PosterTemplateColors.Fields.SOCIAL_LINKS, "#000000"
                        ),
                        backgrounds=parent_colors.get(
                            PosterTemplateColors.Fields.BACKGROUNDS, []
                        ),
                        others=parent_colors.get(PosterTemplateColors.Fields.OTHERS),
                    )
                template_sets[model.id] = model

            response.templates = list(template_sets.values())
            response.templates.sort(
                key=lambda x: x.order if x.order != 0 else float("inf")
            )

            await self._cache_store.set_async(cache_key, response)
            result = await self._party_service.get_leaders(
                party_id=query.id,
                state_id=query.state_id,
                bypass_cache=query.bypass_cache,
            )
            if not result.succeeded or result.data is None:
                return GenericResult.fail(messages=result.messages)

            response.leaders = [
                ByIdLeaderItem(
                    id=x.id,
                    is_private=x.is_private,
                    images=[
                        LeaderImage(type_id=tid, image_url=url) for tid, url in x.images
                    ],
                )
                for x in result.data
            ]
            return GenericResult(succeeded=True, data=response)

        except Exception as e:
            return GenericResult.fail(
                ["Failed to get party data. Please try again later.", str(e)]
            )
