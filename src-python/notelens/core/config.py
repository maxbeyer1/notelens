"""
Configuration module for the application.
"""
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class DatabaseConfig:
    """Configuration for the database."""
    # Using the standard macOS Application Support directory for ChromaDB
    db_path: Path = Path.home() / "Library" / "Application Support" / \
        "NoteLens" / "chromadb"
    vector_dimension: int = 1536  # OpenAI's default embedding dimension


@dataclass
class EmbeddingConfig:
    """Configuration for remote embeddings."""
    # Remote embeddings settings
    # API key defined in .env file
    client_name: str = "openai"
    model_name: str = "text-embedding-3-small"

    # Testing configuration
    use_fake_embeddings: bool = True  # Toggle for fake embeddings
    fake_embedding_dim: int = 1536     # Match OpenAI's dimension
    fake_embedding_delay: float = 0.01  # Delay in seconds for fake embeddings




@dataclass
class AppleNotesConfig:
    """Configuration for Apple Notes database"""
    # Default Apple Notes database location on macOS
    db_path: Path = Path.home() / "Library" / "Group Containers" / \
        "group.com.apple.notes" / "NoteStore.sqlite"


@dataclass
class WatcherConfig:
    """Configuration for the database watcher."""
    # How long to wait between processing changes (in seconds)
    cooldown_seconds: int = 2
    # Whether to start watching automatically
    auto_start: bool = True


@dataclass
class Config:
    """Global configuration for the application."""
    # Environment mode
    # DEV: Development mode (increase logging, etc.)
    # PROD: Production mode (minimal output, highest efficiency)
    env_mode: str = "DEV"

    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    apple_notes: AppleNotesConfig = field(default_factory=AppleNotesConfig)
    watcher: WatcherConfig = field(default_factory=WatcherConfig)

    def __post_init__(self):
        # Ensure the database directory exists
        self.database.db_path.parent.mkdir(parents=True, exist_ok=True)


# Global config instance
config = Config()
