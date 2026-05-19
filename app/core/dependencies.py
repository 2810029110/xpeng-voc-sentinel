from app.agents.voc_agent import VOCAgent
from app.core.config import get_settings
from app.integrations.feishu import FeishuBaseClient
from app.rag.retriever import HybridRetriever
from app.services.crawler_refresh import CrawlerRefreshService
from app.services.demo_intake import DemoIntakeService
from app.services.mediacrawler_importer import MediaCrawlerImporter
from app.services.pipeline import VOCPipeline


def get_pipeline() -> VOCPipeline:
    settings = get_settings()
    retriever = HybridRetriever(settings.knowledge_base_path)
    agent = VOCAgent(retriever)
    feishu = FeishuBaseClient(settings)
    return VOCPipeline(agent=agent, feishu=feishu)


def get_demo_intake() -> DemoIntakeService:
    settings = get_settings()
    return DemoIntakeService(settings.sample_posts_path)


def get_mediacrawler_importer() -> MediaCrawlerImporter:
    settings = get_settings()
    return MediaCrawlerImporter(settings.mediacrawler_data_path)


_crawler_refresh_service: CrawlerRefreshService | None = None


def get_crawler_refresh_service() -> CrawlerRefreshService:
    global _crawler_refresh_service
    if _crawler_refresh_service is None:
        settings = get_settings()
        importer = MediaCrawlerImporter(settings.mediacrawler_data_path)
        _crawler_refresh_service = CrawlerRefreshService(settings.mediacrawler_data_path.parent, importer)
    return _crawler_refresh_service
