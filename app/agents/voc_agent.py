from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from app.models.voc import (
    AgentResult,
    CommentSentiment,
    ExtractedClaim,
    HotboardBatch,
    OpinionCategory,
    PieSlice,
    RankedCommentEvidence,
    SentimentSlice,
    SocialComment,
    SocialPost,
    TopicSentimentInsight,
    TrendReport,
)
from app.rag.retriever import HybridRetriever


@dataclass(frozen=True)
class WeightedComment:
    post_id: str
    post_title: str | None
    post_rank: int | None
    post_hot_score: float
    platform: object
    comment_id: str
    text: str
    likes: int
    sentiment: CommentSentiment
    topic: str
    weight: float


class VOCAgent:
    """Async demo agent; replace internals with LangGraph nodes when adding real LLM calls."""

    sentiment_weights = {
        CommentSentiment.positive: 0.8,
        CommentSentiment.neutral: 1.2,
        CommentSentiment.negative: 2.2,
        CommentSentiment.unknown: 1.0,
    }

    def __init__(self, retriever: HybridRetriever) -> None:
        self.retriever = retriever

    async def analyze(self, post: SocialPost) -> AgentResult:
        extraction = self._extract(post)
        evidence = await self.retriever.retrieve(extraction)
        category = self._classify(extraction, evidence)
        summary = self._summarize(post, extraction, category)
        pr_script = self._generate_pr_script(extraction, category, evidence)
        confidence = self._confidence(category, evidence)

        return AgentResult(
            post_id=post.post_id,
            platform=post.platform,
            title=post.title,
            extraction=extraction,
            category=category,
            summary=summary,
            pr_script=pr_script,
            evidence=evidence,
            confidence=confidence,
        )

    async def report(self, batch: HotboardBatch) -> TrendReport:
        results = [await self.analyze(post) for post in batch.posts]
        weighted_comments = [comment for post in batch.posts for comment in self._weighted_comments(post)]
        category_counts = Counter(result.category for result in results)
        total_posts = len(results) or 1
        distribution = [
            PieSlice(category=category, count=count, ratio=round(count / total_posts, 4))
            for category, count in category_counts.most_common()
        ]
        platform_counts = Counter(post.platform.value for post in batch.posts)
        topic_counts = Counter(keyword for result in results for keyword in result.extraction.claim_keywords)
        key_topics = [topic for topic, _ in topic_counts.most_common(6)] or ["小鹏汽车"]
        sentiment_distribution = self._sentiment_distribution(weighted_comments)
        weighted_negative_pressure = self._weighted_negative_pressure(sentiment_distribution)
        negative_count = sum(
            category_counts[category]
            for category in [OpinionCategory.malicious_rumor, OpinionCategory.misunderstanding, OpinionCategory.product_bug]
        )
        risk_level = self._risk_level(negative_count, total_posts, results, weighted_negative_pressure)
        positive_highlights = self._topic_insights(weighted_comments, CommentSentiment.positive)
        neutral_concerns = self._topic_insights(weighted_comments, CommentSentiment.neutral)
        negative_pain_points = self._topic_insights(weighted_comments, CommentSentiment.negative)
        positive_evidence = self._ranked_evidence(weighted_comments, CommentSentiment.positive)
        neutral_evidence = self._ranked_evidence(weighted_comments, CommentSentiment.neutral)
        negative_evidence = self._ranked_evidence(weighted_comments, CommentSentiment.negative)

        return TrendReport(
            batch_id=batch.batch_id,
            keyword=batch.keyword,
            total_posts=len(batch.posts),
            total_comments_sampled=sum(len(post.comments) for post in batch.posts),
            top_platforms=dict(platform_counts.most_common()),
            category_distribution=distribution,
            comment_sentiment_distribution=sentiment_distribution,
            weighted_negative_pressure=weighted_negative_pressure,
            one_sentence_summary=self._one_sentence_report(key_topics, risk_level, weighted_negative_pressure, negative_pain_points),
            community_trend=self._community_trend(platform_counts, positive_highlights, neutral_concerns, negative_pain_points),
            positive_highlights=positive_highlights,
            neutral_concerns=neutral_concerns,
            negative_pain_points=negative_pain_points,
            positive_evidence=positive_evidence,
            neutral_evidence=neutral_evidence,
            negative_evidence=negative_evidence,
            risk_level=risk_level,
            key_topics=key_topics,
            top_cases=results[:5],
            recommended_actions=self._recommended_actions(category_counts, negative_pain_points, neutral_concerns),
        )

    def _extract(self, post: SocialPost) -> ExtractedClaim:
        text = self._analysis_text(post)
        return ExtractedClaim(
            vehicle_model=self._find_model(text),
            core_claim=self._core_claim(post),
            context=self._context(text),
            emotion_intensity=self._emotion(text),
            claim_keywords=self._keywords(text),
            representative_comments=[comment.text for comment in sorted(post.comments, key=lambda item: item.likes, reverse=True)[:3]],
        )

    def _weighted_comments(self, post: SocialPost) -> list[WeightedComment]:
        weighted = []
        for comment in post.comments:
            sentiment = self._comment_sentiment(comment)
            topic = self._comment_topic(comment.text, post.text)
            engagement_boost = 1 + min(comment.likes, 500) / 500
            post_heat_boost = 1 + min(post.metrics.hot_score, 100) / 250
            weight = round(self.sentiment_weights[sentiment] * engagement_boost * post_heat_boost, 4)
            weighted.append(
                WeightedComment(
                    post_id=post.post_id,
                    post_title=post.title,
                    post_rank=post.rank,
                    post_hot_score=post.metrics.hot_score,
                    platform=post.platform,
                    comment_id=comment.comment_id,
                    text=comment.text,
                    likes=comment.likes,
                    sentiment=sentiment,
                    topic=topic,
                    weight=weight,
                )
            )
        return weighted

    def _comment_sentiment(self, comment: SocialComment) -> CommentSentiment:
        if comment.sentiment_hint is not CommentSentiment.unknown:
            return comment.sentiment_hint
        text = comment.text
        if any(word in text for word in ["好用", "稳定", "喜欢", "满意", "安心", "不错", "认可"]):
            return CommentSentiment.positive
        if any(word in text for word in ["失望", "投诉", "危险", "故障", "欺骗", "太差", "离谱", "曝光"]):
            return CommentSentiment.negative
        return CommentSentiment.neutral

    def _comment_topic(self, comment_text: str, post_text: str) -> str:
        text = f"{comment_text}\n{post_text}"
        topics = self._keywords(text)
        return topics[0] if topics else "综合体验"

    def _sentiment_distribution(self, weighted_comments: list[WeightedComment]) -> list[SentimentSlice]:
        raw_counts = Counter(comment.sentiment for comment in weighted_comments)
        weighted_scores = Counter()
        for comment in weighted_comments:
            weighted_scores[comment.sentiment] += comment.weight
        raw_total = sum(raw_counts.values()) or 1
        weighted_total = sum(weighted_scores.values()) or 1
        order = [CommentSentiment.negative, CommentSentiment.neutral, CommentSentiment.positive, CommentSentiment.unknown]
        return [
            SentimentSlice(
                sentiment=sentiment,
                raw_count=raw_counts[sentiment],
                raw_ratio=round(raw_counts[sentiment] / raw_total, 4),
                weighted_score=round(weighted_scores[sentiment], 4),
                weighted_ratio=round(weighted_scores[sentiment] / weighted_total, 4),
            )
            for sentiment in order
            if raw_counts[sentiment] or weighted_scores[sentiment]
        ]

    def _weighted_negative_pressure(self, distribution: list[SentimentSlice]) -> float:
        negative = next((item.weighted_ratio for item in distribution if item.sentiment is CommentSentiment.negative), 0.0)
        neutral = next((item.weighted_ratio for item in distribution if item.sentiment is CommentSentiment.neutral), 0.0)
        return round(min(1.0, negative + neutral * 0.45), 4)

    def _topic_insights(self, comments: list[WeightedComment], sentiment: CommentSentiment) -> list[TopicSentimentInsight]:
        grouped: dict[str, list[WeightedComment]] = defaultdict(list)
        for comment in comments:
            if comment.sentiment is sentiment:
                grouped[comment.topic].append(comment)
        insights = []
        for topic, items in grouped.items():
            items.sort(key=lambda item: item.weight, reverse=True)
            insights.append(
                TopicSentimentInsight(
                    topic=topic,
                    weighted_score=round(sum(item.weight for item in items), 4),
                    evidence_comments=[item.text for item in items[:3]],
                    related_posts=list(dict.fromkeys(item.post_title or item.post_id for item in items[:3])),
                )
            )
        insights.sort(key=lambda item: item.weighted_score, reverse=True)
        return insights[:5]

    def _ranked_evidence(self, comments: list[WeightedComment], sentiment: CommentSentiment) -> list[RankedCommentEvidence]:
        selected = [comment for comment in comments if comment.sentiment is sentiment]
        selected.sort(key=lambda item: (item.likes, -(item.post_rank or 999), item.post_hot_score), reverse=True)
        return [
            RankedCommentEvidence(
                sentiment=comment.sentiment,
                topic=comment.topic,
                platform=comment.platform,
                post_id=comment.post_id,
                post_title=comment.post_title,
                post_rank=comment.post_rank,
                post_hot_score=comment.post_hot_score,
                comment_id=comment.comment_id,
                comment_text=comment.text,
                comment_likes=comment.likes,
                sort_score=round(comment.likes + comment.post_hot_score * 10 + (1000 / max(comment.post_rank or 1000, 1)), 2),
            )
            for comment in selected[:6]
        ]

    def _analysis_text(self, post: SocialPost) -> str:
        comment_text = "\n".join(comment.text for comment in post.comments)
        return f"{post.title or ''}\n{post.text}\n{comment_text}"

    def _find_model(self, text: str) -> str | None:
        match = re.search(r"\b(G6|G9|P7|P7i|X9|MONA\s*M03|M03)\b", text, flags=re.IGNORECASE)
        return match.group(1).upper() if match else None

    def _keywords(self, text: str) -> list[str]:
        candidates = {
            "智驾": ["智驾", "NGP", "XNGP", "自动驾驶", "辅助驾驶", "接管"],
            "续航": ["续航", "电耗", "掉电", "虚标", "冬天"],
            "充电": ["充电", "超充", "快充", "补能"],
            "OTA": ["OTA", "升级", "版本"],
            "刹车/安全": ["刹车", "制动", "事故", "隐瞒", "危险", "安全"],
            "车机/软件": ["车机", "卡死", "重启", "报错", "系统"],
            "交付": ["交付", "提车", "等待", "排产"],
            "服务": ["门店", "售后", "客服", "工单", "解释"],
            "价格权益": ["价格", "优惠", "金融", "同价位", "性价比", "背刺", "权益"],
            "外观内饰": ["外观", "内饰", "线条", "颜色", "氛围灯", "材质", "颜值"],
            "空间舒适": ["空间", "舒适", "座椅", "家用", "静音"],
        }
        lowered = text.lower()
        return [label for label, aliases in candidates.items() if any(alias.lower() in lowered for alias in aliases)]

    def _emotion(self, text: str) -> int:
        severe = ["欺骗", "垃圾", "维权", "事故", "危险", "退车", "投诉", "曝光", "隐瞒", "失灵"]
        medium = ["失望", "离谱", "不满", "焦虑", "问题", "吐槽", "误导"]
        if any(word in text for word in severe):
            return 5
        if any(word in text for word in medium):
            return 4
        if "?" in text or "吗" in text:
            return 3
        return 2

    def _core_claim(self, post: SocialPost) -> str:
        title = f"{post.title}：" if post.title else ""
        cleaned = re.sub(r"[#@]\S+", "", post.text).strip()
        return f"{title}{cleaned}"[:100]

    def _context(self, text: str) -> str:
        if "OTA" in text.upper() or "升级" in text:
            return "OTA/软件升级相关讨论"
        if "智驾" in text or "接管" in text or "NGP" in text.upper():
            return "智能驾驶功能边界讨论"
        if "续航" in text or "电耗" in text or "冬天" in text:
            return "续航与能耗场景"
        if "刹车" in text or "事故" in text:
            return "安全风险传言"
        if "交付" in text or "提车" in text:
            return "交付等待与订单沟通"
        return "社交媒体公开讨论"

    def _classify(self, extraction: ExtractedClaim, evidence: list) -> OpinionCategory:
        claim = extraction.core_claim
        evidence_text = "\n".join(item.content for item in evidence)
        if any(word in claim for word in ["自燃", "刹车失灵", "隐瞒"]):
            if "没有公开证据支持" in evidence_text or "官方事故调查" in evidence_text:
                return OpinionCategory.malicious_rumor
        if any(word in claim for word in ["虚标", "不能用", "完全没有", "骗人", "误导"]):
            if any(word in evidence_text for word in ["工况", "使用条件", "功能边界", "环境温度", "接管提醒"]):
                return OpinionCategory.misunderstanding
        if any(word in claim for word in ["故障", "无法", "报错", "异响", "卡死"]):
            return OpinionCategory.product_bug
        if extraction.emotion_intensity >= 4:
            return OpinionCategory.misunderstanding
        return OpinionCategory.positive_neutral

    def _summarize(self, post: SocialPost, extraction: ExtractedClaim, category: OpinionCategory) -> str:
        return f"{post.platform.value}热榜第{post.rank or '-'}位聚焦{extraction.vehicle_model or '小鹏汽车'}的{extraction.context}，定性为{category.value}。"

    def _generate_pr_script(self, extraction: ExtractedClaim, category: OpinionCategory, evidence: list) -> str:
        lead = evidence[0].title if evidence else "官方资料"
        if category is OpinionCategory.malicious_rumor:
            return f"感谢关注，我们已记录该信息。基于目前{lead}，相关说法与已公开事实不一致，建议以官方渠道和权威调查结果为准，我们也会持续同步进展。"
        if category is OpinionCategory.misunderstanding:
            return f"理解大家的担心。该讨论更多与使用场景或功能边界有关，{lead}中已有说明。建议按官方指引判断，如仍有异常可私信车辆信息协助排查。"
        if category is OpinionCategory.product_bug:
            return f"非常抱歉带来困扰。建议尽快通过App/门店提交车型、版本号、发生时间和车辆日志，我们会同步产品与售后团队跟进。"
        return "感谢认可与反馈，我们会继续关注真实车主体验，并把建议同步给产品团队持续优化。"

    def _confidence(self, category: OpinionCategory, evidence: list) -> float:
        best_score = max((item.score for item in evidence), default=0.0)
        base = 0.55 + min(best_score, 5.0) * 0.07
        if category is OpinionCategory.product_bug:
            base -= 0.05
        return round(min(base, 0.92), 2)

    def _risk_level(self, negative_count: int, total: int, results: list[AgentResult], weighted_negative_pressure: float) -> str:
        severe = any(result.category is OpinionCategory.malicious_rumor or result.extraction.emotion_intensity >= 5 for result in results)
        ratio = negative_count / total
        if severe and weighted_negative_pressure >= 0.55:
            return "critical"
        if severe or ratio >= 0.6 or weighted_negative_pressure >= 0.45:
            return "high"
        if ratio >= 0.3 or weighted_negative_pressure >= 0.25:
            return "medium"
        return "low"

    def _one_sentence_report(
        self,
        key_topics: list[str],
        risk_level: str,
        weighted_negative_pressure: float,
        negative_pain_points: list[TopicSentimentInsight],
    ) -> str:
        top_topic = "、".join(key_topics[:3])
        pain = negative_pain_points[0].topic if negative_pain_points else "暂无集中差评"
        return f"当前小鹏汽车舆论集中在{top_topic}，差评/中评加权压力为{weighted_negative_pressure:.0%}，风险等级{risk_level}，首要痛点是{pain}。"

    def _community_trend(
        self,
        platform_counts: Counter,
        positive_highlights: list[TopicSentimentInsight],
        neutral_concerns: list[TopicSentimentInsight],
        negative_pain_points: list[TopicSentimentInsight],
    ) -> str:
        positive = "、".join(item.topic for item in positive_highlights[:3]) or "暂无显著好评聚类"
        neutral = "、".join(item.topic for item in neutral_concerns[:3]) or "暂无显著中评聚类"
        negative = "、".join(item.topic for item in negative_pain_points[:3]) or "暂无显著差评聚类"
        return f"讨论主要来自{', '.join(platform_counts.keys())}；好评集中在{positive}，中评集中在{neutral}，差评集中在{negative}。"

    def _recommended_actions(
        self,
        category_counts: Counter,
        negative_pain_points: list[TopicSentimentInsight],
        neutral_concerns: list[TopicSentimentInsight],
    ) -> list[str]:
        actions = []
        if category_counts[OpinionCategory.malicious_rumor]:
            actions.append("对事实违背类传言建立澄清卡片，只引用官方调查和可公开证据。")
        if category_counts[OpinionCategory.product_bug]:
            actions.append("对真实Bug类反馈进入工单与产品日志收集流程，明确跟进承诺。")
        if negative_pain_points:
            actions.append(f"优先处理差评最高话题：{negative_pain_points[0].topic}，准备解释口径与升级路径。")
        if neutral_concerns:
            actions.append(f"对中评最高话题：{neutral_concerns[0].topic}，发布边界说明/FAQ降低疑虑。")
        return actions or ["保持常规社区互动，沉淀正向反馈与用户建议。"]


