from __future__ import annotations

import asyncio
import shutil
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from app.models.voc import Platform
from app.services.mediacrawler_importer import MediaCrawlerImporter


RefreshStatus = Literal["idle", "running", "completed", "failed"]


@dataclass
class RefreshJob:
    job_id: str = ""
    status: RefreshStatus = "idle"
    progress: int = 0
    message: str = "等待刷新"
    current_platform: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    logs: list[str] = field(default_factory=list)


class CrawlerRefreshService:
    PLATFORM_COMMANDS: dict[Platform, str] = {
        Platform.bilibili: "bili",
        Platform.douyin: "dy",
        Platform.weibo: "wb",
        Platform.xiaohongshu: "xhs",
    }

    def __init__(self, media_crawler_path: Path, importer: MediaCrawlerImporter) -> None:
        self.media_crawler_path = media_crawler_path
        self.importer = importer
        self.job = RefreshJob()
        self._lock = asyncio.Lock()
        self._task: asyncio.Task | None = None
        self._staging_data_path: Path | None = None

    def has_data(self) -> bool:
        return bool(self.importer.hotboard_batch(limit=1).posts)

    async def ensure_data(self) -> RefreshJob:
        if self.has_data():
            return self.status()
        return await self.start_refresh()

    async def start_refresh(self, platforms: list[Platform] | None = None) -> RefreshJob:
        async with self._lock:
            if self._task and not self._task.done():
                return self.status()
            target_platforms = platforms or [Platform.douyin, Platform.bilibili, Platform.weibo, Platform.xiaohongshu]
            self._staging_data_path = self._new_staging_path()
            self.job = RefreshJob(
                job_id=uuid.uuid4().hex,
                status="running",
                progress=1,
                message="正在准备新数据采集，旧报告保持可见",
                started_at=datetime.now(UTC),
            )
            self._task = asyncio.create_task(self._run_refresh(target_platforms, self._staging_data_path))
            return self.status()

    def status(self) -> RefreshJob:
        return RefreshJob(
            job_id=self.job.job_id,
            status=self.job.status,
            progress=self.job.progress,
            message=self.job.message,
            current_platform=self.job.current_platform,
            started_at=self.job.started_at,
            completed_at=self.job.completed_at,
            logs=self.job.logs[-20:],
        )

    async def _run_refresh(self, platforms: list[Platform], staging_data_path: Path) -> None:
        try:
            total = len(platforms)
            for index, platform in enumerate(platforms, start=1):
                self.job.current_platform = platform.value
                self.job.progress = int(((index - 1) / total) * 88) + 5
                self.job.message = f"正在采集 {platform.value} 最新舆论，旧报告保持可见"
                await asyncio.to_thread(self._run_platform, platform, staging_data_path)
                self.job.progress = int((index / total) * 88) + 5
                self.job.message = f"{platform.value} 采集完成，继续采集下一平台"
            self.job.message = "新数据采集完成，正在替换并整理报告"
            self.job.progress = 97
            self._replace_current_jsonl(staging_data_path)
            self.job.status = "completed"
            self.job.progress = 100
            self.job.current_platform = None
            self.job.message = "新数据已生效，正在刷新舆情报告"
            self.job.completed_at = datetime.now(UTC)
            self._cleanup_staging(staging_data_path)
            self._staging_data_path = None
        except Exception as exc:
            self.job.status = "failed"
            self.job.progress = max(self.job.progress, 1)
            self.job.message = f"新数据采集失败，继续保留上一份报告：{exc}"
            self.job.completed_at = datetime.now(UTC)
            self.job.logs.append(str(exc))
            self._cleanup_staging(staging_data_path)
            self._staging_data_path = None

    def _run_platform(self, platform: Platform, staging_data_path: Path) -> None:
        command_platform = self.PLATFORM_COMMANDS[platform]
        command = [
            "uv",
            "run",
            "main.py",
            "--platform",
            command_platform,
            "--lt",
            "qrcode",
            "--type",
            "search",
            "--keywords",
            "小鹏汽车",
            "--get_comment",
            "true",
            "--get_sub_comment",
            "false",
            "--save_data_option",
            "jsonl",
            "--save_data_path",
            str(staging_data_path),
        ]
        result = subprocess.run(
            command,
            cwd=self.media_crawler_path,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=420,
        )
        self.job.logs.extend((result.stdout + "\n" + result.stderr).splitlines()[-40:])
        if result.returncode != 0:
            raise RuntimeError(f"{platform.value} 采集命令失败，退出码 {result.returncode}")

    def _new_staging_path(self) -> Path:
        path = self.media_crawler_path / "data" / "_staging" / datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _replace_current_jsonl(self, staging_data_path: Path) -> None:
        for platform_dir in ["xhs", "bili", "douyin", "weibo"]:
            staged_jsonl_dir = staging_data_path / platform_dir / "jsonl"
            if not staged_jsonl_dir.exists() or not any(staged_jsonl_dir.glob("search_*.jsonl")):
                continue
            current_jsonl_dir = self.media_crawler_path / "data" / platform_dir / "jsonl"
            archive_jsonl_dir = (
                self.media_crawler_path
                / "data"
                / "_archive"
                / datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
                / platform_dir
                / "jsonl"
            )
            current_jsonl_dir.mkdir(parents=True, exist_ok=True)
            archive_jsonl_dir.mkdir(parents=True, exist_ok=True)
            for old_file in current_jsonl_dir.glob("search_*.jsonl"):
                shutil.move(str(old_file), str(archive_jsonl_dir / old_file.name))
            for new_file in staged_jsonl_dir.glob("search_*.jsonl"):
                shutil.move(str(new_file), str(current_jsonl_dir / new_file.name))

    def _cleanup_staging(self, staging_data_path: Path) -> None:
        if staging_data_path.exists():
            shutil.rmtree(staging_data_path, ignore_errors=True)
