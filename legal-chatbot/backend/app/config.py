from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """All settings come from environment variables or from backend/.env."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Gemini, through its OpenAI-compatible address. Without a key the app still runs,
    # but it shows the matching sections without explaining them.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"

    # Leave qdrant_url empty to keep the search index in a local folder.
    qdrant_url: str = ""
    qdrant_api_key: str = ""

    database_url: str = "postgresql://localhost/legal_chatbot"

    top_k: int = 5  # sections given to the model for each question
    # Below this similarity, with no section named, the bot says it doesn't know.
    min_similarity: float = 0.35

    data_dir: Path = BACKEND_DIR / "data"
    resources_dir: Path = BACKEND_DIR / "app" / "resources"
    embedding_model_path: str = ""  # only to load the embedding model from a folder

    @property
    def sections_path(self) -> Path:
        return self.data_dir / "sections.jsonl"


settings = Settings()
