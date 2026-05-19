from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import Settings
from app.models.voc import AgentResult, FeishuWritebackPayload, SocialPost, TrendReport


class FeishuBaseClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def append_social_post(self, post: SocialPost) -> str:
        record_id = f"rec_{post.post_id}"
        payload = FeishuWritebackPayload(record_id=record_id, fields=self._post_fields(post))
        await self._write(payload)
        return record_id

    async def write_agent_result(self, record_id: str, result: AgentResult) -> None:
        payload = FeishuWritebackPayload(record_id=record_id, fields=self._result_fields(result))
        await self._write(payload)

    async def write_trend_report(self, report: TrendReport) -> None:
        payload = FeishuWritebackPayload(record_id=f"report_{report.batch_id}", fields=self._report_fields(report))
        await self._write(payload)

    async def _write(self, payload: FeishuWritebackPayload) -> None:
        if self.settings.feishu_mock_mode:
            self._write_mock(payload)
            return
        await self._write_real(payload)

    def _write_mock(self, payload: FeishuWritebackPayload) -> None:
        store = self.settings.mock_feishu_store
        store.parent.mkdir(parents=True, exist_ok=True)
        envelope = {
            "written_at": datetime.now(UTC).isoformat(),
            "record_id": payload.record_id,
            "fields": payload.fields,
        }
        with store.open("a", encoding="utf-8") as file:
            file.write(json.dumps(envelope, ensure_ascii=False) + "\n")

    async def _write_real(self, payload: FeishuWritebackPayload) -> None:
        if not all([self.settings.feishu_app_id, self.settings.feishu_app_secret, self.settings.feishu_base_app_token, self.settings.feishu_base_table_id]):
            raise RuntimeError("Feishu credentials are incomplete; set FEISHU_MOCK_MODE=true for local demo.")
        raise NotImplementedError("Real Feishu OpenAPI writeback boundary is ready; add tenant token and records PATCH/POST calls here.")

    def _post_fields(self, post: SocialPost) -> dict:
        return {
            "数据类型": "hot_post",
            "来源平台": post.platform.value,
            "来源类型": post.source_type.value,
            "热榜排名": post.rank,
            "原帖ID": post.post_id,
            "标题": post.title,
            "作者": post.author,
            "原文": post.text,
            "点赞数": post.likes,
            "评论数": post.comment_count,
            "分享数": post.shares,
            "浏览数": post.metrics.views,
            "热度分": post.metrics.hot_score,
            "采样评论": "\n".join(comment.text for comment in post.comments[:5]),
            "发布时间": post.published_at.isoformat(),
            "处理状态": "待分析",
        }

    def _result_fields(self, result: AgentResult) -> dict:
        return {
            "数据类型": "post_analysis",
            "处理状态": "已分析",
            "平台": result.platform.value,
            "标题": result.title,
            "车型": result.extraction.vehicle_model,
            "核心主张": result.extraction.core_claim,
            "场景上下文": result.extraction.context,
            "情绪强度": result.extraction.emotion_intensity,
            "舆情定性分类": result.category.value,
            "一句话总结": result.summary,
            "公关/社群安抚话术": result.pr_script,
            "代表评论": "\n".join(result.extraction.representative_comments),
            "置信度": result.confidence,
            "证据来源": "\n".join(f"{item.title}: {Path(item.source).name}" for item in result.evidence),
        }

    def _report_fields(self, report: TrendReport) -> dict:
        return {
            "数据类型": "trend_report",
            "批次ID": report.batch_id,
            "关键词": report.keyword,
            "帖子总数": report.total_posts,
            "采样评论数": report.total_comments_sampled,
            "平台分布": report.top_platforms,
            "饼图分类分布": [item.model_dump(mode="json") for item in report.category_distribution],
            "评论情绪分布": [item.model_dump(mode="json") for item in report.comment_sentiment_distribution],
            "差评中评加权压力": report.weighted_negative_pressure,
            "一句话总结当前社区趋势": report.one_sentence_summary,
            "社区趋势分析": report.community_trend,
            "好评集中点": [item.model_dump(mode="json") for item in report.positive_highlights],
            "中评关注点": [item.model_dump(mode="json") for item in report.neutral_concerns],
            "差评痛点": [item.model_dump(mode="json") for item in report.negative_pain_points],
            "风险等级": report.risk_level,
            "核心话题": report.key_topics,
            "建议动作": report.recommended_actions,
            "生成时间": report.generated_at.isoformat(),
        }

