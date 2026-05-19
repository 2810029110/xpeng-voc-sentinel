from fastapi.testclient import TestClient

from app.core.dependencies import get_crawler_refresh_service
from app.main import app
from app.services.crawler_refresh import CrawlerRefreshService, RefreshJob
from app.services.mediacrawler_importer import MediaCrawlerImporter


class StubRefreshService:
    def __init__(self) -> None:
        self.job = RefreshJob(status="completed", progress=100, message="stub completed")

    async def start_refresh(self):
        self.job.status = "running"
        self.job.progress = 3
        return self.job

    async def ensure_data(self):
        return self.job

    def status(self):
        return self.job


def test_mediacrawler_refresh_routes_are_available():
    app.dependency_overrides[get_crawler_refresh_service] = StubRefreshService
    client = TestClient(app)
    try:
        ensure_response = client.post("/mediacrawler/ensure-data")
        refresh_response = client.post("/mediacrawler/refresh")
        status_response = client.get("/mediacrawler/refresh/status")
    finally:
        app.dependency_overrides.clear()

    assert ensure_response.status_code == 200
    assert ensure_response.json()["progress"] == 100
    assert refresh_response.status_code == 200
    assert refresh_response.json()["status"] == "running"
    assert status_response.status_code == 200


def test_crawler_refresh_replaces_current_jsonl_after_staging(tmp_path):
    media_path = tmp_path / "MediaCrawler"
    current_jsonl_dir = media_path / "data" / "douyin" / "jsonl"
    current_jsonl_dir.mkdir(parents=True)
    source_file = current_jsonl_dir / "search_contents_2026-05-19.jsonl"
    source_file.write_text('{"aweme_id":"old"}\n', encoding="utf-8")
    staging_jsonl_dir = media_path / "data" / "_staging" / "job" / "douyin" / "jsonl"
    staging_jsonl_dir.mkdir(parents=True)
    staged_file = staging_jsonl_dir / "search_contents_2026-05-19.jsonl"
    staged_file.write_text('{"aweme_id":"new"}\n', encoding="utf-8")

    service = CrawlerRefreshService(media_path, MediaCrawlerImporter(media_path / "data"))
    service._replace_current_jsonl(media_path / "data" / "_staging" / "job")

    assert source_file.read_text(encoding="utf-8") == '{"aweme_id":"new"}\n'
    archived_files = list((media_path / "data" / "_archive").glob("*/douyin/jsonl/search_contents_2026-05-19.jsonl"))
    assert archived_files
    assert archived_files[0].read_text(encoding="utf-8") == '{"aweme_id":"old"}\n'
