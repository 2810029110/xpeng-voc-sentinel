import asyncio
import json

from app.core.dependencies import get_demo_intake, get_pipeline
from app.reports.renderer import VOCReportRenderer


if __name__ == "__main__":
    async def main() -> None:
        batch = get_demo_intake().hotboard_batch(limit=10)
        report = await get_pipeline().process_batch(batch)
        renderer = VOCReportRenderer()
        stable_report = renderer.render(report)
        compact = stable_report.model_dump(mode="json")
        print(json.dumps(compact, ensure_ascii=False, indent=2))

    asyncio.run(main())
