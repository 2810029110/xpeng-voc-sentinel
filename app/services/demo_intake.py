from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.models.voc import HotboardBatch, Platform, SocialPost


class DemoIntakeService:
    def __init__(self, sample_posts_path: Path) -> None:
        self.sample_posts_path = sample_posts_path

    def load_posts(self) -> list[SocialPost]:
        raw_posts = json.loads(self.sample_posts_path.read_text(encoding="utf-8-sig"))
        return [SocialPost.model_validate(item) for item in raw_posts]

    def high_impact_posts(self, limit: int = 10, platform: Platform | None = None) -> list[SocialPost]:
        source_posts = self.load_posts()
        if platform:
            source_posts = [post for post in source_posts if post.platform is platform]
        posts = [post for post in source_posts if post.likes > 500 or post.comment_count > 100 or post.metrics.hot_score >= 60]
        posts.sort(key=lambda post: post.metrics.hot_score or post.likes + post.comment_count * 3 + post.shares * 2, reverse=True)
        return posts[:limit]

    def hotboard_batch(self, limit: int = 10, platform: Platform | None = None) -> HotboardBatch:
        posts = self.high_impact_posts(limit=limit, platform=platform)
        platforms = sorted({post.platform for post in posts}, key=lambda item: item.value)
        platform_suffix = platform.value if platform else "all"
        return HotboardBatch(
            batch_id=f"demo_hotboard_{platform_suffix}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}",
            keyword="小鹏汽车",
            platforms=platforms or ([platform] if platform else [Platform.demo]),
            source_policy="demo_mock_hotboard_with_comments_by_platform",
            posts=posts,
        )
