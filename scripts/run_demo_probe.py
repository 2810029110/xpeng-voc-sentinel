import asyncio

from app.scheduler.social_probe import run_demo_probe


if __name__ == "__main__":
    batch_id = asyncio.run(run_demo_probe())
    print(f"Generated trend report for batch {batch_id}.")
