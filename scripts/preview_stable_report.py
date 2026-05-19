import asyncio
import json
from pathlib import Path

from app.core.dependencies import get_demo_intake, get_pipeline
from app.reports.renderer import VOCReportRenderer


if __name__ == "__main__":
    async def main() -> None:
        output_dir = Path("data/reports")
        output_dir.mkdir(parents=True, exist_ok=True)

        batch = get_demo_intake().hotboard_batch(limit=10)
        trend_report = await get_pipeline().process_batch(batch)
        renderer = VOCReportRenderer()
        stable_report = renderer.render(trend_report)
        markdown = renderer.render_markdown(stable_report)

        json_path = output_dir / f"{trend_report.batch_id}-stable-report.json"
        markdown_path = output_dir / f"{trend_report.batch_id}-stable-report.md"
        json_path.write_text(json.dumps(stable_report.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
        markdown_path.write_text(markdown, encoding="utf-8")

        print(markdown)
        print(f"\nSaved JSON: {json_path}")
        print(f"Saved Markdown: {markdown_path}")

    asyncio.run(main())
