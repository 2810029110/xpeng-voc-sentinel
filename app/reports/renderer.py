from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.voc import CommentSentiment, RankedCommentEvidence, TrendReport


class ResponseScripts(BaseModel):
    safety_or_rumor: str
    product_followup: str
    positive_engagement: str


class StableVOCReport(BaseModel):
    headline: str
    overview: list[str] = Field(default_factory=list)
    sentiment_structure: list[str] = Field(default_factory=list)
    positive_highlights: list[str] = Field(default_factory=list)
    neutral_concerns: list[str] = Field(default_factory=list)
    negative_risks: list[str] = Field(default_factory=list)
    operation_actions: list[str] = Field(default_factory=list)
    response_scripts: ResponseScripts


class VOCReportRenderer:
    def render(self, report: TrendReport) -> StableVOCReport:
        return StableVOCReport(
            headline=self._headline(report),
            overview=self._overview(report),
            sentiment_structure=self._sentiment_structure(report),
            positive_highlights=self._evidence_lines(report.positive_evidence),
            neutral_concerns=self._evidence_lines(report.neutral_evidence),
            negative_risks=self._evidence_lines(report.negative_evidence),
            operation_actions=self._public_actions(report),
            response_scripts=self._response_scripts(report),
        )

    def render_markdown(self, stable_report: StableVOCReport) -> str:
        sections = [
            ("【一句话结论】", [stable_report.headline]),
            ("【舆情概览】", stable_report.overview),
            ("【评论情绪结构】", stable_report.sentiment_structure),
            ("【好评集中点】", stable_report.positive_highlights),
            ("【中评关注点】", stable_report.neutral_concerns),
            ("【差评风险点】", stable_report.negative_risks),
            ("【运营建议】", stable_report.operation_actions),
            (
                "【对外沟通话术】",
                [
                    f"安全/事实澄清：{stable_report.response_scripts.safety_or_rumor}",
                    f"产品体验跟进：{stable_report.response_scripts.product_followup}",
                    f"正向互动：{stable_report.response_scripts.positive_engagement}",
                ],
            ),
        ]
        lines: list[str] = []
        for title, items in sections:
            lines.append(title)
            for item in items or ["暂无明显聚类，建议继续观察。"]:
                lines.append(f"- {item}")
            lines.append("")
        return "\n".join(lines).strip() + "\n"

    def _headline(self, report: TrendReport) -> str:
        topics = "、".join(report.key_topics[:3])
        top_negative = report.negative_pain_points[0].topic if report.negative_pain_points else "暂无集中差评"
        return f"当前小鹏汽车社区讨论集中在{topics}，需优先关注{top_negative}相关反馈，同时放大正向体验亮点。"

    def _overview(self, report: TrendReport) -> list[str]:
        platforms = "、".join(f"{name} {count}条" for name, count in report.top_platforms.items())
        topics = "、".join(report.key_topics[:5])
        return [
            f"当前收集到 {report.total_posts} 条小鹏汽车相关热帖、{report.total_comments_sampled} 条代表评论，主要平台为：{platforms}。",
            f"社区讨论热度主要来自用户疑虑和体验反馈，建议优先处理高关注负向话题。",
            f"核心讨论主题集中在：{topics}。",
        ]

    def _sentiment_structure(self, report: TrendReport) -> list[str]:
        names = {
            CommentSentiment.positive: "好评",
            CommentSentiment.neutral: "中评",
            CommentSentiment.negative: "差评",
            CommentSentiment.unknown: "未知",
        }
        return [
            f"{names[item.sentiment]}：约 {item.raw_ratio:.0%}，样本 {item.raw_count} 条。"
            for item in report.comment_sentiment_distribution
        ]

    def _evidence_lines(self, evidence: list[RankedCommentEvidence]) -> list[str]:
        lines = []
        for item in evidence[:3]:
            rank = f"热榜第{item.post_rank}位" if item.post_rank else "搜索高热"
            likes = f"{item.comment_likes}赞"
            title = item.post_title or item.post_id
            lines.append(f"{item.topic}｜{rank}｜{likes}｜《{title}》：“{item.comment_text}”")
        return lines

    def _public_actions(self, report: TrendReport) -> list[str]:
        actions = []
        if report.negative_pain_points:
            actions.append(f"优先处理{report.negative_pain_points[0].topic}相关反馈，准备事实说明、升级路径和统一回复口径。")
        if report.neutral_concerns:
            actions.append(f"围绕{report.neutral_concerns[0].topic}补充 FAQ 和使用边界说明，降低观望用户疑虑。")
        if report.positive_highlights:
            actions.append(f"放大{report.positive_highlights[0].topic}正向体验，沉淀真实用户案例用于社区互动。")
        return actions or ["保持常规社区互动，持续观察新增高热评论。"]

    def _response_scripts(self, report: TrendReport) -> ResponseScripts:
        top_negative = report.negative_pain_points[0].topic if report.negative_pain_points else "高关注问题"
        top_neutral = report.neutral_concerns[0].topic if report.neutral_concerns else "用户疑虑"
        top_positive = report.positive_highlights[0].topic if report.positive_highlights else "真实体验反馈"
        return ResponseScripts(
            safety_or_rumor=(
                f"感谢大家关注{top_negative}相关讨论。涉及安全或事故类信息，我们会以官方调查、权威结论和车辆日志为准，"
                "在事实确认后及时同步进展，也欢迎用户通过官方渠道提供具体车辆信息协助核查。"
            ),
            product_followup=(
                f"我们理解大家对{top_neutral}的关注。相关体验可能受使用场景、版本状态或功能边界影响，"
                "建议用户提供车型、版本号、发生时间和复现路径，我们会同步产品与服务团队跟进。"
            ),
            positive_engagement=(
                f"感谢大家对{top_positive}的认可和真实分享。我们会把这些反馈同步给产品团队，"
                "也欢迎继续分享具体使用场景，帮助更多用户了解真实体验。"
            ),
        )


