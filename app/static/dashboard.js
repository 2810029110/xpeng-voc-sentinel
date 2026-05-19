let sentimentChart;
let selectedPlatform = 'all';
let refreshPollTimer;

const colors = {
  好评: '#22c55e',
  中评: '#f59e0b',
  差评: '#ef4444',
  未知: '#94a3b8'
};

const platformLabels = {
  all: '全部平台',
  bilibili: 'Bilibili',
  douyin: '抖音',
  weibo: '微博',
  xiaohongshu: '小红书'
};

function bullet(text) {
  const div = document.createElement('div');
  div.className = 'bullet';
  const parts = String(text).split('｜');
  if (parts.length >= 4) {
    const [topic, rank, likes, rest] = parts;
    div.innerHTML = `<div class="meta-row"><span>${topic}</span><span>${rank}</span><span>${likes}</span></div><div class="quote-row">${rest}</div>`;
  } else {
    div.textContent = text;
  }
  return div;
}

function fillList(id, items) {
  const node = document.getElementById(id);
  node.innerHTML = '';
  (items && items.length ? items : ['暂无明显聚类，建议继续观察。']).forEach(item => node.appendChild(bullet(item)));
}

function renderPlatformTabs(platforms) {
  const tabs = document.getElementById('platformTabs');
  tabs.innerHTML = '';
  platforms.forEach(platform => {
    const btn = document.createElement('button');
    btn.className = `platform-tab${platform === selectedPlatform ? ' active' : ''}`;
    btn.textContent = platformLabels[platform] || platform;
    btn.addEventListener('click', () => {
      selectedPlatform = platform;
      loadDashboard();
    });
    tabs.appendChild(btn);
  });
}

function renderPie(items) {
  const ctx = document.getElementById('sentimentChart');
  const labels = items.map(item => item.label);
  const values = items.map(item => item.value);
  const backgroundColor = labels.map(label => colors[label] || '#94a3b8');

  if (sentimentChart) sentimentChart.destroy();
  sentimentChart = new Chart(ctx, {
    type: 'doughnut',
    data: { labels, datasets: [{ data: values, backgroundColor, borderColor: '#0b1220', borderWidth: 5, hoverOffset: 10 }] },
    options: {
      responsive: true,
      cutout: '66%',
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: ctx => `${ctx.label}: ${ctx.raw} 条` } } }
    }
  });

  const legend = document.getElementById('sentimentLegend');
  legend.innerHTML = '';
  items.forEach(item => {
    const el = document.createElement('span');
    el.className = 'legend-item';
    el.innerHTML = `<span class="legend-dot" style="background:${colors[item.label] || '#94a3b8'}"></span>${item.label} ${Math.round(item.ratio * 100)}%`;
    legend.appendChild(el);
  });
}

function renderScripts(scripts) {
  const node = document.getElementById('scripts');
  node.innerHTML = '';
  const rows = [
    ['安全/事实澄清', scripts.safety_or_rumor],
    ['产品体验跟进', scripts.product_followup],
    ['正向互动', scripts.positive_engagement]
  ];
  rows.forEach(([title, text]) => {
    const div = document.createElement('div');
    div.className = 'script';
    div.innerHTML = `<strong>${title}</strong><br>${text}`;
    node.appendChild(div);
  });
}

async function loadDashboard() {
  const button = document.getElementById('refreshBtn');
  button.disabled = true;
  button.textContent = '生成中...';
  try {
    const res = await fetch(`/dashboard/data?source=mediacrawler&limit=10&platform=${encodeURIComponent(selectedPlatform)}`);
    const data = await res.json();
    const stable = data.stable_report;
    const trend = data.trend_report;

    renderPlatformTabs(data.available_platforms || Object.keys(platformLabels));
    document.getElementById('postCount').textContent = trend.total_posts;
    document.getElementById('commentCount').textContent = trend.total_comments_sampled;
    document.getElementById('topicCount').textContent = trend.key_topics.length;
    document.getElementById('topConcern').textContent = (trend.negative_pain_points[0] || {}).topic || '观察中';
    document.getElementById('headline').textContent = stable.headline;

    fillList('overview', stable.overview);
    fillList('positiveList', stable.positive_highlights);
    fillList('neutralList', stable.neutral_concerns);
    fillList('negativeList', stable.negative_risks);
    fillList('actions', stable.operation_actions);
    renderScripts(stable.response_scripts);
    renderPie(data.charts.sentiment_pie);
  } finally {
    button.disabled = false;
    button.textContent = '刷新当前舆论';
  }
}

function setProgressVisible(visible) {
  document.getElementById('crawlProgress').classList.toggle('hidden', !visible);
}

function updateProgress(job) {
  const progress = Math.max(0, Math.min(100, job.progress || 0));
  document.getElementById('progressText').textContent = job.message || '正在刷新';
  document.getElementById('progressValue').textContent = `${progress}%`;
  document.getElementById('progressBar').style.width = `${progress}%`;
}

async function pollRefreshStatus() {
  const res = await fetch('/mediacrawler/refresh/status');
  const job = await res.json();
  updateProgress(job);
  if (job.status === 'completed') {
    clearInterval(refreshPollTimer);
    refreshPollTimer = undefined;
    await loadDashboard();
    setTimeout(() => setProgressVisible(false), 900);
  }
  if (job.status === 'failed') {
    clearInterval(refreshPollTimer);
    refreshPollTimer = undefined;
    document.getElementById('refreshBtn').disabled = false;
    document.getElementById('refreshBtn').textContent = '重新刷新';
    await loadDashboard();
  }
}

async function startCrawlerRefresh() {
  const button = document.getElementById('refreshBtn');
  button.disabled = true;
  button.textContent = '采集中...';
  setProgressVisible(true);
  updateProgress({ progress: 1, message: '正在采集新数据，当前报告保持可见' });
  const res = await fetch('/mediacrawler/refresh', { method: 'POST' });
  const job = await res.json();
  updateProgress(job);
  clearInterval(refreshPollTimer);
  refreshPollTimer = setInterval(pollRefreshStatus, 1500);
  await pollRefreshStatus();
}

async function bootstrapDashboard() {
  const res = await fetch('/mediacrawler/ensure-data', { method: 'POST' });
  const job = await res.json();
  if (job.status === 'running') {
    setProgressVisible(true);
    updateProgress(job);
    refreshPollTimer = setInterval(pollRefreshStatus, 1500);
  } else {
    await loadDashboard();
  }
}

document.getElementById('refreshBtn').addEventListener('click', startCrawlerRefresh);
bootstrapDashboard();
