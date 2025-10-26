from typing import List, Optional
from ....db.repository import Repository
from ....models.politicalparty import PoliticalParty
from ....models.countrystate import CountryState, CountryDistrict, CountryStateParty
from ....core.cache import ICacheStore
from ....dtos.common import GenericResult
from ....core.base import BaseQueryHandler
from .queries import StatesQuery, StateDistrictsQuery, StatePartiesQuery
from .responses import (
    StateListItem,
    StateListResponse,
    StateDistrictListItem,
    StatePartyListItem,
)


def _merge_party_name(name: str, short_name: Optional[str]) -> str:
    if not short_name or not short_name.strip():
        return name
    return f"{short_name} - {name}"


class StatesQueryHandler(BaseQueryHandler):
    def __init__(
        self, cache_store: ICacheStore, state_repo: Repository[CountryState]
    ) -> None:
        self._cache_store = cache_store
        self._state_repo = state_repo

    async def handle(self, query: StatesQuery) -> GenericResult[StateListResponse]:
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=response)

            cursor = self._state_repo.get_async_collection().find(
                {
                    CountryState.Fields.DELETED: False,
                    CountryState.Fields.IS_ACTIVE: True,
                },
                {
                    CountryState.Fields.ID: 1,
                    CountryState.Fields.NAME: 1,
                    CountryState.Fields.IS_MAIN: 1,
                    CountryState.Fields.SORTING_ORDER: 1,
                },
            )
            entities = await cursor.to_list(None)
            # Separate main and other states based on the `is_main` field
            main_states = [
                StateListItem(
                    id=entity.get(CountryState.Fields.ID),
                    name=entity.get(CountryState.Fields.NAME),
                    order=entity.get(CountryState.Fields.SORTING_ORDER),
                )
                for entity in entities
                if entity.get(CountryState.Fields.IS_MAIN)
            ]
            main_states.sort(key=lambda x: x.order if x.order != 0 else float("inf"))

            other_states = [
                StateListItem(
                    id=entity.get(CountryState.Fields.ID),
                    name=entity.get(CountryState.Fields.NAME),
                    order=entity.get(CountryState.Fields.SORTING_ORDER),
                )
                for entity in entities
                if not entity.get(CountryState.Fields.IS_MAIN)
            ]
            other_states.sort(key=lambda x: x.order if x.order != 0 else float("inf"))
            other_states.extend(main_states)
            response = StateListResponse(main=main_states, other=other_states)
            await self._cache_store.set_async(cache_key, response)

            return GenericResult(succeeded=True, data=response)

        except Exception as e:
            return GenericResult(
                succeeded=False, messages=[f"Failed to get states: {str(e)}"]
            )


class StateDistrictsQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        district_repo: Repository[CountryDistrict],
    ) -> None:
        self._cache_store = cache_store
        self._district_repo = district_repo

    async def handle(
        self, query: StateDistrictsQuery
    ) -> GenericResult[List[StateDistrictListItem]]:
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if districts := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=districts)

            cursor = self._district_repo.get_async_collection().find(
                {
                    CountryDistrict.Fields.STATE_ID: query.id,
                    CountryDistrict.Fields.DELETED: False,
                    CountryDistrict.Fields.IS_ACTIVE: True,
                },
                {
                    CountryDistrict.Fields.ID: 1,
                    CountryDistrict.Fields.NAME: 1,
                    CountryDistrict.Fields.SORTING_ORDER: 1,
                },
            )
            entities = await cursor.to_list(None)

            districts = [
                StateDistrictListItem(
                    id=entity.get(CountryDistrict.Fields.ID),
                    name=entity.get(CountryDistrict.Fields.NAME),
                    order=entity.get(CountryDistrict.Fields.SORTING_ORDER),
                )
                for entity in entities
            ]

            # Sorting by `sorting_order`, treating 0 as the largest value (last item)
            districts.sort(key=lambda x: x.order if x.order != 0 else float("inf"))
            await self._cache_store.set_async(cache_key, districts)

            return GenericResult(succeeded=True, data=districts)

        except Exception as e:
            return GenericResult(
                succeeded=False, messages=[f"Failed to get state districts: {str(e)}"]
            )


class StatePartiesQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        state_party_repo: Repository[CountryStateParty],
        party_repo: Repository[PoliticalParty],
    ) -> None:
        self._cache_store = cache_store
        self._state_party_repo = state_party_repo
        self._party_repo = party_repo

    async def handle(
        self, query: StatePartiesQuery
    ) -> GenericResult[List[StatePartyListItem]]:
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if parties := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=parties)

            pipeline = [
                {
                    "$match": {
                        CountryStateParty.Fields.IS_ACTIVE: True,
                        CountryStateParty.Fields.STATE_ID: query.id,
                    }
                },
                {
                    "$lookup": {
                        "from": self._party_repo.collection_name,
                        "let": {"partyId": f"${CountryStateParty.Fields.PARTY_ID}"},
                        "pipeline": [
                            {
                                "$match": {
                                    PoliticalParty.Fields.IS_ACTIVE: True,
                                    PoliticalParty.Fields.DELETED: False,
                                    "$expr": {
                                        "$eq": [
                                            f"${PoliticalParty.Fields.ID}",
                                            "$$partyId",
                                        ]
                                    },
                                }
                            }
                        ],
                        "as": "party",
                    }
                },
                {"$unwind": {"path": "$party", "preserveNullAndEmptyArrays": False}},
                {
                    "$project": {
                        CountryStateParty.Fields.ID: 0,
                        "PartyId": f"${CountryStateParty.Fields.PARTY_ID}",
                        "SortingOrder": f"${CountryStateParty.Fields.SORTING_ORDER}",
                        "PartyName": f"$party.{PoliticalParty.Fields.NAME}",
                        "PartyShortName": f"$party.{PoliticalParty.Fields.SHORT_NAME}",
                        "PartyLogoUrl": f"$party.{PoliticalParty.Fields.LOGO_URL}",
                    }
                },
            ]
            cursor = self._state_party_repo.get_async_collection().aggregate(
                pipeline=pipeline
            )
            entities = await cursor.to_list(None)

            parties = [
                StatePartyListItem(
                    id=record.get("PartyId"),
                    name=_merge_party_name(
                        record.get("PartyName"), record.get("PartyShortName")
                    ),
                    logo_url=record.get("PartyLogoUrl"),
                    order=record.get("SortingOrder", 0),  # Default to 0 if missing
                )
                for record in entities
            ]
            parties.sort(key=lambda x: x.order if x.order != 0 else float("inf"))
            await self._cache_store.set_async(cache_key, parties)

            return GenericResult(succeeded=True, data=parties)

        except Exception as e:
            return GenericResult(
                succeeded=False, messages=[f"Failed to get state parties: {str(e)}"]
            )
