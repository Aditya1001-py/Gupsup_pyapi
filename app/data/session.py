from typing import Optional, Union
from bson import CodecOptions
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection

from motor.motor_asyncio import (
    AsyncIOMotorClient,
    AsyncIOMotorDatabase,
    AsyncIOMotorCollection,
)

from ..core.config import DatabaseConfig


class MongoDb:
    """Handles the MongoDB client for both sync and async operations."""

    def __init__(self, settings: DatabaseConfig) -> None:
        """Initialize the MongoDB clients for synchronous and asynchronous operations."""
        self.settings = settings
        self._mongo_clients = {}
        self._mongo_clients[MongoClient.__name__] = MongoClient(
            str(settings.mongo.url), tz_aware=True
        )
        self._mongo_clients[AsyncIOMotorClient.__name__] = AsyncIOMotorClient(
            str(settings.mongo.url), tz_aware=True
        )
        self._codec_options = CodecOptions(tz_aware=True)

    def get_mongo_client(
        self, sync: bool = False
    ) -> Union[AsyncIOMotorClient, MongoClient]:
        """
        Get the MongoDB client (sync or async).

        Args:
          sync (bool): Whether to return a synchronous or asynchronous client.

        Returns:
          Union[AsyncIOMotorClient, MongoClient]: A MongoDB client instance.
        """

        key = MongoClient.__name__ if sync else AsyncIOMotorClient.__name__
        if key not in self._mongo_clients:
            raise ValueError(
                f"MongoDB client for {'sync' if sync else 'async'} not initialized."
            )
        return self._mongo_clients[key]

    def get_mongo_db(
        self, sync: bool = False, name: Optional[str] = None
    ) -> Union[AsyncIOMotorDatabase, Database]:
        """
        Get a MongoDB database connection.

        Args:
          sync (bool): Whether to return a synchronous or asynchronous database connection.
          name (Optional[str]): The name of the database (defaults to config).

        Returns:
          Union[AsyncIOMotorDatabase, Database]: A MongoDB database connection.
        """

        name = name or self.settings.mongo.db
        client = self.get_mongo_client(sync=sync)
        return client.get_database(name)

    def get_mongo_collection(
        self, name: str, sync: bool = False, db_name: Optional[str] = None
    ) -> Union[AsyncIOMotorCollection, Collection]:
        """
        Get a MongoDB collection.

        Args:
          name (str): The name of the collection.
          sync (bool): Whether to use a synchronous or asynchronous collection.
          db_name (Optional[str]): The name of the database (defaults to config).

        Returns:
          Union[AsyncIOMotorCollection, Collection]: A MongoDB collection.
        """
        db = self.get_mongo_db(sync=sync, name=db_name)
        return db.get_collection(name=name, codec_options=self._codec_options)

    def is_mongo_transaction_supported(self) -> bool:
        """Check if MongoDB supports transactions by verifying if it's part of a replica set."""
        if not hasattr(self, "mongo_transaction_supported"):
            try:
                client = self.get_mongo_client()
                assert isinstance(client, MongoClient)
                server_info = client.server_info()
                self.mongo_transaction_supported = "repl" in server_info.get(
                    "process", ""
                ) and "set" in server_info.get("repl", {})
            except Exception:
                self.mongo_transaction_supported = False

        return self.mongo_transaction_supported

    async def is_mongo_transaction_supported_async(self) -> bool:
        """Check if MongoDB supports transactions by verifying if it's part of a replica set."""
        if not hasattr(self, "mongo_transaction_supported"):
            try:
                client = self.get_mongo_client()
                assert isinstance(client, AsyncIOMotorClient)
                server_info = await client.server_info()
                self.mongo_transaction_supported = "repl" in server_info.get(
                    "process", ""
                ) and "set" in server_info.get("repl", {})
            except Exception:
                self.mongo_transaction_supported = False

        return self.mongo_transaction_supported
