"""
Database manager for the ChromaDB database.
"""
import time
from pathlib import Path
from typing import List, Optional
import hashlib
import logging
import numpy as np
import chromadb
from chromadb import PersistentClient, Collection
from chromadb.config import Settings

from .config import config

logger = logging.getLogger(__name__)

# Constants
NOTES_COLLECTION_NAME = "notes"


class FakeEmbeddingGenerator:
    """Generates deterministic fake embeddings for testing."""

    @staticmethod
    def generate_fake_embedding(text: str, dimension: int = 1536, delay: int = 0) -> List[float]:
        """
        Generate a deterministic fake embedding from text.

        Args:
            text: Input text to generate embedding for
            dimension: Desired embedding dimension
            delay: Delay in seconds before returning the embedding (for simulating processing time)

        Returns:
            List of floats representing the fake embedding
        """
        # Use text hash as random seed for reproducibility
        text_hash = hashlib.md5(text.encode()).hexdigest()
        seed = int(text_hash[:8], 16)
        np.random.seed(seed)

        # Generate normalized random vector
        vector = np.random.normal(size=dimension)
        normalized = vector / np.linalg.norm(vector)

        # Simulate delay
        if delay > 0:
            time.sleep(delay)

        return normalized.tolist()


class DatabaseManager:
    """Manager class for the ChromaDB database.

    Initializes the ChromaDB client and provides methods for interacting with the database.
    Sets up collections and ensures the database is properly configured.

    Attributes:
        db_path: Path to the ChromaDB persistent storage.
        _client: Optional ChromaDB client instance.
        _collection: Optional ChromaDB collection for notes.
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        """Initialize the database manager.

        Args:
            db_path: Optional path to the database directory. If None, uses the default from config.
        """
        self.db_path = db_path or config.database.db_path
        self._client: Optional[PersistentClient] = None
        self._collection: Optional[Collection] = None

    def _init_database(self) -> None:
        """Initialize the database collections."""
        # Create or get the notes collection
        self._collection = self._client.get_or_create_collection(
            name=NOTES_COLLECTION_NAME,
            # Use cosine similarity for embeddings
            metadata={"hnsw:space": "cosine"}
        )

    def _ensure_client(self) -> PersistentClient:
        """Ensure we have a working ChromaDB client."""
        if self._client is None:
            # Ensure the database directory exists
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

            # Create ChromaDB client with persistent storage
            self._client = chromadb.PersistentClient(
                path=str(self.db_path),
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )

        return self._client

    def setup(self) -> None:
        """Initial database setup."""
        try:
            client = self._ensure_client()

            # Test the setup with heartbeat
            heartbeat = client.heartbeat()
            logger.info(
                "ChromaDB setup successful. Heartbeat: %s nanoseconds", heartbeat)

            # Initialize the database collections
            self._init_database()

            # Test with fake embedding if using fake embeddings
            if config.embedding.use_fake_embeddings:
                test_embedding = FakeEmbeddingGenerator.generate_fake_embedding(
                    "This is a test sentence",
                    config.database.vector_dimension
                )
                logger.info("Fake embedding generation test successful - generated embedding of length %d",
                            len(test_embedding))

            logger.info("ChromaDB database initialization completed")

        except Exception as e:
            logger.error("Failed to setup ChromaDB database: %s", e)
            raise

    def get_connection(self) -> PersistentClient:
        """Get the ChromaDB client (for compatibility with existing interface)."""
        return self._ensure_client()

    def get_collection(self) -> Collection:
        """Get the notes collection."""
        if self._collection is None:
            client = self._ensure_client()
            self._collection = client.get_or_create_collection(
                name=NOTES_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"}
            )
        return self._collection

    def close(self) -> None:
        """Close the database connection."""
        if self._client:
            # ChromaDB doesn't require explicit closing, but we can reset our references
            self._client = None
            self._collection = None

    def test_vector_search(self) -> bool:
        """Test vector search functionality."""
        try:
            collection = self.get_collection()

            # Test data - create some fake embeddings
            test_items = [
                ("test_doc_1", [
                 0.1] * config.database.vector_dimension, {"test": "item1"}),
                ("test_doc_2", [
                 0.2] * config.database.vector_dimension, {"test": "item2"}),
                ("test_doc_3", [
                 0.3] * config.database.vector_dimension, {"test": "item3"}),
            ]

            # Insert test data
            ids = [item[0] for item in test_items]
            embeddings = [item[1] for item in test_items]
            metadatas = [item[2] for item in test_items]
            documents = [
                f"Test document {i+1}" for i in range(len(test_items))]

            collection.add(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=documents
            )

            # Test query - should find test_doc_2 as closest to [0.2, 0.2, ...]
            query_vector = [0.2] * config.database.vector_dimension
            results = collection.query(
                query_embeddings=[query_vector],
                n_results=1
            )

            # Clean up test data
            collection.delete(ids=ids)

            # Check if we got results
            return len(results['ids'][0]) > 0

        except Exception as e:
            logger.error("Vector search test failed: %s", e)
            return False
