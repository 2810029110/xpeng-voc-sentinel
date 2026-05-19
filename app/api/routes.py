from fastapi import APIRouter, BackgroundTasks, Depends

from app.core.dependencies import get_crawler_refresh_service, get_demo_intake, get_mediacrawler_importer, get_pipeline
from app.models.voc import AgentResult, FeishuWebhookPayload, HotboardBatch, Platform, SocialPost, TrendReport
from app.reports.renderer import StableVOCReport, VOCReportRenderer
from app.services.crawler_refresh import CrawlerRefreshService, RefreshJob
from app.services.demo_intake import DemoIntakeService
from app.services.mediacrawler_importer import MediaCrawlerImporter
from app.services.pipeline import VOCPipeline

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "xpeng-voc-sentinel"}


@router.post("/webhooks/feishu", response_model=AgentResult | TrendReport)
async def feishu_webhook(payload: FeishuWebhookPayload, pipeline: VOCPipeline = Depends(get_pipeline)) -> AgentResult | TrendReport:
    if payload.batch:
        return await pipeline.process_batch(payload.batch)
    post = payload.post or SocialPost.model_validate(payload.fields)
    return await pipeline.process_post(post=post, record_id=payload.record_id)


@router.get("/demo/hotboard", response_model=HotboardBatch)
async def demo_hotboard(limit: int = 10, platform: str = "all", intake: DemoIntakeService = Depends(get_demo_intake)) -> HotboardBatch:
    return intake.hotboard_batch(limit=limit, platform=parse_platform(platform))


@router.get("/mediacrawler/hotboard", response_model=HotboardBatch)
async def mediacrawler_hotboard(limit: int = 10, platform: str = "all", importer: MediaCrawlerImporter = Depends(get_mediacrawler_importer)) -> HotboardBatch:
    return importer.hotboard_batch(limit=limit, platform=parse_platform(platform))


@router.post("/mediacrawler/refresh", response_model=RefreshJob)
async def refresh_mediacrawler(service: CrawlerRefreshService = Depends(get_crawler_refresh_service)) -> RefreshJob:
    return await service.start_refresh()


@router.get("/mediacrawler/refresh/status", response_model=RefreshJob)
async def mediacrawler_refresh_status(service: CrawlerRefreshService = Depends(get_crawler_refresh_service)) -> RefreshJob:
    return service.status()


@router.post("/mediacrawler/ensure-data", response_model=RefreshJob)
async def ensure_mediacrawler_data(service: CrawlerRefreshService = Depends(get_crawler_refresh_service)) -> RefreshJob:
    return await service.ensure_data()


@router.post("/demo/report", response_model=TrendReport)
async def demo_report(limit: int = 10, platform: str = "all", intake: DemoIntakeService = Depends(get_demo_intake), pipeline: VOCPipeline = Depends(get_pipeline)) -> TrendReport:
    batch = intake.hotboard_batch(limit=limit, platform=parse_platform(platform))
    return await pipeline.process_batch(batch)


@router.get("/dashboard/data")
async def dashboard_data(
    limit: int = 10,
    platform: str = "all",
    source: str = "mediacrawler",
    intake: DemoIntakeService = Depends(get_demo_intake),
    importer: MediaCrawlerImporter = Depends(get_mediacrawler_importer),
    pipeline: VOCPipeline = Depends(get_pipeline),
) -> dict:
    selected_platform = parse_platform(platform)
    batch = (
        importer.hotboard_batch(limit=limit, platform=selected_platform)
        if source == "mediacrawler"
        else intake.hotboard_batch(limit=limit, platform=selected_platform)
    )
    trend_report = await pipeline.process_batch(batch)
    stable_report = VOCReportRenderer().render(trend_report)
    return {
        "batch": batch.model_dump(mode="json"),
        "trend_report": trend_report.model_dump(mode="json"),
        "stable_report": stable_report.model_dump(mode="json"),
        "selected_platform": platform,
        "selected_source": source,
        "available_platforms": ["all", "bilibili", "douyin", "weibo", "xiaohongshu"],
        "charts": {
            "sentiment_pie": [
                {"label": self_label(item.sentiment), "value": item.raw_count, "ratio": item.raw_ratio}
                for item in trend_report.comment_sentiment_distribution
            ],
            "topic_bars": [
                {"topic": item.topic, "score": item.weighted_score, "type": "差评"}
                for item in trend_report.negative_pain_points[:5]
            ],
        },
    }


@router.post("/demo/analyze", response_model=AgentResult)
async def analyze_post(post: SocialPost, pipeline: VOCPipeline = Depends(get_pipeline)) -> AgentResult:
    return await pipeline.process_post(post)


@router.post("/demo/seed")
async def seed_demo(
    background_tasks: BackgroundTasks,
    limit: int = 10,
    intake: DemoIntakeService = Depends(get_demo_intake),
    pipeline: VOCPipeline = Depends(get_pipeline),
) -> dict:
    batch = intake.hotboard_batch(limit=limit)
    background_tasks.add_task(pipeline.process_batch, batch)
    return {"status": "accepted", "batch_id": batch.batch_id, "queued_posts": len(batch.posts), "message": "Hotboard batch is being analyzed and written to mock Feishu store."}


@router.get("/demo/posts", response_model=list[SocialPost])
async def demo_posts(platform: str = "all", intake: DemoIntakeService = Depends(get_demo_intake)) -> list[SocialPost]:
    return intake.high_impact_posts(platform=parse_platform(platform))


def self_label(sentiment) -> str:
    value = getattr(sentiment, "value", str(sentiment))
    return {"positive": "好评", "neutral": "中评", "negative": "差评", "unknown": "未知"}.get(value, value)



def parse_platform(platform: str) -> Platform | None:
    if platform in ("", "all", "全部"):
        return None
    return Platform(platform)

