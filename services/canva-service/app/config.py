from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    CANVA_CLIENT_ID: str
    CANVA_CLIENT_SECRET: str
    CANVA_REDIRECT_URI: str
    CANVA_API_BASE: str = "https://api.canva.com"
    CANVA_AUTHORIZE_URL: str = "https://www.canva.com/api/oauth/authorize"
    TOKEN_STORE_PATH: str = "/var/lib/canva/tokens.json"
    EXPORT_DIR: str = "/workspace/cards"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
