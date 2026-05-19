from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.models.voc import EngagementMetrics, HotboardBatch, Platform, SocialComment, SocialPost, SourceType


class MediaCrawlerImporter:
    PLATFORM_DIRS: dict[str, Platform] = {
        "xhs": Platform.xiaohongshu,
        "bili": Platform.bilibili,
        "douyin": Platform.douyin,
        "weibo": Platform.weibo,
    }

    POST_ID_FIELDS: dict[str, str] = {
        "xhs": "note_id",
        "bili": "video_id",
        "douyin": "aweme_id",
        "weibo": "note_id",
    }

    URL_FIELDS: dict[str, str] = {
        "xhs": "note_url",
        "bili": "video_url",
        "douyin": "aweme_url",
        "weibo": "note_url",
    }

    COMMENT_LIKE_FIELDS: dict[str, str] = {
        "xhs": "like_count",
        "bili": "like_count",
        "douyin": "like_count",
        "weibo": "comment_like_count",
    }

    COMMENT_COUNT_FIELDS: dict[str, str] = {
        "xhs": "comment_count",
        "bili": "video_comment",
        "douyin": "comment_count",
        "weibo": "comments_count",
    }

    SHARE_FIELDS: dict[str, str] = {
        "xhs": "share_count",
        "bili": "video_share_count",
        "douyin": "share_count",
        "weibo": "shared_count",
    }

    VIEW_FIELDS: dict[str, str] = {
        "bili": "video_play_count",
    }

    XPENG_TERMS = [
        "小鹏",
        "xpeng",
        "g6",
        "g9",
        "p7",
        "p7i",
        "x9",
        "m03",
        "mona",
        "鹏厂",
        "鹏友",
    ]

    AUTO_TERMS = [
        "车",
        "汽车",
        "电车",
        "新能源",
        "智驾",
        "辅助驾驶",
        "自动驾驶",
        "续航",
        "电耗",
        "充电",
        "超充",
        "刹车",
        "制动",
        "事故",
        "安全",
        "车机",
        "ota",
        "交付",
        "提车",
        "售后",
        "座椅",
        "空间",
        "内饰",
        "外观",
        "价格",
        "权益",
    ]

    COMPETITOR_TERMS = [
        "特斯拉",
        "tesla",
        "比亚迪",
        "byd",
        "理想",
        "蔚来",
        "问界",
        "华为",
        "极氪",
        "小米",
        "su7",
        "奥特能",
    ]

    def __init__(self, data_path: Path) -> None:
        self.data_path = data_path

    def hotboard_batch(self, limit: int = 10, platform: Platform | None = None) -> HotboardBatch:
        posts = self.load_posts(platform=platform)
        posts.sort(key=lambda post: (post.metrics.hot_score, post.likes, post.comment_count), reverse=True)
        ranked_posts = posts[:limit]
        for index, post in enumerate(ranked_posts, start=1):
            post.rank = index
            post.comments.sort(key=lambda comment: comment.likes, reverse=True)
        platforms = sorted({post.platform for post in ranked_posts}, key=lambda item: item.value)
        platform_suffix = platform.value if platform else "all"
        return HotboardBatch(
            batch_id=f"mediacrawler_hotboard_{platform_suffix}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}",
            keyword="小鹏汽车",
            platforms=platforms or ([platform] if platform else []),
            source_policy="mediacrawler_keyword_hotboard_with_linked_comments",
            posts=ranked_posts,
        )

    def load_posts(self, platform: Platform | None = None) -> list[SocialPost]:
        requested_dirs = [
            platform_dir
            for platform_dir, normalized_platform in self.PLATFORM_DIRS.items()
            if platform is None or normalized_platform == platform
        ]
        posts: list[SocialPost] = []
        for platform_dir in requested_dirs:
            posts.extend(self._load_platform_posts(platform_dir))
        return posts

    def _load_platform_posts(self, platform_dir: str) -> list[SocialPost]:
        contents_path = self._latest_file(platform_dir, "search_contents_*.jsonl")
        comments_path = self._latest_file(platform_dir, "search_comments_*.jsonl")
        if contents_path is None:
            return []

        raw_comments = self._read_jsonl(comments_path) if comments_path else []
        comments_by_post_id = self._group_comments(platform_dir, raw_comments)

        posts = []
        for raw_post in self._read_jsonl(contents_path):
            post_id = self._text(raw_post.get(self.POST_ID_FIELDS[platform_dir]))
            if not post_id:
                continue
            if not self._is_relevant_post(raw_post):
                continue
            comments = self._filter_relevant_comments(raw_post, comments_by_post_id.get(post_id, []))
            posts.append(self._normalize_post(platform_dir, raw_post, comments))
        return posts

    def _group_comments(self, platform_dir: str, raw_comments: list[dict[str, Any]]) -> dict[str, list[SocialComment]]:
        post_id_field = self.POST_ID_FIELDS[platform_dir]
        grouped: dict[str, list[SocialComment]] = defaultdict(list)
        for raw_comment in raw_comments:
            post_id = self._text(raw_comment.get(post_id_field))
            if not post_id:
                continue
            grouped[post_id].append(self._normalize_comment(platform_dir, raw_comment))
        for comments in grouped.values():
            comments.sort(key=lambda comment: comment.likes, reverse=True)
        return grouped

    def _normalize_post(self, platform_dir: str, raw_post: dict[str, Any], comments: list[SocialComment]) -> SocialPost:
        post_id = self._text(raw_post.get(self.POST_ID_FIELDS[platform_dir]))
        title = self._extract_title(platform_dir, raw_post)
        text = self._extract_body(platform_dir, raw_post)
        likes = self._parse_count(raw_post.get("liked_count"))
        comment_count = max(self._parse_count(raw_post.get(self.COMMENT_COUNT_FIELDS[platform_dir])), len(comments))
        shares = self._parse_count(raw_post.get(self.SHARE_FIELDS[platform_dir]))
        views = self._parse_count(raw_post.get(self.VIEW_FIELDS[platform_dir])) if platform_dir in self.VIEW_FIELDS else None
        hot_score = self._hot_score(likes=likes, comments=comment_count, shares=shares, views=views)
        return SocialPost(
            post_id=post_id,
            platform=self.PLATFORM_DIRS[platform_dir],
            source_type=SourceType.keyword_search,
            author=self._text(raw_post.get("nickname")) or "anonymous",
            title=title,
            text=text or title or "无正文",
            url=self._valid_url(raw_post.get(self.URL_FIELDS[platform_dir])),
            keyword="小鹏汽车",
            metrics=EngagementMetrics(likes=likes, comments=comment_count, shares=shares, views=views, hot_score=hot_score),
            comments=comments,
            published_at=self._parse_time(raw_post.get("create_time") or raw_post.get("time")),
            raw=raw_post,
        )

    def _normalize_comment(self, platform_dir: str, raw_comment: dict[str, Any]) -> SocialComment:
        return SocialComment(
            comment_id=self._text(raw_comment.get("comment_id")) or f"comment_{len(json.dumps(raw_comment, ensure_ascii=False))}",
            author=self._text(raw_comment.get("nickname")) or "anonymous",
            text=self._text(raw_comment.get("content")) or "无评论内容",
            likes=self._parse_count(raw_comment.get(self.COMMENT_LIKE_FIELDS[platform_dir])),
            published_at=self._parse_time(raw_comment.get("create_time")),
        )

    def _filter_relevant_comments(self, raw_post: dict[str, Any], comments: list[SocialComment]) -> list[SocialComment]:
        if not comments:
            return []
        post_text = self._normalize_for_match(
            " ".join(
                self._text(raw_post.get(field))
                for field in ["title", "desc", "content", "tag_list"]
            )
        )
        post_is_explicit_xpeng = self._contains_any(post_text, self.XPENG_TERMS)
        relevant_comments = [
            comment
            for comment in comments
            if self._is_relevant_comment(comment.text, post_is_explicit_xpeng=post_is_explicit_xpeng)
        ]
        return relevant_comments[:20]

    def _is_relevant_comment(self, text: str, post_is_explicit_xpeng: bool) -> bool:
        normalized = self._normalize_for_match(text)
        if self._contains_any(normalized, self.XPENG_TERMS):
            return True
        if self._contains_any(normalized, self.COMPETITOR_TERMS):
            return False
        if post_is_explicit_xpeng and self._contains_any(normalized, self.AUTO_TERMS) and self._is_specific_vehicle_experience(normalized):
            return True
        return False

    def _is_specific_vehicle_experience(self, text: str) -> bool:
        specific_terms = [
            "雨天",
            "轮胎",
            "打滑",
            "刹车",
            "制动",
            "续航",
            "电耗",
            "电池",
            "充电",
            "车机",
            "智驾",
            "辅助驾驶",
            "座椅",
            "空间",
            "内饰",
            "外观",
            "价格",
            "交付",
            "售后",
            "试驾",
            "买",
            "车主",
        ]
        return self._contains_any(text, specific_terms)

    def _is_relevant_post(self, raw_post: dict[str, Any]) -> bool:
        post_text = self._normalize_for_match(
            " ".join(self._text(raw_post.get(field)) for field in ["title", "desc", "content", "tag_list"])
        )
        if self._contains_any(post_text, self.XPENG_TERMS):
            return True
        has_model_signal = self._contains_any(post_text, ["g6", "g9", "p7", "p7i", "x9", "m03", "mona"])
        has_auto_signal = self._contains_any(post_text, self.AUTO_TERMS)
        return has_model_signal and has_auto_signal

    def _contains_any(self, text: str, terms: list[str]) -> bool:
        return any(term in text for term in terms)

    def _normalize_for_match(self, text: str) -> str:
        return text.lower().replace(" ", "")

    def _latest_file(self, platform_dir: str, pattern: str) -> Path | None:
        jsonl_dir = self.data_path / platform_dir / "jsonl"
        if not jsonl_dir.exists():
            return None
        files = sorted(jsonl_dir.glob(pattern), key=lambda path: path.stat().st_mtime, reverse=True)
        return files[0] if files else None

    def _read_jsonl(self, path: Path | None) -> list[dict[str, Any]]:
        if path is None or not path.exists():
            return []
        rows: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def _extract_title(self, platform_dir: str, raw_post: dict[str, Any]) -> str | None:
        if platform_dir == "weibo":
            return self._truncate(self._text(raw_post.get("content")), 48)
        return self._text(raw_post.get("title")) or self._truncate(self._text(raw_post.get("desc")), 48)

    def _extract_body(self, platform_dir: str, raw_post: dict[str, Any]) -> str:
        if platform_dir == "weibo":
            return self._text(raw_post.get("content"))
        return self._text(raw_post.get("desc")) or self._text(raw_post.get("title"))

    def _parse_count(self, value: Any) -> int:
        if value is None or value == "":
            return 0
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int | float):
            return int(value)
        text = str(value).strip().replace(",", "")
        match = re.match(r"^(\d+(?:\.\d+)?)(万|w|W)?$", text)
        if not match:
            digits = re.sub(r"\D", "", text)
            return int(digits) if digits else 0
        number = float(match.group(1))
        multiplier = 10000 if match.group(2) else 1
        return int(number * multiplier)

    def _hot_score(self, likes: int, comments: int, shares: int, views: int | None) -> float:
        view_score = (views or 0) * 0.01
        return round(likes * 1.0 + comments * 3.0 + shares * 2.0 + view_score, 2)

    def _parse_time(self, value: Any) -> datetime:
        if value is None or value == "":
            return datetime.now(UTC)
        try:
            timestamp = float(value)
        except (TypeError, ValueError):
            return datetime.now(UTC)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000
        return datetime.fromtimestamp(timestamp, tz=UTC)

    def _valid_url(self, value: Any) -> str | None:
        text = self._text(value)
        return text if text.startswith(("http://", "https://")) else None

    def _text(self, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def _truncate(self, text: str, max_length: int) -> str | None:
        if not text:
            return None
        return text if len(text) <= max_length else f"{text[:max_length]}…"
