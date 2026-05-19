# XPENG VOC Intelligent Sentinel

小鹏汽车 VOC（Voice of Customer）智能舆情哨兵：面向汽车品牌公关、社群运营和产品运营团队的轻量级 AI 舆情监控 Demo。

系统可以从微博、抖音、Bilibili、小红书等平台采集与“小鹏汽车”相关的热帖和评论，自动完成评论相关性过滤、情绪结构分析、趋势总结、风险点归纳和运营回复话术生成，并通过本地 Dashboard 展示。

## 作品解决的问题

传统汽车品牌舆情巡检通常需要人工打开多个平台，搜索关键词，筛选热帖，复制高赞评论，再手动判断好评、中评和差评。这个过程重复、耗时且容易遗漏高热负面评论。

本项目把这条链路自动化：

1. 一键刷新当前舆论。
2. 自动采集多平台“小鹏汽车”相关热帖和评论。
3. 过滤与小鹏无关、跑题或只讨论竞品的评论。
4. 自动生成情绪饼图、趋势摘要、好评集中点、中评关注点、差评风险点。
5. 给出公关/社群运营可直接参考的安抚话术和处理建议。

## 功能亮点

- **多平台采集**：支持微博、抖音、Bilibili、小红书。
- **真实采样链路**：接入 `MediaCrawler`，支持从平台搜索关键词并抓取帖子评论。
- **刷新不清空旧报告**：点击“刷新当前舆论”后，旧报告保持可见；新数据完整采集完成后再替换展示。
- **评论相关性过滤**：优先保留小鹏、XPENG、G6/G9/P7/X9/MONA/M03 等相关评论；过滤明显跑题或单独讨论竞品的评论。
- **稳定报告 Harness**：输出固定结构的趋势报告，方便录屏、提交和后续接入飞书多维表格。
- **本地可视化 Dashboard**：包含平台切换、进度条、情绪饼图、趋势摘要和运营建议。

## 项目结构

```text
app/
  api/                 FastAPI 路由与 Dashboard 数据接口
  agents/              VOC 分析 Agent 与趋势报告逻辑
  core/                配置与依赖注入
  integrations/        飞书 Base 适配器边界
  models/              Pydantic 数据结构
  rag/                 本地知识库检索边界
  reports/             稳定报告渲染器
  scheduler/           定时采集示例
  services/            数据导入、MediaCrawler 刷新、分析流水线
  static/              本地 Dashboard 前端
data/
  knowledge_base/      本地知识库示例
  samples/             模拟样例数据
prompts/               稳定报告 Harness
tests/                 回归测试
MediaCrawler/          社媒采集工具，作为 Git submodule 引入
```

## 快速启动

完整操作说明见：[`docs/操作文档.md`](docs/操作文档.md)

### 1. 克隆仓库

```bash
git clone --recurse-submodules https://github.com/2810029110/xpeng-voc-sentinel.git
cd xpeng-voc-sentinel
```

如果已经普通克隆，可以补拉 submodule：

```bash
git submodule update --init --recursive
```

### 2. 安装主项目依赖

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[test]
```

### 3. 启动 Dashboard

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

浏览器打开：

```text
http://127.0.0.1:8000/dashboard
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

## 真实爬取前的重要提示：需要扫码登录

本项目使用 `MediaCrawler` 执行真实社媒采集。由于微博、抖音、Bilibili、小红书等平台通常需要登录态，点击 Dashboard 的“刷新当前舆论”后，爬虫可能会打开浏览器或显示二维码登录流程。

请注意：

- 首次真实采集通常需要扫码登录对应平台账号。
- 如果进度条停在某个平台，例如“正在采集 douyin 最新舆论”，通常是在等待扫码、验证或平台登录态。
- 扫码完成后，爬虫会继续执行，采集完成后 Dashboard 会自动刷新报告。
- 采集过程中旧报告不会消失；只有新数据完整采集成功后，才会替换当前展示。
- 本项目仅用于学习、比赛 Demo 和公开信息监测验证，请遵守目标平台规则和相关法律法规，不要用于大规模或违规采集。

## MediaCrawler 配置说明

`MediaCrawler` 作为 submodule 引入。本项目需要对其做少量比赛 Demo 配置，例如关键词、小规模采集数量、按热度排序等。相关改动已保存为补丁：

```text
MediaCrawler-local-xpeng.patch
```

如需在全新克隆环境中复现本地爬虫配置，可执行：

```bash
cd MediaCrawler
git apply ..\MediaCrawler-local-xpeng.patch
uv sync
```

如果 `uv sync` 后缺少浏览器依赖，可按 MediaCrawler 文档安装 Playwright/浏览器依赖。

## Dashboard 使用方式

启动服务后进入：

```text
http://127.0.0.1:8000/dashboard
```

页面支持：

- 平台切换：全部平台 / Bilibili / 抖音 / 微博 / 小红书
- 一键刷新当前舆论
- 刷新进度条
- 当前热帖数量
- 代表评论数量
- 评论情绪饼图
- 一句话趋势
- 好评集中点 / 中评关注点 / 差评风险点
- 运营建议与对外沟通话术

## 数据接口

```text
GET  /dashboard/data?platform=all
GET  /dashboard/data?platform=bilibili
GET  /dashboard/data?platform=douyin
GET  /dashboard/data?platform=weibo
GET  /dashboard/data?platform=xiaohongshu
POST /mediacrawler/refresh
GET  /mediacrawler/refresh/status
POST /mediacrawler/ensure-data
```

## 本地测试

```bash
pytest -q
```

当前测试覆盖：

- Dashboard 路由可用性
- 稳定报告不暴露内部加权算法和风险等级措辞
- MediaCrawler 四平台数据归一化
- 评论与帖子关联
- 评论相关性过滤
- 刷新采集接口和暂存替换逻辑

## 参赛演示建议

建议录制顺序：

1. 打开 Dashboard，展示当前已经生成的舆情报告。
2. 切换不同平台，说明不同平台关注点不同。
3. 点击“刷新当前舆论”，展示进度条。
4. 如出现扫码，说明真实采集需要平台登录态。
5. 采集完成后展示新报告自动刷新。
6. 展示好评、中评、差评三列中的原文评论和运营建议。

## 后续升级方向

- 接入真实 LLM 与 LangGraph，把当前确定性分析节点升级为多节点 Agent。
- 接入 `bge-large-zh-v1.5`、FAISS/Chroma 与 BM25，增强官方资料 RAG 校验。
- 接入飞书多维表格 Webhook，把 Dashboard 和飞书 Base 打通。
- 增加账号池、增量采集、去重和定时任务。
- 增加更严格的评论相关性模型和谣言核验工作流。
