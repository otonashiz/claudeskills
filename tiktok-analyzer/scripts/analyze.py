#!/Users/otonashic./.claude/skills/tiktok-analyzer/.venv/bin/python3
"""
TikTok 视频分析脚本
- 提取视频元数据（作者、播放量、点赞、评论、描述、Hashtag）
- 下载音频并用 Whisper 转录口播文案
- 输出 Markdown 报告

依赖: pip install yt-dlp faster-whisper
Whisper 模型缓存路径: ~/.cache/huggingface/hub/
"""

import sys
import os
import re
import tempfile
import time
import yt_dlp

# ============ 配置 ============
PROXY = "http://127.0.0.1:7897"
OUTPUT_DIR = os.getcwd()
MAX_FILENAME_LEN = 50
WHISPER_MODEL = "medium"  # 可选: tiny, base, small, medium, large-v3-turbo
MAX_RETRIES = 3  # 最大重试次数
RETRY_DELAY = 5  # 重试延迟（秒）
# ==============================

# 自动设置代理环境变量
os.environ['http_proxy'] = PROXY
os.environ['https_proxy'] = PROXY
os.environ['all_proxy'] = PROXY

# 会触发重试的错误关键字
RETRYABLE_ERRORS = ("10231", "not available", "403", "timeout", "timed out", "Connection")


def sanitize_filename(name: str) -> str:
    """移除文件名中的非法字符"""
    name = re.sub(r'[\\/:*?"<>|\n\r]', '', name)
    name = name.strip('. ')
    return name if name else "untitled"


def extract_metadata(url: str) -> dict:
    """用 yt-dlp 提取视频元数据（不下载）"""
    opts = {
        "proxy": PROXY,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "cookiesfrombrowser": ("chrome",),
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return info


def download_audio(url: str, output_path: str) -> str:
    """下载音频文件（wav 格式），返回文件路径"""
    opts = {
        "proxy": PROXY,
        "quiet": True,
        "no_warnings": True,
        "format": "bestaudio/best",
        "extract_audio": True,
        "outtmpl": output_path,
        "cookiesfrombrowser": ("chrome",),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "wav",
            "preferredquality": "0",
        }],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    return output_path + ".wav"


def transcribe_audio(audio_path: str) -> str:
    """用 faster-whisper 转录音频，返回完整文本"""
    from faster_whisper import WhisperModel

    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(audio_path, language="en")
    text = "".join(segment.text for segment in segments)
    return text.strip()


def extract_metadata_and_download_audio(url: str, output_path: str) -> tuple[dict, str]:
    """用单个 YoutubeDL 实例提取元数据并下载音频，避免重复触发 JS Challenge"""
    opts = {
        "proxy": PROXY,
        "quiet": True,
        "no_warnings": True,
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "cookiesfrombrowser": ("chrome",),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "wav",
            "preferredquality": "0",
        }],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    return info, output_path + ".wav"


def extract_hashtags(description: str) -> list[str]:
    """从描述中提取 hashtag"""
    return re.findall(r'#[\w\u4e00-\u9fff]+', description or "")


def format_number(n) -> str:
    """格式化数字，None 时返回 N/A"""
    if n is None:
        return "N/A"
    if n >= 10000:
        return f"{n:,}"
    return str(n)


