from __future__ import annotations

from app.agents.voc_agent import VOCAgent
from app.integrations.feishu import FeishuBaseClient
from app.models.voc import AgentResult, HotboardBatch, SocialPost, TrendReport


class VOCPipeline:
    def __init__(self, agent: VOCAgent, feishu: FeishuBaseClient) -> None:
        self.agent = agent
        self.feishu = feishu

    async def process_post(self, post: SocialPost, record_id: str | None = None) -> AgentResult:
        target_record_id = record_id or await self.feishu.append_social_post(post)
        result = await self.agent.analyze(post)
        await self.feishu.write_agent_result(target_record_id, result)
        return result

    async def process_batch(self, batch: HotboardBatch) -> TrendReport:
        report = await self.agent.report(batch)
        await self.feishu.write_trend_report(report)
        return report
