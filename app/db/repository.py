from bson import ObjectId
from pymongo.cursor import Cursor
from pymongo.collection import Collection
from pymongo import UpdateOne, DeleteOne, ReplaceOne
from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorCursor
from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    List,
    Mapping,
    Optional,
    Type,
    TypeVar,
)

from ..db.session import AppDb
from ..dtos.common import PagedList
from ..models.base import BaseEntity, SoftDeletedEntity


ENTITY = TypeVar("ENTITY", bound=BaseEntity)


class Repository(Generic[ENTITY]):

    def __init__(self, entity_type: Type[ENTITY], db: AppDb):
        self.entity_type = entity_type
        self.db = db

    # region Utilities

    def _add_deleted_filter(self, query: dict, include_deleted: bool) -> dict:
        """Add a filter to exclude deleted entities if applicable."""
        if include_deleted or not issubclass(self.entity_type, SoftDeletedEntity):
            return query
        query[f"{SoftDeletedEntity.Fields.DELETED}"] = False
        return query

    # endregion

    # region Properties

    @property
    def collection_name(self) -> str:
        """Get the collection name from the entity class."""
        if hasattr(self.entity_type, "__collection__"):
            return self.entity_type.__collection__
        raise ValueError("Entity class must define a '__collection__' attribute.")

    # endregion

    # region Methods

    def to_entity(self, doc: Optional[Mapping]) -> Optional[ENTITY]:
        """Convert a MongoDB document to an entity."""
        if doc is None:
            return None

        entity = self.entity_type(**doc)
        return entity

    def to_entities(self, cursor: Cursor) -> List[ENTITY]:
        """Convert MongoDB documents to a list of entities."""
        return [
            entity
            for doc in cursor.to_list()
            if doc and (entity := self.to_entity(doc)) is not None
        ]

    async def to_entities_async(self, cursor: AsyncIOMotorCursor) -> List[ENTITY]:
        """Convert MongoDB documents to a list of entities asynchronously."""
        documents = await cursor.to_list(None)
        return [
            entity
            for doc in documents
            if doc
            if (entity := self.to_entity(doc)) is not None
        ]

    def get_collection(self) -> Collection:
        """
        Returns the synchronous MongoDB collection instance.

        Args:
            sync (bool): Ignored in this method. Always returns a synchronous `Collection`.

        Returns:
            Collection: A PyMongo collection instance for synchronous operations.

        Raises:
            AssertionError: If the resolved collection is not of type `Collection`.
        """
        collection = self.db.get_mongo_collection(sync=True, name=self.collection_name)
        assert isinstance(collection, Collection)
        return collection

    def get_async_collection(self) -> AsyncIOMotorCollection:
        """
        Returns the asynchronous MongoDB collection instance.

        Args:
            sync (bool): Ignored in this method. Always returns an asynchronous `AsyncIOMotorCollection`.

        Returns:
            AsyncIOMotorCollection: A Motor async collection instance for async operations.

        Raises:
            AssertionError: If the resolved collection is not of type `AsyncIOMotorCollection`.
        """
        collection = self.db.get_mongo_collection(sync=False, name=self.collection_name)
        assert isinstance(collection, AsyncIOMotorCollection)
        return collection

    def get_by_id(self, id: str, include_deleted: bool = True) -> Optional[ENTITY]:
        """Synchronously get a document by ID."""
        query = self._add_deleted_filter(
            {f"{BaseEntity.Fields.ID}": id}, include_deleted
        )
        collection = self.get_collection()
        return self.to_entity(collection.find_one(query))

    async def get_by_id_async(
        self, id: str, include_deleted: bool = True
    ) -> Optional[ENTITY]:
        """Asynchronously get a document by ID."""
        query = self._add_deleted_filter(
            {f"{BaseEntity.Fields.ID}": id}, include_deleted
        )
        collection = self.get_async_collection()
        return self.to_entity(await collection.find_one(query))

    def get_all(
        self,
        func: Optional[Callable[[dict], dict]] = None,
        include_deleted: bool = True,
    ) -> List[ENTITY]:
        """
        Retrieve all entities synchronously, with an optional filter modification.
        """
        query = self._add_deleted_filter({}, include_deleted)
        query = func(query) if func else query
        collection = self.get_collection()
        documents = collection.find(query)
        return self.to_entities(documents)

    async def get_all_async(
        self,
        func: Optional[Callable[[dict], dict]] = None,
        include_deleted: bool = True,
    ) -> List[ENTITY]:
        """
        Retrieve all entities asynchronously, with an optional filter modification.
        """
        query = self._add_deleted_filter({}, include_deleted)
        query = func(query) if func else query
        collection = self.get_async_collection()
        cursor = collection.find(query)
        return await self.to_entities_async(cursor)

    def get_all_paged(
        self,
        func: Optional[Callable[[dict], dict]] = None,
        page_index: int = 0,
        page_size: int = int(1e9),  # Large number to simulate `int.MaxValue`
        get_only_total_count: bool = False,
        include_deleted: bool = True,
    ) -> PagedList[ENTITY]:
        """Synchronously get a paginated list of documents."""
        query = self._add_deleted_filter({}, include_deleted)
        query = func(query) if func else query

        collection = self.get_collection()
        total_count = collection.count_documents(query)

        if get_only_total_count:
            return PagedList([], total_count, page_index, page_size)

        cursor = collection.find(query).skip(page_index * page_size).limit(page_size)
        items = self.to_entities(cursor)
        return PagedList(items, total_count, page_index, page_size)

    async def get_all_paged_async(
        self,
        func: Optional[Callable[[dict], dict]] = None,
        page_index: int = 0,
        page_size: int = int(1e9),  # Large number to simulate `int.MaxValue`
        get_only_total_count: bool = False,
        include_deleted: bool = True,
    ) -> PagedList[ENTITY]:
        """Asynchronously get a paginated list of documents."""
        query = self._add_deleted_filter({}, include_deleted)
        query = func(query) if func else query

        collection = self.get_async_collection()
        total_count = await collection.count_documents(query)

        if get_only_total_count:
            return PagedList([], total_count, page_index, page_size)

        cursor = collection.find(query).skip(page_index * page_size).limit(page_size)
        items = await self.to_entities_async(cursor)
        return PagedList(items, total_count, page_index, page_size)

    def get_by_ids(self, ids: List[str], include_deleted: bool = True) -> List[ENTITY]:
        """
        Retrieve all entities by their IDs synchronously, with an optional filter for deleted entities.
        """
        query = self._add_deleted_filter(
            {f"{BaseEntity.Fields.ID}": {"$in": ids}}, include_deleted
        )
        collection = self.get_collection()
        documents = collection.find(query)
        return self.to_entities(documents)

    async def get_by_ids_async(
        self, ids: List[str], include_deleted: bool = True
    ) -> List[ENTITY]:
        """
        Retrieve all entities by their IDs asynchronously, with an optional filter for deleted entities.
        """
        query = self._add_deleted_filter(
            {f"{BaseEntity.Fields.ID}": {"$in": ids}}, include_deleted
        )
        collection = self.get_async_collection()
        cursor = collection.find(query)
        return await self.to_entities_async(cursor)

    def insert(self, entity: ENTITY) -> str:
        """
        Insert a new entity synchronously into the collection and return its ID.
        """
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        entity.id = entity.id or str(ObjectId())
        self.get_collection().insert_one(
            entity.model_dump(by_alias=True, exclude_none=True)
        )
        return entity.id

    async def insert_async(self, entity: ENTITY) -> str:
        """
        Insert a new entity asynchronously into the collection and return its ID.
        """
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        entity.id = entity.id or str(ObjectId())
        await self.get_async_collection().insert_one(
            entity.model_dump(by_alias=True, exclude_none=True)
        )
        return entity.id

    def insert_bulk(self, entities: List[ENTITY]) -> List[str]:
        """
        Insert a list of entities synchronously into the collection and return their IDs.

        Args:
          entities (List[ENTITY]): A list of entities to insert.

        Returns:
          List[ID]: A list of IDs of the inserted entities.
        """
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        model_dumps = []
        entity_ids: List[str] = []

        for entity in entities:
            entity.id = entity.id or str(ObjectId())
            model_dumps.append(entity.model_dump(by_alias=True, exclude_none=True))
            entity_ids.append(entity.id)

        self.get_collection().insert_many(model_dumps)
        return entity_ids

    async def insert_bulk_async(self, entities: List[ENTITY]) -> List[str]:
        """
        Insert a list of entities asynchronously into the collection and return their IDs.

        Args:
          entities (List[ENTITY]): A list of entities to insert.

        Returns:
          List[ID]: A list of IDs of the inserted entities.
        """
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        model_dumps = []
        entity_ids: List[str] = []

        for entity in entities:
            entity.id = entity.id or str(ObjectId())
            model_dumps.append(entity.model_dump(by_alias=True, exclude_none=True))
            entity_ids.append(entity.id)

        await self.get_async_collection().insert_many(model_dumps)
        return entity_ids

    def update(self, entity: ENTITY) -> None:
        """
        Update an existing entity in the collection.
        """
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        result = self.get_collection().replace_one(
            {f"{BaseEntity.Fields.ID}": entity.id},
            entity.model_dump(by_alias=True, exclude_none=True),
        )

        if result.matched_count == 0:
            raise ValueError(f"Entity not found with id: {entity.id}.")

    async def update_async(self, entity: ENTITY) -> None:
        """
        Asynchronously update an existing entity in the collection.
        """
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        result = await self.get_async_collection().replace_one(
            {f"{BaseEntity.Fields.ID}": entity.id},
            entity.model_dump(by_alias=True, exclude_none=True),
        )

        if result.matched_count == 0:
            raise ValueError(f"Entity not found with id: {entity.id}.")

    def update_bulk(self, entities: List[ENTITY]) -> None:
        """Update multiple entities in bulk."""
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        operations = [
            ReplaceOne(
                {f"{BaseEntity.Fields.ID}": entity.id},
                entity.model_dump(by_alias=True, exclude_none=True),
            )
            for entity in entities
        ]
        self.get_collection().bulk_write(operations)

    async def update_bulk_async(self, entities: List[ENTITY]) -> None:
        """Asynchronously update multiple entities in bulk."""
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        operations = [
            ReplaceOne(
                {f"{BaseEntity.Fields.ID}": entity.id},
                entity.model_dump(by_alias=True, exclude_none=True),
            )
            for entity in entities
        ]
        await self.get_async_collection().bulk_write(operations)

    def delete(self, entity: ENTITY) -> None:
        """Delete a single entity synchronously from the collection."""
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        collection = self.get_collection()
        query = {f"{BaseEntity.Fields.ID}": entity.id}

        if issubclass(self.entity_type, SoftDeletedEntity):
            collection.update_one(
                query, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
            )
            return

        collection.delete_one(query)

    async def delete_async(self, entity: ENTITY) -> None:
        """Delete a single entity asynchronously from the collection."""
        if not entity:
            raise ValueError("Entity can't be null or empty.")

        collection = self.get_async_collection()
        assert isinstance(collection, AsyncIOMotorCollection)
        query = {f"{BaseEntity.Fields.ID}": entity.id}

        if issubclass(self.entity_type, SoftDeletedEntity):
            await collection.update_one(
                query, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
            )
            return

        await collection.delete_one(query)

    def delete_bulk(self, entities: List[ENTITY]) -> None:
        """Delete multiple entities synchronously from the collection."""
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        is_soft_delete = issubclass(self.entity_type, SoftDeletedEntity)

        operations = [
            (
                UpdateOne(
                    {f"{BaseEntity.Fields.ID}": entity.id},
                    {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}},
                )
                if is_soft_delete
                else DeleteOne({f"{BaseEntity.Fields.ID}": entity.id})
            )
            for entity in entities
        ]

        if operations:
            self.get_collection().bulk_write(operations)

    async def delete_bulk_async(self, entities: List[ENTITY]) -> None:
        """Delete multiple entities asynchronously from the collection."""
        if entities is None or len(entities) == 0:
            raise ValueError("Entities can't be empty or null")

        is_soft_delete = issubclass(self.entity_type, SoftDeletedEntity)

        operations = [
            (
                UpdateOne(
                    {f"{BaseEntity.Fields.ID}": entity.id},
                    {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}},
                )
                if is_soft_delete
                else DeleteOne({f"{BaseEntity.Fields.ID}": entity.id})
            )
            for entity in entities
        ]

        if operations:
            await self.get_async_collection().bulk_write(operations)

    def delete_all(
        self, criteria: Dict[str, Any], ignore_soft_delete: bool = False
    ) -> int:
        """Delete multiple entities based on criteria, with an option to ignore soft deletes."""
        collection = self.get_collection()
        if not ignore_soft_delete and issubclass(self.entity_type, SoftDeletedEntity):
            # If criteria is empty, directly perform a soft delete on all entities
            if not criteria:
                result = collection.update_many(
                    {}, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
                )
                return result.modified_count

            # Otherwise, get matching entities
            entities = self.get_all(
                func=lambda x: {**x, **criteria}, include_deleted=False
            )
            entity_ids = [entity.id for entity in entities]

            if entity_ids:
                criteria = {f"{BaseEntity.Fields.ID}": {"$in": entity_ids}}
                result = collection.update_many(
                    criteria, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
                )
                return result.modified_count
            else:
                return 0

        # For hard delete
        result = collection.delete_many(criteria)
        return result.deleted_count

    async def delete_all_async(
        self, criteria: Dict[str, Any], ignore_soft_delete: bool = False
    ) -> int:
        """Asynchronously delete multiple entities based on criteria, with an option to ignore soft deletes."""
        collection = self.get_async_collection()
        if not ignore_soft_delete and issubclass(self.entity_type, SoftDeletedEntity):
            # If criteria is empty, directly perform a soft delete on all entities
            if not criteria:
                result = await collection.update_many(
                    {}, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
                )
                return result.modified_count

            # Otherwise, get matching entities
            entities = await self.get_all_async(
                func=lambda x: {**x, **criteria}, include_deleted=False
            )
            entity_ids = [entity.id for entity in entities]

            if entity_ids:
                criteria = {f"{BaseEntity.Fields.ID}": {"$in": entity_ids}}
                result = await collection.update_many(
                    criteria, {"$set": {f"{SoftDeletedEntity.Fields.DELETED}": True}}
                )
                return result.modified_count
            else:
                return 0

        # For hard delete
        result = await collection.delete_many(criteria)
        return result.deleted_count

    def delete_by_id(self, id: str, ignore_soft_delete: bool = False) -> None:
        if not id:
            return
        self.delete_all(
            {f"{BaseEntity.Fields.ID}": id}, ignore_soft_delete=ignore_soft_delete
        )

    async def delete_by_id_async(
        self, id: str, ignore_soft_delete: bool = False
    ) -> None:
        if not id:
            return
        await self.delete_all_async(
            {f"{BaseEntity.Fields.ID}": id}, ignore_soft_delete=ignore_soft_delete
        )

    def delete_by_ids(self, ids: List[str], ignore_soft_delete: bool = False) -> None:
        if not ids:
            return
        self.delete_all(
            {f"{BaseEntity.Fields.ID}": {"$in": ids}},
            ignore_soft_delete=ignore_soft_delete,
        )

    async def delete_by_ids_async(
        self, ids: List[str], ignore_soft_delete: bool = False
    ) -> None:
        if not ids:
            return
        await self.delete_all_async(
            {f"{BaseEntity.Fields.ID}": {"$in": ids}},
            ignore_soft_delete=ignore_soft_delete,
        )

    # endregion
