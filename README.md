# YouTube 视频摘要工具

一个命令行工具，自动获取 YouTube 博主的最新视频，下载字幕，并使用 **Minimax 2.5** 大模型生成中文摘要报告。

---

## 功能特性

- 🎬 **获取视频**：支持手动指定频道 ID 或通过 OAuth 自动获取订阅列表
- ⏱️ **时间段筛选**：支持 24 小时、3 天、一周
- 📝 **字幕下载**：优先手动字幕，自动回退到自动生成字幕
- 🤖 **AI 摘要**：使用 Minimax 2.5 生成简洁中文摘要
- 📄 **Markdown 报告**：结果保存至 `output/` 目录
- ⚡ **并发处理**：多线程加速字幕下载和摘要生成

---

## 项目结构

```
youtube-summarizer/
├── .env                    # API 密钥（不提交到版本控制）
├── .env.example            # 密钥模板
├── client_secrets.json     # OAuth 2.0 凭据（使用订阅功能时需要）
├── config.py               # 配置加载
├── main.py                 # 主入口
├── youtube_client.py       # YouTube Data API v3 封装
├── subtitle_downloader.py  # 字幕下载
├── summarizer.py           # Minimax 摘要
├── utils.py                # 时间处理、报告保存
├── requirements.txt        # 依赖列表
└── output/                 # 生成的报告（自动创建）
```

---

## 快速开始

### 1. 安装依赖

```bash
cd youtube-summarizer
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置 API 密钥

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
YOUTUBE_API_KEY=你的_YouTube_API_Key
MINIMAX_API_KEY=你的_Minimax_API_Key
MINIMAX_GROUP_ID=你的_Group_ID   # 可选
```

#### 获取 YouTube API Key
1. 访问 [Google Cloud Console](https://console.developers.google.com/)
2. 创建项目 → 启用 **YouTube Data API v3**
3. 凭据 → 创建 API 密钥

#### 获取 Minimax API Key
1. 访问 [Minimax 开放平台](https://www.minimax.chat/)
2. 注册并创建 API Key

### 3. 运行

#### 方式 A：手动指定频道 ID（推荐，无需 OAuth）

```bash
# 获取最近 3 天的视频（默认）
python main.py --channels UCxxxxxx UCyyyyyy

# 获取最近 24 小时的视频
python main.py --period 24h --channels UCxxxxxx

# 获取最近一周的视频，详细日志
python main.py --period week --channels UCxxxxxx -v
```

> 频道 ID 获取方式：打开 YouTube 频道页 → 查看页面源码搜索 `channelId`，或访问 `https://www.youtube.com/@频道名/about` 后在地址栏查看。

#### 方式 B：自动获取订阅列表（需要 OAuth）

1. 在 Google Cloud Console 创建 **OAuth 2.0 客户端 ID**（桌面应用类型）
2. 下载 JSON 文件，重命名为 `client_secrets.json` 并放在项目根目录
3. 运行（首次运行会打开浏览器授权）：

```bash
python main.py --period 3d
```

---

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--period {24h,3d,week}` | 时间段筛选 | `3d` |
| `--channels CHANNEL_ID ...` | 频道 ID 列表（空格分隔） | 无（使用 OAuth） |
| `--workers N` | 并发线程数 | `4` |
| `-v, --verbose` | 详细日志输出 | 关闭 |

---

## 输出示例

```
============================================================
  YouTube 视频摘要工具  |  Powered by Minimax AI
============================================================

📡 正在获取视频列表（时间段: 3d）…
✅ 共找到 5 个视频，开始处理…

[1/5] 处理中: Python 教程 - 异步编程详解
         ✅ 字幕已获取（12345 字符）
         📝 摘要预览: 本视频深入讲解了 Python 异步编程的核心概念…

[2/5] 处理中: AI 最新进展 2025
         ⚠️  无字幕，跳过摘要。
...

📄 正在生成报告…
✅ 完成！报告已保存至: output/summary_3d_20250325_162500.md
```

生成的 Markdown 报告示例见 `output/` 目录。

---

## 注意事项

- **YouTube API 配额**：每日上限 10,000 单位，`search.list` 每次消耗 100 单位，请合理规划使用。
- **Minimax API 费用**：按 token 计费，每次摘要约消耗 1,000-2,000 tokens，请关注账单。
- **字幕截断**：超过 30,000 字符的字幕会被截断后发送给模型（可在 `config.py` 中调整 `MAX_TRANSCRIPT_CHARS`）。
- **日志文件**：运行日志保存在 `logs/run.log`。

---

## 自定义配置

在 `config.py` 中可调整以下参数：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `MINIMAX_MODEL` | 使用的模型 | `abab6.5s-chat` |
| `MAX_TRANSCRIPT_CHARS` | 字幕截断字符数 | `30000` |
| `SUMMARY_MAX_TOKENS` | 摘要最大 token 数 | `800` |
| `SUMMARY_TEMPERATURE` | 生成温度 | `0.7` |
| `MAX_WORKERS` | 并发线程数 | `4` |

---

## 依赖说明

| 包 | 用途 |
|----|------|
| `google-api-python-client` | YouTube Data API v3 |
| `google-auth-oauthlib` | OAuth 2.0 授权 |
| `youtube-transcript-api` | 字幕下载 |
| `python-dotenv` | 环境变量加载 |
| `requests` | HTTP 请求（Minimax API） |
