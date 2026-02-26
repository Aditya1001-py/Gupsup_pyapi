from typing import (
    Any,
    Dict,
    Generic,
    List,
    Mapping,
    Optional,
    Tuple,
    Type,
    TypeVar,
)
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorCursor
from pymongo import UpdateOne, DeleteOne, ReplaceOne
from pymongo.collection import Collection
from pymongo.cursor import Cursor
from .models.base import BaseEntity, SoftDeletedEntity
from .session import MongoDb
from ..core.base import UniqueId


ENTITY = TypeVar("ENTITY", bound=BaseEntity)


class Repository(Generic[ENTITY]):

    def __init__(self, entity_type: Type[ENTITY], db: MongoDb):
        self.entity_type = entity_type
        self.db = db
        self._collection: Optional[Collection] = None
        self._async_collection: Optional[AsyncIOMotorCollection] = None
        self._collection_name: Optional[str] = None
        self._is_soft_delete: Optional[bool] = None

    # region Utilities

    def _add_deleted_filter(
        self, filters: Dict[str, Any], include_deleted: bool
    ) -> Dict[str, Any]:
        """Add a filter to exclude deleted entities if applicable."""
        if include_deleted or not issubclass(self.entity_type, SoftDeletedEntity):
            return filters.copy()

        # Create a new dict to avoid mutating input
        result = filters.copy()
        result[SoftDeletedEntity.F.DELETED] = False
        return result

    def _validate_id(self, entity_id: UniqueId) -> ObjectId:
        """Validate and convert to MongoDB ObjectId."""
        if not entity_id:
            raise ValueError("Invalid entity ID: ID cannot be null or empty")

        if isinstance(entity_id, ObjectId):
            return entity_id

        if isinstance(entity_id, str):
            entity_id = entity_id.strip()
            if ObjectId.is_valid(entity_id):
                return ObjectId(entity_id)

        raise ValueError("Invalid entity ID: Must be string or ObjectId")

    def _validate_entity(self, entity: ENTITY) -> None:
        """Lightweight entity validation."""
        if not entity:
            raise ValueError("Entity cannot be null or empty")

    def _validate_entities(self, entities: List[ENTITY]) -> None:
        """Lightweight entities validation."""
        if not entities:
            raise ValueError("Entities list cannot be empty")

    # endregion

    # region Properties

    @property
    def collection_name(self) -> str:
        """Get the collection name from the entity class."""
        if self._collection_name is not None:
            return self._collection_name

        if not hasattr(self.entity_type, "__collection__"):
            raise ValueError("Entity class must define a '__collection__' attribute.")

        self._collection_name = self.entity_type.__collection__
        return self._collection_name

    @property
    def is_soft_delete(self) -> bool:
        """Check if entity supports soft delete."""
        if self._is_soft_delete is None:
            self._is_soft_delete = issubclass(self.entity_type, SoftDeletedEntity)
        return self._is_soft_delete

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
        """Returns the cached synchronous MongoDB collection instance."""
        if self._collection is None:
            collection = self.db.get_mongo_collection(
                sync=True, name=self.collection_name
            )
            if not isinstance(collection, Collection):
                raise TypeError(
                    f"Expected Collection but got {type(collection).__name__} "
                    f"for collection '{self.collection_name}'"
                )
            self._collection = collection
        return self._collection

    def get_async_collection(self) -> AsyncIOMotorCollection:
        """Returns the cached asynchronous MongoDB collection instance."""
        if self._async_collection is None:
            collection = self.db.get_mongo_collection(
                sync=False, name=self.collection_name
            )
            if not isinstance(collection, AsyncIOMotorCollection):
                raise TypeError(
                    f"Expected AsyncIOMotorCollection but got {type(collection).__name__} "
                    f"for collection '{self.collection_name}'"
                )
            self._async_collection = collection
        return self._async_collection

    def get_by_id(self, id: UniqueId, include_deleted: bool = True) -> Optional[ENTITY]:
        """Get a document by ID synchronously."""
        validated_id = self._validate_id(id)
        query = self._add_deleted_filter(
            {BaseEntity.F.ID: validated_id}, include_deleted
        )
        return self.to_entity(self.get_collection().find_one(query))

    async def get_by_id_async(
        self, id: UniqueId, include_deleted: bool = True
    ) -> Optional[ENTITY]:
        """Get a document by ID asynchronously."""
        validated_id = self._validate_id(id)
        query = self._add_deleted_filter(
            {BaseEntity.F.ID: validated_id}, include_deleted
        )
        return self.to_entity(await self.get_async_collection().find_one(query))

    def get_all(
        self,
        filters: Optional[Dict[str, Any]] = None,
        include_deleted: bool = True,
        limit: Optional[int] = None,
        skip: int = 0,
        sort: Optional[List[Tuple[str, int]]] = None,
    ) -> List[ENTITY]:
        """
        Retrieve entities synchronously with optional filters, pagination, and sorting.

        Args:
            filters: Query filters to apply
            include_deleted: Whether to include soft-deleted entities
            limit: Maximum number of documents to return
            skip: Number of documents to skip (for pagination)
            sort: List of (field, direction) tuples for sorting (1=asc, -1=desc)
        """
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters or {})

        cursor = self.get_collection().find(query)

        if sort:
            cursor.sort(sort)
        if skip > 0:
            cursor.skip(skip)
        if limit:
            cursor.limit(limit)

        return self.to_entities(cursor)

    async def get_all_async(
        self,
        filters: Optional[Dict[str, Any]] = None,
        include_deleted: bool = True,
        limit: Optional[int] = None,
        skip: int = 0,
        sort: Optional[List[Tuple[str, int]]] = None,
    ) -> List[ENTITY]:
        """
        Retrieve entities asynchronously with optional filters, pagination, and sorting.

        Args:
            filters: Query filters to apply
            include_deleted: Whether to include soft-deleted entities
            limit: Maximum number of documents to return
            skip: Number of documents to skip (for pagination)
            sort: List of (field, direction) tuples for sorting (1=asc, -1=desc)
        """
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters or {})

        cursor = self.get_async_collection().find(query)

        if sort:
            cursor.sort(sort)
        if skip > 0:
            cursor.skip(skip)
        if limit:
            cursor.limit(limit)

        return await self.to_entities_async(cursor)

    def get_by_ids(
        self, ids: List[UniqueId], include_deleted: bool = True
    ) -> List[ENTITY]:
        """Retrieve entities by their IDs with an optional filter for deleted entities."""
        if not ids:
            return []

        valid_ids = [self._validate_id(id_) for id_ in ids if id_]
        query = self._add_deleted_filter(
            {BaseEntity.F.ID: {"$in": valid_ids}}, include_deleted
        )
        return self.to_entities(self.get_collection().find(query))

    async def get_by_ids_async(
        self, ids: List[UniqueId], include_deleted: bool = True
    ) -> List[ENTITY]:
        """Retrieve entities by their IDs asynchronously with an optional filter for deleted entities."""
        if not ids:
            return []

        valid_ids = [self._validate_id(id_) for id_ in ids if id_]
        query = self._add_deleted_filter(
            {BaseEntity.F.ID: {"$in": valid_ids}}, include_deleted
        )
        return await self.to_entities_async(self.get_async_collection().find(query))

    def find_one(
        self, filters: Dict[str, Any], include_deleted: bool = True
    ) -> Optional[ENTITY]:
        """Synchronously find a document by query."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters)
        return self.to_entity(self.get_collection().find_one(query))

    async def find_one_async(
        self, filters: Dict[str, Any], include_deleted: bool = True
    ) -> Optional[ENTITY]:
        """Asynchronously find a document by query."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters)
        return self.to_entity(await self.get_async_collection().find_one(query))

    def find(
        self, filters: Dict[str, Any], include_deleted: bool = True
    ) -> List[ENTITY]:
        """Synchronously find multiple documents by query."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters)
        return self.to_entities(self.get_collection().find(query))

    async def find_async(
        self, filters: Dict[str, Any], include_deleted: bool = True
    ) -> List[ENTITY]:
        """Asynchronously find multiple documents by query."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters)
        return await self.to_entities_async(self.get_async_collection().find(query))

    def insert(self, entity: ENTITY) -> UniqueId:
        """Insert a new entity synchronously and return its ID."""
        self._validate_entity(entity)
        entity.id = entity.id or ObjectId()

        self.get_collection().insert_one(
            entity.model_dump(by_alias=True, exclude_none=True)
        )
        return entity.id

    async def insert_async(self, entity: ENTITY) -> UniqueId:
        """Insert a new entity asynchronously and return its ID."""
        self._validate_entity(entity)
        entity.id = entity.id or ObjectId()

        await self.get_async_collection().insert_one(
            entity.model_dump(by_alias=True, exclude_none=True)
        )
        return entity.id

    def insert_bulk(
        self, entities: List[ENTITY], batch_size: int = 1000
    ) -> List[UniqueId]:
        """Insert entities in batches synchronously with optimized performance."""
        self._validate_entities(entities)

        collection = self.get_collection()
        entity_ids = []

        # Process in batches with optimized memory usage
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            model_dumps = []
            batch_ids = []

            for entity in batch:
                if not entity.id:
                    entity.id = ObjectId()
                batch_ids.append(entity.id)
                model_dumps.append(entity.model_dump(by_alias=True, exclude_none=True))

            collection.insert_many(model_dumps, ordered=False)
            entity_ids.extend(batch_ids)

        return entity_ids

    async def insert_bulk_async(
        self, entities: List[ENTITY], batch_size: int = 1000
    ) -> List[UniqueId]:
        """Insert entities in batches asynchronously with optimized performance."""
        self._validate_entities(entities)

        collection = self.get_async_collection()
        entity_ids = []

        # Process in batches with optimized memory usage
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            model_dumps = []
            batch_ids = []

            for entity in batch:
                if not entity.id:
                    entity.id = ObjectId()
                batch_ids.append(entity.id)
                model_dumps.append(entity.model_dump(by_alias=True, exclude_none=True))

            await collection.insert_many(model_dumps, ordered=False)
            entity_ids.extend(batch_ids)

        return entity_ids

    def update(self, entity: ENTITY) -> None:
        """Update an existing entity in the collection."""
        self._validate_entity(entity)

        result = self.get_collection().replace_one(
            {BaseEntity.F.ID: entity.id},
            entity.model_dump(by_alias=True, exclude_none=True),
        )

        if result.matched_count == 0:
            raise ValueError(f"Entity not found with id: {entity.id}")

    async def update_async(self, entity: ENTITY) -> None:
        """Asynchronously update an existing entity in the collection."""
        self._validate_entity(entity)

        result = await self.get_async_collection().replace_one(
            {BaseEntity.F.ID: entity.id},
            entity.model_dump(by_alias=True, exclude_none=True),
        )

        if result.matched_count == 0:
            raise ValueError(f"Entity not found with id: {entity.id}")

    def update_bulk(self, entities: List[ENTITY], batch_size: int = 1000) -> None:
        """Update multiple entities in batches for better performance."""
        self._validate_entities(entities)

        collection = self.get_collection()

        # Process in batches
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            operations = [
                ReplaceOne(
                    {BaseEntity.F.ID: entity.id},
                    entity.model_dump(by_alias=True, exclude_none=True),
                )
                for entity in batch
            ]
            collection.bulk_write(operations, ordered=False)

    async def update_bulk_async(
        self, entities: List[ENTITY], batch_size: int = 1000
    ) -> None:
        """Asynchronously update multiple entities in batches for better performance."""
        self._validate_entities(entities)

        collection = self.get_async_collection()

        # Process in batches
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            operations = [
                ReplaceOne(
                    {BaseEntity.F.ID: entity.id},
                    entity.model_dump(by_alias=True, exclude_none=True),
                )
                for entity in batch
            ]
            await collection.bulk_write(operations, ordered=False)

    def delete(self, entity: ENTITY) -> None:
        """Delete a single entity synchronously from the collection."""
        self._validate_entity(entity)

        query = {BaseEntity.F.ID: entity.id}

        if self.is_soft_delete:
            self.get_collection().update_one(
                query, {"$set": {SoftDeletedEntity.F.DELETED: True}}
            )
            return

        self.get_collection().delete_one(query)

    async def delete_async(self, entity: ENTITY) -> None:
        """Delete a single entity asynchronously from the collection."""
        self._validate_entity(entity)

        query = {BaseEntity.F.ID: entity.id}

        if self.is_soft_delete:
            await self.get_async_collection().update_one(
                query, {"$set": {SoftDeletedEntity.F.DELETED: True}}
            )
            return

        await self.get_async_collection().delete_one(query)

    def delete_bulk(self, entities: List[ENTITY], batch_size: int = 1000) -> None:
        """Delete multiple entities in batches for better performance."""
        self._validate_entities(entities)

        collection = self.get_collection()

        # Process in batches
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            operations = [
                (
                    UpdateOne(
                        {BaseEntity.F.ID: entity.id},
                        {"$set": {SoftDeletedEntity.F.DELETED: True}},
                    )
                    if self.is_soft_delete
                    else DeleteOne({BaseEntity.F.ID: entity.id})
                )
                for entity in batch
            ]
            collection.bulk_write(operations, ordered=False)

    async def delete_bulk_async(
        self, entities: List[ENTITY], batch_size: int = 1000
    ) -> None:
        """Delete multiple entities asynchronously in batches for better performance."""
        self._validate_entities(entities)

        collection = self.get_async_collection()

        # Process in batches
        for i in range(0, len(entities), batch_size):
            batch = entities[i : i + batch_size]
            operations = [
                (
                    UpdateOne(
                        {BaseEntity.F.ID: entity.id},
                        {"$set": {SoftDeletedEntity.F.DELETED: True}},
                    )
                    if self.is_soft_delete
                    else DeleteOne({BaseEntity.F.ID: entity.id})
                )
                for entity in batch
            ]
            await collection.bulk_write(operations, ordered=False)

    def delete_all(
        self, criteria: Dict[str, Any], ignore_soft_delete: bool = False
    ) -> int:
        """Delete multiple entities based on criteria, with an option to ignore soft deletes."""
        collection = self.get_collection()

        # For hard delete or non-soft-delete entities
        if ignore_soft_delete or not self.is_soft_delete:
            result = collection.delete_many(criteria)
            return result.deleted_count

        # Handle soft delete - if criteria is empty, soft delete all entities
        if not criteria:
            result = collection.update_many(
                {}, {"$set": {SoftDeletedEntity.F.DELETED: True}}
            )
            return result.modified_count

        # Get matching entities for soft delete
        entities = self.get_all(filters=criteria, include_deleted=False)
        entity_ids = [entity.id for entity in entities]

        if not entity_ids:
            return 0

        criteria = {BaseEntity.F.ID: {"$in": entity_ids}}
        result = collection.update_many(
            criteria, {"$set": {SoftDeletedEntity.F.DELETED: True}}
        )
        return result.modified_count

    async def delete_all_async(
        self, criteria: Dict[str, Any], ignore_soft_delete: bool = False
    ) -> int:
        """Asynchronously delete multiple entities based on criteria, with an option to ignore soft deletes."""
        collection = self.get_async_collection()

        # For hard delete or non-soft-delete entities
        if ignore_soft_delete or not self.is_soft_delete:
            result = await collection.delete_many(criteria)
            return result.deleted_count

        # Handle soft delete - if criteria is empty, soft delete all entities
        if not criteria:
            result = await collection.update_many(
                {}, {"$set": {SoftDeletedEntity.F.DELETED: True}}
            )
            return result.modified_count

        # Get matching entities for soft delete
        entities = await self.get_all_async(filters=criteria, include_deleted=False)
        entity_ids = [entity.id for entity in entities]

        if not entity_ids:
            return 0

        criteria = {BaseEntity.F.ID: {"$in": entity_ids}}
        result = await collection.update_many(
            criteria, {"$set": {SoftDeletedEntity.F.DELETED: True}}
        )
        return result.modified_count

    def delete_by_id(self, id: UniqueId, ignore_soft_delete: bool = False) -> None:
        if not id:
            return

        validated_id = self._validate_id(id)
        self.delete_all(
            {BaseEntity.F.ID: validated_id}, ignore_soft_delete=ignore_soft_delete
        )

    async def delete_by_id_async(
        self, id: UniqueId, ignore_soft_delete: bool = False
    ) -> None:
        if not id:
            return

        validated_id = self._validate_id(id)
        await self.delete_all_async(
            {BaseEntity.F.ID: validated_id}, ignore_soft_delete=ignore_soft_delete
        )

    def delete_by_ids(
        self, ids: List[UniqueId], ignore_soft_delete: bool = False
    ) -> None:
        if not ids:
            return

        validated_ids = [self._validate_id(id_) for id_ in ids if id_]
        self.delete_all(
            {BaseEntity.F.ID: {"$in": validated_ids}},
            ignore_soft_delete=ignore_soft_delete,
        )

    async def delete_by_ids_async(
        self, ids: List[UniqueId], ignore_soft_delete: bool = False
    ) -> None:
        if not ids:
            return

        validated_ids = [self._validate_id(id_) for id_ in ids if id_]
        await self.delete_all_async(
            {BaseEntity.F.ID: {"$in": validated_ids}},
            ignore_soft_delete=ignore_soft_delete,
        )

    def count(
        self, filters: Optional[Dict[str, Any]] = None, include_deleted: bool = True
    ) -> int:
        """Count entities matching the given filters."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters or {})
        return self.get_collection().count_documents(query)

    async def count_async(
        self, filters: Optional[Dict[str, Any]] = None, include_deleted: bool = True
    ) -> int:
        """Count entities matching the given filters asynchronously."""
        query = self._add_deleted_filter({}, include_deleted)
        query.update(filters or {})
        return await self.get_async_collection().count_documents(query)

    # endregion