def build_markdown(info: dict, transcript: str) -> str:
    """生成 Markdown 报告"""
    author = info.get("uploader") or info.get("creator") or "未知"
    uploader_id = info.get("uploader_id") or ""
    description = info.get("description") or ""
    hashtags = extract_hashtags(description)

    # 优先显示 @author 格式，如果 uploader_id 是纯数字则不显示
    if uploader_id and not uploader_id.isdigit():
        author_display = f"@{uploader_id}"
    else:
        author_display = f"@{author}" if author != "未知" else author

    # 格式化时长和发布时间
    duration = info.get("duration")
    duration_str = f"{int(duration // 60)}:{int(duration % 60):02d}" if duration else "N/A"

    upload_date = info.get("upload_date") or info.get("timestamp")
    if upload_date and isinstance(upload_date, str) and len(upload_date) == 8:
        upload_date_str = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}"
    else:
        upload_date_str = "N/A"

    lines = [
        "# TikTok 视频分析",
        "",
        "## 基本信息",
        f"- 作者: {author_display}",
        f"- 发布时间: {upload_date_str}",
        f"- 视频时长: {duration_str}",
        f"- 播放量: {format_number(info.get('view_count'))}",
        f"- 点赞数: {format_number(info.get('like_count'))}",
        f"- 评论数: {format_number(info.get('comment_count'))}",
        f"- 转发数: {format_number(info.get('repost_count'))}",
        f"- 视频链接: {info.get('webpage_url', 'N/A')}",
        "",
        "## 视频描述",
        description or "（无描述）",
        "",
    ]

    if hashtags:
        lines += ["## Hashtags", " ".join(hashtags), ""]

    lines += [
        "## 口播文案（语音转录）",
        transcript or "（无语音内容）",
        "",
    ]

    return "\n".join(lines)


def generate_filename(info: dict) -> str:
    """生成输出文件名: tiktok.作者名.视频描述.md"""
    description = info.get("description") or "untitled"
    author = info.get("uploader") or info.get("creator") or "unknown"

    author_clean = sanitize_filename(author)
    desc_clean = sanitize_filename(description.split('\n')[0])

    if len(desc_clean) > MAX_FILENAME_LEN:
        desc_clean = desc_clean[:MAX_FILENAME_LEN]

    return f"tiktok.{author_clean}.{desc_clean}.md"


def main():
    if len(sys.argv) < 2:
        print("用法: python3 analyze.py <tiktok_url>")
        sys.exit(1)

    url = sys.argv[1]
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            # 1. 提取元数据并下载音频（单实例，只触发一次 JS Challenge）
            print(f"\n📋 正在提取元数据并下载音频...（尝试 {attempt}/{MAX_RETRIES}）")
            tmp_dir = tempfile.mkdtemp()
            tmp_audio_base = os.path.join(tmp_dir, "audio")
            info, audio_path = extract_metadata_and_download_audio(url, tmp_audio_base)
            print(f"   作者: {info.get('uploader', '未知')}")
            print(f"   描述: {(info.get('description') or '')[:80]}...")
            print(f"   音频已下载: {audio_path}")

            # 3. 转录
            print("🗣️  正在转录口播文案（首次运行需下载模型，约 769MB）...")
            transcript = transcribe_audio(audio_path)
            print(f"   转录完成，共 {len(transcript)} 字")

            # 4. 清理临时音频文件
            try:
                os.remove(audio_path)
                os.rmdir(tmp_dir)
            except OSError:
                pass

            # 5. 生成 Markdown
            markdown = build_markdown(info, transcript)
            filename = generate_filename(info)
            output_path = os.path.join(OUTPUT_DIR, filename)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(markdown)

            print(f"\n✅ 分析完成！报告已保存到: {output_path}")
            print("---")
            print(markdown)
            break  # 成功则退出重试循环

        except yt_dlp.utils.DownloadError as e:
            error_msg = str(e)
            if any(kw in error_msg for kw in RETRYABLE_ERRORS):
                if attempt < MAX_RETRIES:
                    wait_time = RETRY_DELAY * attempt
                    print(f"\n⚠️  遇到网络问题，等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"\n❌ 下载失败（已重试 {MAX_RETRIES} 次）: {error_msg}")
                    print("可能的原因:")
                    print("  - 视频链接无效或已被删除")
                    print("  - TikTok 反爬限制或地区限制")
                    print("  - 请稍后再试或更换视频")
                    sys.exit(1)
            else:
                print(f"\n❌ 下载失败: {error_msg}")
                sys.exit(1)

        except Exception as e:
            print(f"\n❌ 发生错误: {str(e)}")
            print("请检查:")
            print("  - 链接格式是否正确")
            print("  - 依赖是否已安装 (yt-dlp, faster-whisper)")
            print("  - 代理端口 7897 是否正常运行")
            sys.exit(1)


if __name__ == "__main__":
    main()
