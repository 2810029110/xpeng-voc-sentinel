# VOC Intelligent Sentinel for XPENG

Runnable demo skeleton for a semi-real VOC public-opinion monitoring loop:

1. Simulated social media posts are loaded from `data/samples/social_posts.json`.
2. High-impact posts are filtered by likes/comments.
3. An async VOC agent extracts claim data and performs RAG-style classification against `data/knowledge_base`.
4. Results are written to a Feishu Base adapter. In demo mode, writeback is stored in `data/mock_feishu/records.jsonl`.
5. The generated fields are ready for Feishu Base table columns and dashboard charts.

## Directory Tree

```text
app/
  api/                 FastAPI routes and webhook endpoints
  agents/              Async VOC agent workflow, LangGraph-ready boundary
  core/                Settings and dependency assembly
  integrations/        Feishu Base adapter, mock-first with real API boundary
  models/              Pydantic schemas for posts, extraction, RAG, writeback
  rag/                 Local hybrid retriever boundary for FAISS/Chroma upgrade
  scheduler/           APScheduler demo social probe
  services/            Demo intake and end-to-end pipeline orchestration
data/
  knowledge_base/      Local official-doc-style Markdown evidence
  mock_feishu/         JSONL mock Feishu writeback output
  samples/             Simulated social media source posts
scripts/               One-shot demo commands
tests/                 Smoke tests
```

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
uvicorn app.main:app --reload
```

Open API docs at `http://127.0.0.1:8000/docs`.

## Demo Flow For Recording

1. Show `GET /demo/posts` to display filtered high-impact simulated posts.
2. Run `POST /demo/seed` to queue the full demo pipeline.
3. Open `data/mock_feishu/records.jsonl` to show Base-style row creation and writeback.
4. Run `POST /demo/analyze` with one post to show live JSON output.
5. Explain that Feishu Dashboard charts consume `舆情定性分类`, `情绪强度`, and `置信度` fields.

## Feishu Base Fields

Input/intake fields:

```json
{
  "来源平台": "weibo",
  "原帖ID": "wb_001",
  "作者": "高速通勤车主",
  "原文": "小鹏G6冬天高速续航是不是虚标？...",
  "点赞数": 1820,
  "评论数": 386,
  "分享数": 74,
  "处理状态": "待分析"
}
```

Agent writeback fields:

```json
{
  "处理状态": "已分析",
  "车型": "G6",
  "核心主张": "小鹏G6冬天高速续航是不是虚标？...",
  "场景上下文": "续航与能耗场景",
  "情绪强度": 4,
  "舆情定性分类": "B. User Misunderstanding / 客观误解",
  "一句话总结": "weibo高热帖聚焦G6的续航与能耗场景，当前定性为...",
  "公关/社群安抚话术": "理解您的担心...",
  "置信度": 0.76,
  "证据来源": "XPENG Range And Energy FAQ: range-and-energy.md"
}
```

## Production Upgrade Path

- Replace `VOCAgent` deterministic methods with LangGraph nodes and real LLM calls.
- Replace `HybridRetriever` scoring with `bge-large-zh-v1.5` embeddings plus Chroma/FAISS and BM25.
- Complete `FeishuBaseClient._write_real` with Feishu tenant token and records PATCH/POST calls.
- Replace `DemoIntakeService` with platform-specific legal/authorized data providers or ArkClaw/OpenClaw webhooks.

## Hotboard Data Contract

The demo now treats upstream data as a hotboard batch, not isolated posts.

```json
{
  "batch_id": "demo_hotboard_20260518_153000",
  "keyword": "小鹏汽车",
  "collected_at": "2026-05-18T15:30:00+08:00",
  "platforms": ["weibo", "xiaohongshu", "douyin"],
  "source_policy": "hotboard + keyword_search + post_comments",
  "posts": [
    {
      "post_id": "dy_hot_003",
      "platform": "douyin",
      "source_type": "hotboard",
      "rank": 2,
      "title": "网传小鹏X9刹车失灵引争议",
      "text": "网传小鹏X9刹车失灵还隐瞒事故...",
      "keyword": "小鹏汽车",
      "metrics": {
        "likes": 2310,
        "comments": 612,
        "shares": 203,
        "views": 520000,
        "hot_score": 96.8
      },
      "comments": [
        {
          "comment_id": "dy_c_001",
          "text": "这种事要看官方调查，不能只看网传。",
          "likes": 410,
          "sentiment_hint": "neutral"
        }
      ]
    }
  ]
}
```

