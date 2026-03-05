# TikTok Analyzer — Devlog

## 项目概述

一个 Claude Code Skill，用于分析 TikTok 视频内容。用户通过 `/tiktok-analyzer <url>` 命令触发，脚本自动完成元数据提取、音频下载、语音转录，最终输出结构化 Markdown 报告到当前工作目录。

**使用场景**：内容创作者研究竞品视频，快速获取播放/点赞数据和完整口播文案，用于选题参考和文案分析。

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 运行环境 | Python 3.13，独立 venv | 位于 `.venv/`，不依赖系统 Python |
| 视频获取 | yt-dlp | 提取元数据 + 下载音频，借用 Chrome Cookie 绕过反爬 |
| 音频格式 | FFmpeg（WAV） | yt-dlp postprocessor 自动转换，Whisper 直接读取 |
| 语音转录 | faster-whisper（medium 模型） | 本地 CPU 推理，int8 量化，无需联网 |
| 代理 | http://127.0.0.1:7897 | 全局代理，通过环境变量注入 |
| 输出格式 | Markdown | 含基本信息、描述、Hashtag、口播文案四个区块 |

**Whisper 可选模型**（均已下载至 `~/.cache/huggingface/hub/`）：
- `medium`：当前使用，速度快，英文准确率高
- `large-v3-turbo`：多语言更好，体积约 1.5GB

---

## 技术方案

```
用户输入 URL
    │
    ▼
yt-dlp（单实例）
    ├── 读取 Chrome Cookie → 通过 TikTok 认证
    ├── 提取视频元数据（info dict）
    └── 下载最佳音质音频 → FFmpeg 转 WAV → 临时目录
    │
    ▼
faster-whisper
    └── 本地转录 → 纯文本口播文案
    │
    ▼
build_markdown()
    └── 组装 Markdown 报告 → 写入当前工作目录
        文件名格式：tiktok.{作者}.{描述前50字}.md
```

**关键设计决策**：
- 元数据提取与音频下载合并为单个 YoutubeDL 实例，避免重复触发 JS Challenge（v1.1 修复）
- 转录完成后立即删除临时音频文件，不占用磁盘
- 失败重试最多 3 次，指数退避（5s / 10s / 15s）

---

## v1.0 初始版本

**脚本**: `scripts/analyze.py`

初始实现，分两步完成分析：
1. `extract_metadata(url)` — 独立 YoutubeDL 实例，`skip_download=True`，提取元数据
2. `download_audio(url, path)` — 独立 YoutubeDL 实例，下载音频（`bestaudio/best`）并通过 FFmpeg 转为 WAV
3. Whisper `medium` 模型转录
4. 输出 Markdown 报告

---

## v1.1 修复音频下载 403 问题

**问题根因**：TikTok 自 2026 年初起强制要求 JS Challenge 验证才能访问视频页面。脚本使用两个独立的 `YoutubeDL` 实例，每次实例化都会重新触发 JS Challenge 解析。TikTok 对同一 IP 短时间内的重复 Challenge 请求做了速率限制，导致第二个实例（音频下载）必然 403。

CLI 不受影响，因为整个流程只用一个进程/session，只触发一次 Challenge。

**修复方案**：新增 `extract_metadata_and_download_audio(url, output_path)` 函数，将元数据提取与音频下载合并为单个 `YoutubeDL` 实例完成，调用 `extract_info(url, download=True)` 同时返回 info dict 并下载音频。`main()` 中改为调用此合并函数，原 `extract_metadata` 和 `download_audio` 函数保留未删除。

**验证**：三条视频链接均一次成功，无 403 重试。

---

## 待办：批量处理功能

### 当前反爬机制分析

当前成功率高的根本原因在于以下三个机制的组合：

1. **借用 Chrome Cookie（核心）**：`cookiesfrombrowser: ("chrome",)` 让 yt-dlp 直接读取本地 Chrome 中存储的 TikTok 登录态 Cookie，TikTok 服务器视其为正常已登录用户请求，而非爬虫。

2. **单实例合并请求**：元数据提取与音频下载共用同一 `YoutubeDL` 实例（v1.1 修复），只触发一次 JS Challenge，减少被检测的暴露面。

3. **本地代理出口**：通过 `http://127.0.0.1:7897` 代理，避免裸 IP 直连 TikTok 被关联到高频行为。

### 批量处理的风险

实现批量功能前需评估以下风险：

**风险一：账号 Cookie 触发风控**
TikTok 后台能检测同一账号短时间内大量视频请求，频率远超正常浏览行为时，轻则触发验证码（Cookie 失效），重则账号受限。

**风险二：代理 IP 被封**
大量请求集中走同一代理出口 IP，TikTok 可能封禁该 IP，导致后续请求全部 403。

**风险等级参考：**
- 批量 10 个以内 + 间隔数秒：风险很低
- 批量几十到上百个 + 快速连发：风险明显上升
- 无间隔高频请求：Cookie 极有可能失效

**建议实现方向：**
- 每个视频之间加随机等待（10-30 秒），是最有效的降风险手段
- 接受一个 URL 列表文件作为输入，逐个顺序处理
- 失败时跳过并记录，而不是中断整个批次
