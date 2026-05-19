import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_demo_intake, get_pipeline
from app.main import app
from app.reports.renderer import VOCReportRenderer


@pytest.mark.asyncio
async def test_stable_report_hides_internal_scoring_terms():
    batch = get_demo_intake().hotboard_batch(limit=10)
    trend_report = await get_pipeline().process_batch(batch)
    renderer = VOCReportRenderer()
    markdown = renderer.render_markdown(renderer.render(trend_report))

    assert "加权" not in markdown
    assert "风险等级" not in markdown
    assert "算法" not in markdown
    assert "【一句话结论】" in markdown
    assert "【评论情绪结构】" in markdown
    assert "【对外沟通话术】" in markdown


def test_dashboard_routes_are_available():
    client = TestClient(app)
    page = client.get("/dashboard")
    data = client.get("/dashboard/data")

    assert page.status_code == 200
    assert "社区舆情智能哨兵" in page.text
    assert data.status_code == 200
    payload = data.json()
    assert payload["stable_report"]["headline"]
    assert payload["charts"]["sentiment_pie"]
