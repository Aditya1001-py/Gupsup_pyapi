from abc import ABC, abstractmethod
from typing import List, Optional
from .schemas.parties import PartyLeaderItem
from ..db.repository import Repository
from ..models.iconicleader import IconicLeaderImage, IconicLeader, IconicLeaderImageType
from ..models.politicalparty import PoliticalPartyLeader
from ..core.cache import CacheKey, ICacheStore
from ..core.utils import parse_bool, parse_enum
from ..dtos.contexts import UserContext
from ..dtos.common import GenericResult


class IPartyService(ABC):
    """
    Interface for retrieving party-related information such as leaders.
    """

    @abstractmethod
    async def get_leaders(
        self, party_id: str, state_id: Optional[str], bypass_cache: bool = False
    ) -> GenericResult[List[PartyLeaderItem]]:
        """
        Fetch the list of party leaders for a given party and optional state.

        Args:
          party_id (str): Unique ID of the political party.
          state_id (Optional[str]): Optional ID of the state to filter leaders.
          bypass_cache (bool): Whether to bypass cache and fetch fresh data.

        Returns:
          GenericResult containing a list of PartyLeaderItem.
        """
        raise NotImplementedError()


class PartyService(IPartyService):
    def __init__(
        self,
        user_ctx: UserContext,
        cache_store: ICacheStore,
        party_leader_repo: Repository[PoliticalPartyLeader],
    ) -> None:
        self._cache_store = cache_store
        self._party_leader_repo = party_leader_repo
        self._user_ctx = user_ctx

    async def get_leaders(
        self, party_id: str, state_id: Optional[str], bypass_cache: bool = False
    ) -> GenericResult[List[PartyLeaderItem]]:
        try:

            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{IconicLeader.__name__}:list:{{0}}",
                    prefixes=[f"{IconicLeader.__name__}:list:{{0}}"],
                ),
                list(filter(None, [party_id, state_id, self._user_ctx.id])),
            )

            if not bypass_cache:
                if _leaders := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=_leaders)

            pipeline = [
                {
                    "$match": {
                        "$and": [
                            xx
                            for xx in (
                                {
                                    "$or": [
                                        x
                                        for x in (
                                            {
                                                PoliticalPartyLeader.Fields.IS_PUBLIC: True
                                            },
                                            (
                                                {
                                                    PoliticalPartyLeader.Fields.CREATED_BY: self._user_ctx.id
                                                }
                                                if self._user_ctx.is_authenticated
                                                else None
                                            ),
                                        )
                                        if x is not None
                                    ]
                                },
                                (
                                    {
                                        "$or": [
                                            {
                                                PoliticalPartyLeader.Fields.STATE_IDS: {
                                                    "$exists": False
                                                }
                                            },
                                            {
                                                PoliticalPartyLeader.Fields.STATE_IDS: {
                                                    "$size": 0
                                                }
                                            },
                                            {
                                                PoliticalPartyLeader.Fields.STATE_IDS: {
                                                    "$in": [state_id]
                                                }
                                            },
                                        ]
                                    }
                                    if state_id
                                    else None
                                ),
                            )
                            if xx is not None
                        ],
                        PoliticalPartyLeader.Fields.PARTY_ID: party_id,
                        PoliticalPartyLeader.Fields.IS_ACTIVE: True,
                        PoliticalPartyLeader.Fields.DELETED: False,
                    }
                },
                {
                    "$lookup": {
                        "from": IconicLeader.__collection__,
                        "let": {
                            "leaderId": f"${PoliticalPartyLeader.Fields.LEADER_ID}",
                            "isPublic": f"${PoliticalPartyLeader.Fields.IS_PUBLIC}",
                        },
                        "pipeline": [
                            {
                                "$match": {
                                    IconicLeader.Fields.DELETED: False,
                                    IconicLeader.Fields.IS_ACTIVE: True,
                                    "$expr": {
                                        "$and": [
                                            {
                                                "$eq": [
                                                    f"${IconicLeader.Fields.ID}",
                                                    "$$leaderId",
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    f"${IconicLeader.Fields.IS_PUBLIC}",
                                                    "$$isPublic",
                                                ]
                                            },
                                        ]
                                    },
                                }
                            },
                            {
                                "$project": {
                                    IconicLeader.Fields.ID: 1,
                                    IconicLeader.Fields.NAME: 1,
                                    IconicLeader.Fields.IMAGES: 1,
                                    IconicLeader.Fields.IS_PUBLIC: 1,
                                }
                            },
                        ],
                        "as": "leaders",
                    }
                },
                {"$unwind": {"path": "$leaders", "preserveNullAndEmptyArrays": False}},
                {
                    "$project": {
                        "id": f"${PoliticalPartyLeader.Fields.LEADER_ID}",
                        "name": f"$leaders.{IconicLeader.Fields.NAME}",
                        "images": f"$leaders.{IconicLeader.Fields.IMAGES}",
                        "isPublic": f"${PoliticalPartyLeader.Fields.IS_PUBLIC}",
                        "order": f"${PoliticalPartyLeader.Fields.SORTING_ORDER}",
                    }
                },
                {
                    "$group": {
                        "_id": "$id",
                        "name": {"$first": "$name"},
                        "images": {"$first": "$images"},
                        "order": {"$first": "$order"},
                        "isPublic": {"$first": "$isPublic"},
                    }
                },
            ]

            cursor = self._party_leader_repo.get_async_collection().aggregate(pipeline)
            entities = await cursor.to_list(None)

            leaders: List[PartyLeaderItem] = []
            for ent in entities:
                model = PartyLeaderItem(
                    id=ent.get("_id"),
                    name=ent.get("name"),
                    is_private=not parse_bool(ent.get("isPublic")),
                )

                model.images = [
                    (img_type, img_url)
                    for x in ent.get("images", [])
                    if isinstance(x, dict)
                    and (img_url := x.get(IconicLeaderImage.Fields.IMAGE_URL))
                    and (
                        img_type := parse_enum(
                            IconicLeaderImageType,
                            x.get(
                                IconicLeaderImage.Fields.TYPE_ID,
                                IconicLeaderImageType.RECTANGLE,
                            ),
                        )
                    )
                ]

                model.order = ent.get("order")
                leaders.append(model)

            leaders.sort(key=lambda x: x.order if x.order != 0 else float("inf"))
            await self._cache_store.set_async(cache_key, leaders)
            return GenericResult(succeeded=True, data=leaders)

        except Exception as e:
            return GenericResult.fail(
                ["Faield to get iconic leaders please try again later.", str(e)]
            )
