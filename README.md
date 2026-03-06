# Video Downloader (yt-dlp)

## 架构拆分

项目现在分成两套独立架构：

1. Web 服务架构（运行下载服务）
- 代码目录：`apps/web_service/`
- 服务入口：`apps/web_service/server.py`
- 前端页面：`apps/web_service/web_ui.html`
- 兼容入口：`web_ui.py`（仍可直接执行）

2. Skill 架构（给 OpenClaw/Codex 作为技能包）
- 代码目录：`skills/openclaw-video-downloader/`
- Skill 定义：`skills/openclaw-video-downloader/SKILL.md`
- Skill 脚本：`skills/openclaw-video-downloader/scripts/`
- 打包产物：`dist/openclaw-video-downloader-skill.zip`

## 安装

```powershell
python -m pip install -U yt-dlp
winget install --id yt-dlp.FFmpeg -e
ffmpeg -version
```

## Web 服务使用

启动：

```powershell
python .\web_ui.py
```

打开浏览器：

```text
http://127.0.0.1:8000
```

可选参数：

```powershell
python .\web_ui.py --host 127.0.0.1 --port 8000
```

## CLI 使用

```powershell
python .\download_videos.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

AI 模式：

```powershell
python .\download_videos.py "https://www.youtube.com/watch?v=VIDEO_ID" --mode ai
```

长视频稳态模板：

```powershell
python .\download_videos.py "https://www.youtube.com/watch?v=VIDEO_ID" --overwrite-if-better --impersonate chrome-136 --sleep-requests 1.5 --sleep-subtitles 2 --retries 15 --retry-sleep "http:exp=1:30"
```

## OpenClaw Skill 使用

已生成技能包：

```text
dist/openclaw-video-downloader-skill.zip
```

你可以：
- 直接导入 zip 到 OpenClaw 的 skill 管理界面（如果你的版本支持 zip 导入）
- 或手动解压 `openclaw-video-downloader/` 到 OpenClaw 的 skills 目录

Skill 内部脚本：

```text
skills/openclaw-video-downloader/scripts/run_download.py
skills/openclaw-video-downloader/scripts/run_web_ui.py
```

示例：

```powershell
python .\skills\openclaw-video-downloader\scripts\run_download.py "https://www.youtube.com/watch?v=VIDEO_ID"
python .\skills\openclaw-video-downloader\scripts\run_web_ui.py --host 127.0.0.1 --port 8000
```

如果 skill 不在本仓库路径下运行，设置：

```powershell
$env:VIDEO_DOWNLOADER_ROOT="F:\BaiduSyncdisk\xjtu\AIM3\try\0217youtube"
```

## 默认策略（保留）

- 默认字幕语言：`en-US,en,en-orig`（避免海量字幕请求触发 429）
- 默认单视频模式：`--no-playlist`（有 `list=...` 也只下当前视频）
- 只有显式传入 `--playlist` 才下载整个播放列表

## 合规

请仅下载你有权限获取的内容，并遵守平台条款与当地法律。
