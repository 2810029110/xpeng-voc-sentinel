from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "XPENG VOC Intelligent Sentinel"
    environment: str = "demo"

    feishu_app_id: str | None = None
    feishu_app_secret: str | None = None
    feishu_base_app_token: str | None = None
    feishu_base_table_id: str | None = None
    feishu_mock_mode: bool = True

    mock_feishu_store: Path = Field(default=Path("data/mock_feishu/records.jsonl"))
    knowledge_base_path: Path = Field(default=Path("data/knowledge_base"))
    sample_posts_path: Path = Field(default=Path("data/samples/social_posts.json"))
    mediacrawler_data_path: Path = Field(default=Path("MediaCrawler/data"))

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
