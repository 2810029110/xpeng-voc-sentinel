from datetime import UTC, datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl


class Platform(str, Enum):
    weibo = "weibo"
    xiaohongshu = "xiaohongshu"
    douyin = "douyin"
    baidu_hot = "baidu_hot"
    bilibili = "bilibili"
    demo = "demo"


class SourceType(str, Enum):
    hotboard = "hotboard"
    keyword_search = "keyword_search"
    post_comments = "post_comments"
    manual_seed = "manual_seed"


class CommentSentiment(str, Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"
    unknown = "unknown"


class OpinionCategory(str, Enum):
    malicious_rumor = "A. Malicious Rumor / 事实违背"
    misunderstanding = "B. User Misunderstanding / 客观误解"
    product_bug = "C. Genuine Product Bug / 真实Bug"
    positive_neutral = "D. Positive or Neutral / 正面中性"


class EngagementMetrics(BaseModel):
    likes: int = 0
    comments: int = 0
    shares: int = 0
    views: int | None = None
    hot_score: float = 0.0


class SocialComment(BaseModel):
    comment_id: str
    author: str = "anonymous"
    text: str
    likes: int = 0
    sentiment_hint: CommentSentiment = CommentSentiment.unknown
    published_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SocialPost(BaseModel):
    post_id: str
    platform: Platform
    source_type: SourceType = SourceType.keyword_search
    rank: int | None = None
    author: str = "anonymous"
    title: str | None = None
    text: str
    url: HttpUrl | None = None
    keyword: str = "小鹏汽车"
    metrics: EngagementMetrics = Field(default_factory=EngagementMetrics)
    comments: list[SocialComment] = Field(default_factory=list)
    published_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    crawled_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    raw: dict[str, Any] = Field(default_factory=dict)

    @property
    def likes(self) -> int:
        return self.metrics.likes

    @property
    def comment_count(self) -> int:
        return self.metrics.comments or len(self.comments)

    @property
    def shares(self) -> int:
        return self.metrics.shares


class HotboardBatch(BaseModel):
    batch_id: str
    keyword: str = "小鹏汽车"
    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    platforms: list[Platform]
    source_policy: str = "demo_mock_hotboard_with_comments"
    posts: list[SocialPost]


class ExtractedClaim(BaseModel):
    vehicle_model: str | None = Field(default=None, description="Detected XPENG vehicle model, such as G6/G9/P7/X9.")
    core_claim: str = Field(description="Main user claim in one concise sentence.")
    context: str = Field(description="Situation, feature, OTA version, scenario, or usage context.")
    emotion_intensity: Literal[1, 2, 3, 4, 5] = Field(description="1 neutral, 5 highly negative or urgent.")
    claim_keywords: list[str] = Field(default_factory=list)
    representative_comments: list[str] = Field(default_factory=list)


class EvidenceChunk(BaseModel):
    source: str
    title: str
    content: str
    score: float = 0.0


class AgentResult(BaseModel):
    post_id: str
    platform: Platform
    title: str | None = None
    extraction: ExtractedClaim
    category: OpinionCategory
    summary: str
    pr_script: str
    evidence: list[EvidenceChunk]
    confidence: float = Field(ge=0, le=1)


class PieSlice(BaseModel):
    category: OpinionCategory
    count: int
    ratio: float = Field(ge=0, le=1)


class SentimentSlice(BaseModel):
    sentiment: CommentSentiment
    raw_count: int
    raw_ratio: float = Field(ge=0, le=1)
    weighted_score: float
    weighted_ratio: float = Field(ge=0, le=1)


class TopicSentimentInsight(BaseModel):
    topic: str
    weighted_score: float
    evidence_comments: list[str] = Field(default_factory=list)
    related_posts: list[str] = Field(default_factory=list)


class RankedCommentEvidence(BaseModel):
    sentiment: CommentSentiment
    topic: str
    platform: Platform
    post_id: str
    post_title: str | None = None
    post_rank: int | None = None
    post_hot_score: float = 0.0
    comment_id: str
    comment_text: str
    comment_likes: int = 0
    sort_score: float = 0.0


class TrendReport(BaseModel):
    batch_id: str
    keyword: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    total_posts: int
    total_comments_sampled: int
    top_platforms: dict[str, int]
    category_distribution: list[PieSlice]
    comment_sentiment_distribution: list[SentimentSlice]
    weighted_negative_pressure: float = Field(ge=0, le=1)
    one_sentence_summary: str
    community_trend: str
    positive_highlights: list[TopicSentimentInsight]
    neutral_concerns: list[TopicSentimentInsight]
    negative_pain_points: list[TopicSentimentInsight]
    positive_evidence: list[RankedCommentEvidence] = Field(default_factory=list)
    neutral_evidence: list[RankedCommentEvidence] = Field(default_factory=list)
    negative_evidence: list[RankedCommentEvidence] = Field(default_factory=list)
    risk_level: Literal["low", "medium", "high", "critical"]
    key_topics: list[str]
    top_cases: list[AgentResult]
    recommended_actions: list[str]


class FeishuWebhookPayload(BaseModel):
    event_id: str | None = None
    record_id: str | None = None
    post: SocialPost | None = None
    batch: HotboardBatch | None = None
    fields: dict[str, Any] = Field(default_factory=dict)


class FeishuWritebackPayload(BaseModel):
    record_id: str
    fields: dict[str, Any]