## Stable Report Contract

```json
{
  "batch_id": "demo_hotboard_20260518_153000",
  "total_posts": 5,
  "total_comments_sampled": 11,
  "top_platforms": {"weibo": 2, "xiaohongshu": 2, "douyin": 1},
  "category_distribution": [
    {"category": "B. User Misunderstanding / 客观误解", "count": 2, "ratio": 0.4},
    {"category": "C. Genuine Product Bug / 真实Bug", "count": 1, "ratio": 0.2}
  ],
  "one_sentence_summary": "今日小鹏汽车社区热议集中在续航、刹车/安全、车机/软件...",
  "community_trend": "讨论主要来自 weibo, xiaohongshu, douyin...",
  "risk_level": "high",
  "key_topics": ["续航", "刹车/安全", "车机/软件"],
  "top_cases": [],
  "recommended_actions": []
}
```

## Local Report Preview

Before connecting Feishu Base, run the local-only report flow:

```bash
python scripts/preview_report.py
```

The preview prints:

- `one_sentence_summary`: 一句话总结当前社区趋势
- `comment_sentiment_distribution`: 评论好/中/差评原始占比与加权占比
- `weighted_negative_pressure`: 差评 + 部分中评的综合舆情压力
- `positive_highlights`: 好评集中在哪些方面
- `neutral_concerns`: 中评集中在哪些方面
- `negative_pain_points`: 差评集中在哪些方面
- `recommended_actions`: 运营/公关下一步动作建议

Current weighting policy:

```text
positive = 0.8x
neutral  = 1.2x
negative = 2.2x
comment_like_boost = 1 + min(comment_likes, 500) / 500
post_heat_boost    = 1 + min(post_hot_score, 100) / 250
final_comment_weight = sentiment_weight * comment_like_boost * post_heat_boost
```

## Stable Report Harness

The stable report harness lives in `prompts/voc_report_harness.md` and enforces an 8-section output:

1. `【一句话结论】`
2. `【舆情概览】`
3. `【评论情绪结构】`
4. `【好评集中点】`
5. `【中评关注点】`
6. `【差评风险点】`
7. `【运营建议】`
8. `【对外沟通话术】`

Run local stable report generation:

```bash
python scripts/preview_stable_report.py
```

Outputs are saved to `data/reports/*-stable-report.json` and `data/reports/*-stable-report.md`.

Implementation files:

- `app/reports/renderer.py`: deterministic renderer for stable non-LLM output
- `prompts/voc_report_harness.md`: LLM-ready harness and guardrails
- `scripts/preview_stable_report.py`: local report preview + file export

## Local Dashboard

Run the local dashboard:

```bash
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/dashboard
```

Dashboard behavior:

- Uses local sample hotboard data only.
- Shows a sentiment pie chart for 好评 / 中评 / 差评.
- Shows executive summary, opinion overview, positive highlights, neutral concerns, negative pain points, actions, and response scripts.
- Internal scoring and ranking logic stays hidden from the report UI.
- No Feishu Base integration is required for this local flow.

### Platform Switching

The dashboard supports platform-level filtering:

```text
/dashboard/data?platform=all
/dashboard/data?platform=bilibili
/dashboard/data?platform=douyin
/dashboard/data?platform=weibo
/dashboard/data?platform=xiaohongshu
```

Current demo assumptions:

- `bilibili`: function depth, XNGP boundaries, OTA / software stability
- `douyin`: price, purchase value, household-space viral comments
- `weibo`: comprehensive public discussion, safety rumors, range debate
- `xiaohongshu`: appearance, interior, lifestyle experience, car-machine details

The UI exposes these as top-level tabs on `/dashboard`.
