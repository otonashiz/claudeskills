---
name: tiktok-analyzer
description: >
  解析 TikTok 视频链接，提取视频元数据（作者昵称、播放量、点赞数、评论数、描述、Hashtag）并转录口播文案（语音转文字），
  输出为结构化 Markdown 文件。仅在用户明确调用此 skill 时触发（例如使用 /tiktok-analyzer 命令或明确要求分析 TikTok 视频）。
---

# TikTok 视频分析器

当用户发送一个 TikTok 视频链接时，调用脚本完成以下工作：

1. 提取视频元数据（作者、播放量、点赞、评论、描述、Hashtag）
2. 下载音频并转录口播文案
3. 生成 Markdown 报告并保存

## 使用方式

用户发送 TikTok 链接后，执行以下命令：

```bash
/Users/otonashic./.claude/skills/tiktok-analyzer/.venv/bin/python3 /Users/otonashic./.claude/skills/tiktok-analyzer/scripts/analyze.py "<tiktok_url>"
```

脚本会自动完成所有步骤，输出 Markdown 文件到**当前工作目录**。

## 环境

Skill 使用独立 Python 虚拟环境（Python 3.13），位于 `/Users/otonashic./.claude/skills/tiktok-analyzer/.venv/`。

依赖已预装，如需重装：

```bash
/Users/otonashic./.claude/skills/tiktok-analyzer/.venv/bin/pip install yt-dlp faster-whisper curl-cffi
```

**重要**：`curl-cffi` 用于浏览器模拟，绕过 TikTok 反爬虫限制。

## Whisper 模型说明

- **当前使用**：`medium` 模型（约 769MB）
- **可选模型**：`tiny`, `base`, `small`, `medium`, `large-v3-turbo`（已下载）
- 模型缓存位置：`~/.cache/huggingface/hub/`
- 首次使用会自动下载，下载后不会重复下载

**切换模型**：编辑脚本中的 `WHISPER_MODEL` 变量即可
- `medium`：速度快，适合英文，准确度高（当前使用）
- `large-v3-turbo`：多语言支持更好，准确度更高，体积更大（1.5GB，已下载可用）

## 代理配置

脚本内置代理 `http://127.0.0.1:7897`，如需修改请编辑脚本中的 `PROXY` 变量。

## 输出格式

Markdown 文件保存在**当前工作目录**，文件名格式为 `tiktok.作者名.视频描述.md`（描述超过 50 字符会截断）。

## 注意事项

- 所有文件均在 `~/.claude/skills/tiktok-analyzer/` 下，不依赖任何外部项目文件夹
- 临时音频文件在转录完成后会自动删除，不会占用磁盘空间
- 如遇网络问题，请确认代理端口 7897 是否正常运行
