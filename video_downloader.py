#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用视频 / 音乐下载器：输入网址和保存目录，自动把媒体保存到该目录下。

零第三方依赖即可运行（只用 Python 标准库）：
  - 视频直链：.mp4 / .webm / .mov / .mkv / .flv 等，或 Content-Type 为 video/*
  - 音频直链：.mp3 / .m4a / .flac / .ogg / .opus / .wav / .aac 等，或 Content-Type 为 audio/*
  - HLS 播放列表：.m3u8，自动选最高码率、下载并合并分片

可选增强（装了会自动启用，没装也不影响基本功能）：
  pip install yt-dlp        # 支持 B站 / YouTube / 抖音 / 网易云 / QQ音乐 等平台网页地址
  pip install cryptography  # 纯 Python 模式解密 AES-128 加密的 m3u8
  ffmpeg 加入 PATH          # 合并 m3u8、从视频里抽取音轨、音频格式处理

平台识别：
  - 网易云、QQ音乐、B站、YouTube、抖音、喜马拉雅、蜻蜓FM、SoundCloud：
    自动交给 yt-dlp 解析，免费内容优先免登录直取，需登录时读取浏览器 Cookie
  - 酷狗、歌曲宝、酷我、咪咕：页面不公开音频直链（需签名 / 验证码 / 登录鉴权），
    识别后会直接给出从浏览器复制音频直链的操作指引，不绕过站点鉴权

用法：
  python video_downloader.py
  python video_downloader.py <视频网址> <保存目录>
  python video_downloader.py <视频网址> <保存目录> --audio        # 只取视频里的音频
  python video_downloader.py <音乐网址> <保存目录> --audio        # 直接下载音乐
  python video_downloader.py <视频网址> <保存目录> --filename 我的视频.mp4
  python video_downloader.py <视频网址> <保存目录> --cookies-from-browser edge
  python video_downloader.py <视频网址> <保存目录> --cookies cookies.txt --referer https://example.com/

平台网页默认取最高画质（最高码率视频 + 最佳音频）；加 --audio 则只取最佳音轨，
传入登录 cookie 后可下载 4K / 1080P 高码率等需要登录的档位。
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import argparse
import html as html_mod
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
VIDEO_EXTS = {".mp4", ".m4v", ".webm", ".mov", ".mkv", ".flv", ".avi", ".ts", ".wmv"}
AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav", ".wma"}
MEDIA_EXTS = VIDEO_EXTS | AUDIO_EXTS | {".m3u8"}
TIMEOUT = 30
MAX_HTML_BYTES = 2 * 1024 * 1024
# Windows 下静默启动 yt-dlp / ffmpeg，避免弹出一闪而过的控制台黑框
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


@dataclass
class RequestConfig:
    """一次下载任务共享的请求配置：Cookie / User-Agent / Referer。"""

    cookie: str | None = None
    user_agent: str = UA
    referer: str | None = None

    def headers(self, url: str, extra: dict | None = None) -> dict[str, str]:
        parsed = urllib.parse.urlparse(url)
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        ref = self.referer or f"{parsed.scheme}://{parsed.netloc}/"
        if ref and ref != "/":
            headers["Referer"] = ref
        if self.cookie:
            headers["Cookie"] = self.cookie
        if extra:
            headers.update(extra)
        return headers


def make_request(url: str, cfg: RequestConfig | None = None, extra: dict | None = None) -> urllib.request.Request:
    """构造带浏览器请求头的 Request，防盗链站点通常需要 Referer 与 Cookie。"""
    config = cfg or RequestConfig()
    return urllib.request.Request(url, headers=config.headers(url, extra))


def open_url(url: str, cfg: RequestConfig | None = None, extra: dict | None = None, timeout: int = TIMEOUT):
    """打开 URL 并返回响应对象。"""
    return urllib.request.urlopen(make_request(url, cfg, extra), timeout=timeout)


def load_cookie_header(cookie_file: str, url: str) -> str:
    """从 Netscape 格式 cookies.txt 里挑出匹配目标域名的 Cookie 请求头。"""
    host = urllib.parse.urlparse(url).hostname or ""
    parts: list[str] = []
    with Path(cookie_file).open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) < 7:
                continue
            domain, _, path, _, _, name, value = fields[:7]
            domain = domain.lstrip(".")
            if host == domain or host.endswith("." + domain):
                if path == "/" or urllib.parse.urlparse(url).path.startswith(path):
                    parts.append(f"{name}={value}")
    return "; ".join(parts)


def format_size(n: int | float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} GB"


def sanitize_filename(name: str, default: str = "video") -> str:
    """清理文件名中的非法字符，避免 Windows / macOS 保存失败。"""
    name = urllib.parse.unquote(name).strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if len(name) > 120:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: 120 - len(ext) - 1] + dot + ext) if dot else name[:120]
    return name or default


def guess_ext(content_type: str, url: str) -> str:
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if ext in MEDIA_EXTS:
        return ext
    ct = content_type.lower()
    if "mpegurl" in ct:
        return ".m3u8"
    mapping = {
        "video/mp4": ".mp4",
        "video/webm": ".webm",
        "video/quicktime": ".mov",
        "video/x-matroska": ".mkv",
        "video/x-flv": ".flv",
        "video/mp2t": ".ts",
        "video/x-msvideo": ".avi",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/mp4": ".m4a",
        "audio/x-m4a": ".m4a",
        "audio/aac": ".aac",
        "audio/flac": ".flac",
        "audio/x-flac": ".flac",
        "audio/ogg": ".ogg",
        "audio/opus": ".opus",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/webm": ".webm",
    }
    for key, value in mapping.items():
        if key in ct:
            return value
    return ".mp4"


def guess_audio_ext(content_type: str, url: str) -> str:
    """音频模式下推断保存后缀，默认 .m4a（视频抽音轨的常见无损容器）。"""
    ext = guess_ext(content_type, url)
    if ext in AUDIO_EXTS or ext == ".m3u8":
        return ext
    return ".m4a"


def name_from_headers(url: str, headers, content_type: str, kind: str = "video") -> str:
    """依次从 Content-Disposition、URL 路径推断文件名。"""
    cd = headers.get("Content-Disposition", "")
    m = re.search(r"filename\*\s*=\s*(?:UTF-8'')?([^;]+)", cd, re.I)
    if m:
        return sanitize_filename(m.group(1).strip('"'))
    m = re.search(r'filename\s*=\s*"?([^";]+)"?', cd, re.I)
    if m:
        return sanitize_filename(m.group(1))
    basename = Path(urllib.parse.urlparse(url).path).name
    if basename and Path(basename).suffix.lower() in MEDIA_EXTS:
        return sanitize_filename(basename)
    ext = guess_audio_ext(content_type, url) if kind == "audio" else guess_ext(content_type, url)
    return sanitize_filename(kind + ext)


class Progress:
    """简单的终端进度显示，节流刷新，不刷屏。"""

    def __init__(self, total: int | None):
        self.total = total
        self.done = 0
        self.last = 0.0

    def advance(self, chunk: int, force: bool = False) -> None:
        self.done += chunk
        now = time.monotonic()
        if not force and now - self.last < 0.2:
            return
        self.last = now
        if self.total and self.total > 0:
            pct = min(100.0, self.done / self.total * 100)
            print(f"\r  进度 {pct:5.1f}%  {format_size(self.done)} / {format_size(self.total)}", end="", flush=True)
        else:
            print(f"\r  已下载 {format_size(self.done)}", end="", flush=True)

    def finish(self) -> None:
        if self.total and self.total > 0:
            self.done = max(self.done, self.total)
        self.advance(0, force=True)
        print(f"\r  完成，共 {format_size(self.done)}" + " " * 20, flush=True)


def download_direct(url: str, out_path: Path, cfg: RequestConfig | None = None, resp=None) -> Path:
    """流式下载直链视频，支持服务器允许时的断点续传。"""
    if resp is None:
        resp = open_url(url, cfg)
    content_type = resp.headers.get("Content-Type", "")
    if "text/html" in content_type.lower() and out_path.suffix.lower() in MEDIA_EXTS:
        # 有些站点对无效直链返回 HTML 错误页，避免把网页存成 .mp4 / .mp3
        raise RuntimeError("该地址返回的不是媒体文件（是网页），请确认是否为直链")

    total = int(resp.headers.get("Content-Length") or 0)
    existing = out_path.stat().st_size if out_path.exists() else 0
    mode = "wb"
    if existing > 0 and resp.status == 200 and total > 0:
        if existing == total:
            print(f"  文件已存在且完整，跳过：{out_path}")
            resp.close()
            return out_path
        # 尝试断点续传
        resp.close()
        try:
            resumed = open_url(url, cfg, {"Range": f"bytes={existing}-"})
            if resumed.status == 206:
                resp = resumed
                cr_total = resp.headers.get("Content-Range", "").split("/")[-1]
                total = int(cr_total) if cr_total.isdigit() else existing + int(resp.headers.get("Content-Length") or 0)
                mode = "ab"
                print(f"  检测到已有 {format_size(existing)}，从断点继续下载")
            else:
                resumed.close()
                resp = open_url(url, cfg)
                total = int(resp.headers.get("Content-Length") or 0)
        except urllib.error.HTTPError:
            resp = open_url(url, cfg)
            total = int(resp.headers.get("Content-Length") or 0)

    print(f"  开始下载：{out_path.name}" + (f"（{format_size(total)}）" if total else ""))
    bar = Progress(existing if mode == "ab" else 0)
    # 让进度百分比按总大小计算
    if total:
        bar.done = existing if mode == "ab" else 0
        bar.total = total
    with out_path.open(mode) as f:
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            bar.advance(len(chunk))
    resp.close()
    bar.finish()
    return out_path


def fetch_text(url: str, cfg: RequestConfig | None = None) -> str:
    with open_url(url, cfg) as resp:
        raw = resp.read(MAX_HTML_BYTES)
    return raw.decode("utf-8", errors="replace").lstrip("\ufeff")


def is_hls(url: str, content_type: str = "", head: bytes = b"") -> bool:
    path = urllib.parse.urlparse(url).path.lower()
    return (
        path.endswith(".m3u8")
        or "mpegurl" in content_type.lower()
        or head.lstrip().startswith(b"#EXTM3U")
    )


def pick_variant(text: str, base_url: str, cfg: RequestConfig | None = None) -> str | None:
    """master playlist 里挑带宽最高的一条子流。"""
    candidates = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#EXT-X-STREAM-INF:"):
            m = re.search(r"BANDWIDTH=(\d+)", line)
            bandwidth = int(m.group(1)) if m else 0
            for nxt in lines[i + 1 :]:
                if nxt.strip() and not nxt.startswith("#"):
                    candidates.append((bandwidth, urllib.parse.urljoin(base_url, nxt.strip())))
                    break
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    print(f"  检测到 {len(candidates)} 个画质档位，选用最高码率的一档")
    return candidates[0][1]


def parse_media_playlist(text: str, base_url: str) -> tuple[str | None, dict | None, list[str]]:
    """解析 media playlist：init 段、AES-128 密钥信息、分片地址列表。"""
    init_url = None
    key = None
    segments: list[str] = []
    media_sequence = 0
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            media_sequence = int(line.split(":", 1)[1])
        elif line.startswith("#EXT-X-MAP:"):
            m = re.search(r'URI="([^"]+)"', line)
            if m:
                init_url = urllib.parse.urljoin(base_url, m.group(1))
        elif line.startswith("#EXT-X-KEY:") and "METHOD=AES-128" in line:
            uri = re.search(r'URI="([^"]+)"', line)
            iv = re.search(r'IV=0x([0-9a-fA-F]+)', line)
            key = {
                "uri": urllib.parse.urljoin(base_url, uri.group(1)) if uri else base_url,
                "iv_base": int(iv.group(1), 16) if iv else media_sequence,
                "iv_explicit": bool(iv),
                "method": "AES-128",
            }
        elif line and not line.startswith("#"):
            segments.append(urllib.parse.urljoin(base_url, line))
    return init_url, key, segments


def decrypt_aes(data: bytes, key_bytes: bytes, iv: bytes) -> bytes:
    """用 cryptography 解密 AES-128-CBC；未安装时给出明确提示。"""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from cryptography.hazmat.primitives.padding import PKCS7
    except ImportError as exc:
        raise RuntimeError("该 m3u8 使用 AES-128 加密，请安装 ffmpeg 或执行 pip install cryptography") from exc
    padder = PKCS7(128).unpadder()
    decipher = Cipher(algorithms.AES(key_bytes), modes.CBC(iv)).decryptor()
    return padder.update(decipher.update(data) + decipher.finalize()) + padder.finalize()


def download_hls_ffmpeg(url: str, out_path: Path, cfg: RequestConfig | None) -> bool:
    """优先交给 ffmpeg 处理 m3u8（兼容性最好）。返回是否成功。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    config = cfg or RequestConfig()
    hdrs = config.headers(url)
    headers = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-headers", headers, "-i", url, "-c", "copy", "-bsf:a", "aac_adtstoasc", str(out_path)]
    print("  使用 ffmpeg 下载并合并 m3u8...")
    result = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW)
    if result.returncode != 0:
        print(f"  ffmpeg 失败：{result.stderr.strip()[:300]}，改用纯 Python 方式")
        return False
    return True


def download_hls(url: str, out_path: Path, cfg: RequestConfig | None = None, depth: int = 0) -> Path:
    """下载 HLS(m3u8)：先尝试 ffmpeg，否则用标准库逐段拉取并合并。"""
    if depth > 3:
        raise RuntimeError("m3u8 嵌套层数过深，已停止")
    if download_hls_ffmpeg(url, out_path, cfg):
        print(f"  已保存：{out_path}（{format_size(out_path.stat().st_size)}）")
        return out_path

    text = fetch_text(url, cfg)
    variant = pick_variant(text, url, cfg)
    if variant:
        return download_hls(variant, out_path, cfg, depth + 1)

    init_url, key_info, segments = parse_media_playlist(text, url)
    if not segments:
        raise RuntimeError("m3u8 里没有找到可下载的分片地址")

    key_bytes = None
    if key_info:
        with open_url(key_info["uri"], cfg) as kr:
            key_bytes = kr.read(16)

    print(f"  共 {len(segments)} 个分片，开始逐段下载并合并...")
    with out_path.open("wb") as out:
        if init_url:
            out.write(open_url(init_url, cfg).read())
        for idx, seg_url in enumerate(segments, 1):
            data = None
            for attempt in range(3):
                try:
                    with open_url(seg_url, cfg) as sr:
                        data = sr.read()
                    break
                except (urllib.error.URLError, TimeoutError, OSError):
                    if attempt == 2:
                        raise
                    time.sleep(0.5)
            if key_bytes:
                iv = (
                    key_info["iv_base"].to_bytes(16, "big")
                    if key_info["iv_explicit"]
                    else (key_info["iv_base"] + idx - 1).to_bytes(16, "big")
                )
                data = decrypt_aes(data, key_bytes, iv)
            out.write(data)
            print(f"\r  分片 {idx}/{len(segments)}  已写入 {format_size(out.tell())}", end="", flush=True)
    print()
    print(f"  已保存：{out_path}（{format_size(out_path.stat().st_size)}）")
    return out_path


def extract_audio_from_video(url: str, out_path: Path, cfg: RequestConfig | None = None) -> Path:
    """从视频直链只抽出音轨：优先无损复制，容器不兼容时再转码为 mp3。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "从视频地址提取音频需要 ffmpeg，请先安装并把 ffmpeg 加入 PATH"
            "（参考 README 的安装说明）"
        )
    # 视频直链推断出的名字可能带 .mp4/.webm 等后缀，抽出的音轨统一改成音频后缀
    if out_path.suffix.lower() in VIDEO_EXTS or not out_path.suffix:
        out_path = out_path.with_suffix(".m4a")

    hdrs = (cfg or RequestConfig()).headers(url)
    headers = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())

    def run(extra: list[str]) -> subprocess.CompletedProcess:
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
               "-headers", headers, "-i", url, "-vn"] + extra + [str(out_path)]
        return subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW)

    print("  识别为视频直链，只提取其中的音轨...")
    result = run(["-c:a", "copy"])
    if result.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0:
        print(f"  已保存音轨：{out_path.name}（{format_size(out_path.stat().st_size)}）")
        return out_path

    # 音轨编码和目标容器不兼容时（如 PCM / Vorbis），转码成通用 mp3
    out_path = out_path.with_suffix(".mp3")
    result = run(["-c:a", "libmp3lame", "-q:a", "2"])
    if result.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError(f"提取音频失败：{result.stderr.strip()[:300]}")
    print(f"  已保存音轨：{out_path.name}（{format_size(out_path.stat().st_size)}）")
    return out_path


BROWSERS = ("edge", "chrome", "firefox", "chromium", "brave")


@dataclass(frozen=True)
class PlatformInfo:
    """已识别的音乐 / 视频平台及其处理方式。"""

    key: str
    name: str
    mode: str  # "ytdlp" 交给 yt-dlp；"manual" 需从浏览器复制音频直链
    hint: str = ""
    referer: str = ""
    anonymous_ok: bool = False  # 免费内容可免登录获取，无需先探测浏览器 Cookie


PLATFORMS: tuple[PlatformInfo, ...] = (
    PlatformInfo(
        "kugou", "酷狗音乐", "manual",
        "歌曲页只提供 hash，播放地址需要客户端签名鉴权；请在浏览器播放该歌曲 → "
        "F12 → Network → 复制 .mp3/.m4a 音频请求的完整 URL（含 token），"
        "再连同 Cookie 与 Referer 填入本程序下载。",
        "https://www.kugou.com/",
    ),
    PlatformInfo("netease", "网易云音乐", "ytdlp",
                 referer="https://music.163.com/", anonymous_ok=True),
    PlatformInfo("qqmusic", "QQ音乐", "ytdlp", referer="https://y.qq.com/"),
    PlatformInfo(
        "gequbao", "歌曲宝", "manual",
        "歌曲页不直接公开音频直链，下载入口带验证码 / 会员限制；请在浏览器点击下载 → "
        "F12 → Network → 复制实际 .mp3 音频请求的完整 URL，"
        "再连同 Cookie 与 Referer 填入本程序下载。",
        "https://www.gequbao.com/",
    ),
    PlatformInfo(
        "kuwo", "酷我音乐", "manual",
        "页面不公开稳定音频直链，且 yt-dlp 的酷我解析器已失效；请从浏览器 Network "
        "复制实际 .mp3/.m4a 音频请求 URL（含时效参数），"
        "再连同 Cookie 与 Referer 填入本程序下载。",
        "https://www.kuwo.cn/",
    ),
    PlatformInfo(
        "migu", "咪咕音乐", "manual",
        "yt-dlp 暂无咪咕解析器，播放地址需站点接口鉴权；请从浏览器 Network "
        "复制实际音频直链，再连同 Cookie 与 Referer 填入本程序下载。",
        "https://music.migu.cn/",
    ),
    PlatformInfo("ximalaya", "喜马拉雅", "ytdlp",
                 referer="https://www.ximalaya.com/", anonymous_ok=True),
    PlatformInfo("qingting", "蜻蜓FM", "ytdlp",
                 referer="https://www.qingting.fm/", anonymous_ok=True),
    PlatformInfo("bilibili", "哔哩哔哩", "ytdlp", referer="https://www.bilibili.com/"),
    PlatformInfo("youtube", "YouTube", "ytdlp", anonymous_ok=True),
    PlatformInfo("douyin", "抖音", "ytdlp", referer="https://www.douyin.com/"),
    PlatformInfo("soundcloud", "SoundCloud", "ytdlp", anonymous_ok=True),
)

PLATFORM_DOMAINS: dict[str, tuple[str, ...]] = {
    "kugou": ("kugou.com",),
    "netease": ("music.163.com",),
    "qqmusic": ("y.qq.com",),
    "gequbao": ("gequbao.com",),
    "kuwo": ("kuwo.cn",),
    "migu": ("migu.cn",),
    "ximalaya": ("ximalaya.com",),
    "qingting": ("qingting.fm",),
    "bilibili": ("bilibili.com", "b23.tv"),
    "youtube": ("youtube.com", "youtu.be"),
    "douyin": ("douyin.com", "iesdouyin.com"),
    "soundcloud": ("soundcloud.com",),
}


def detect_platform(url: str) -> PlatformInfo | None:
    """按主机名识别主流音乐 / 视频平台，用于自动分流与精准提示。"""
    host = (urllib.parse.urlparse(url).hostname or "").lower().rstrip(".")
    for platform in PLATFORMS:
        for domain in PLATFORM_DOMAINS.get(platform.key, ()):
            if host == domain or host.endswith("." + domain):
                return platform
    return None


def guess_page_type(url: str) -> str:
    """粗略判断页面类型，仅用于日志展示。"""
    parsed = urllib.parse.urlparse(url)
    path = (parsed.path + " " + parsed.fragment).lower()
    if any(k in path for k in ("/song/", "/song?", "mixsong", "swiper.html",
                               "songdetail", "/music/", "#/song")):
        return "歌曲页"
    if any(k in path for k in ("playlist", "mixlist", "album", "/list/")):
        return "歌单/专辑页"
    if "/mv" in path or "video" in path:
        return "视频/MV 页"
    return "页面"


def normalize_douyin_url(url: str) -> str:
    """把抖音搜索页 / 弹窗链接里的 modal_id 转成 yt-dlp 认识的标准视频地址。"""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if not (host == "douyin.com" or host.endswith(".douyin.com")):
        return url
    if re.search(r"/(?:video|note)/\d{15,25}", parsed.path):
        return url
    query = urllib.parse.parse_qs(parsed.query)
    for key in ("modal_id", "aweme_id", "video_id"):
        for value in query.get(key) or ():
            if re.fullmatch(r"\d{15,25}", value):
                print(f"  识别到抖音 {key}={value}，已转换为标准视频地址")
                return f"https://www.douyin.com/video/{value}"
    m = re.search(r"\d{15,25}", parsed.path)
    if m:
        print(f"  已从抖音链接提取视频 ID {m.group(0)}，转换为标准视频地址")
        return f"https://www.douyin.com/video/{m.group(0)}"
    return url


def manual_platform_error(platform: PlatformInfo, url: str) -> RuntimeError:
    """对无公开直链、需签名 / 验证码鉴权的平台给出可执行的手动取链指引。"""
    return RuntimeError(
        f"已识别为{platform.name}（{guess_page_type(url)}），"
        "但该站不提供可直接下载的公开音频地址。\n"
        f"  {platform.hint}\n"
        f"  建议 Referer：{platform.referer}；Cookie 可在 GUI 的「Cookie 来源」选已登录浏览器。\n"
        "  本程序只下载公开直链或你有权保存的内容，不绕过站点签名 / 验证码 / 会员鉴权。"
    )


def build_ytdlp_cmd(
    url: str,
    out_dir: Path,
    cfg: RequestConfig,
    cookie_file: str | None,
    cookies_from_browser: str | None,
    simulate: bool = False,
    audio_only: bool = False,
) -> list[str]:
    """拼装 yt-dlp 命令：最高画质或最佳音轨 + Cookie / User-Agent / Referer。"""
    has_cli = shutil.which("yt-dlp") is not None
    cmd = [shutil.which("yt-dlp")] if has_cli else [sys.executable, "-m", "yt_dlp"]
    cmd += ["--no-playlist", "--user-agent", cfg.user_agent]
    if audio_only:
        cmd += ["-f", "ba/b"]
        if shutil.which("ffmpeg") is not None:
            # 只抽音频、保留原始最高音质编码，不重编码降质
            cmd += ["-x", "--audio-format", "best"]
    else:
        cmd += ["-f", "bv*+ba/b", "--merge-output-format", "mp4"]
    if cfg.referer:
        cmd += ["--referer", cfg.referer]
    if cfg.cookie:
        cmd += ["--add-header", f"Cookie: {cfg.cookie}"]
    if cookie_file:
        cmd += ["--cookies", cookie_file]
    elif cookies_from_browser:
        cmd += ["--cookies-from-browser", cookies_from_browser]
    if simulate:
        cmd += ["--simulate", "--no-warnings"]
    cmd += ["-o", str(out_dir / "%(title).120s.%(ext)s"), url]
    return cmd


BROWSER_CACHE_TTL = 7 * 24 * 3600  # 同一站点记住最佳浏览器 7 天
_BROWSER_CACHE_MEM: dict[str, tuple[str, float]] = {}


def _browser_cache_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "NeonVideo" / "browser_cache.json"


def _site_key(url: str) -> str:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def _load_browser_cache() -> dict:
    try:
        with _browser_cache_path().open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_browser_cache(data: dict):
    try:
        path = _browser_cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except OSError:
        pass


def invalidate_browser_cache(url: str):
    """下载失败时清除该站点的浏览器缓存，下次重新探测。"""
    key = _site_key(url)
    _BROWSER_CACHE_MEM.pop(key, None)
    data = _load_browser_cache()
    if data.pop(key, None) is not None:
        _save_browser_cache(data)


def detect_browser_cookie(url: str, out_dir: Path, cfg: RequestConfig,
                          cookie_file: str | None, audio_only: bool = False) -> str | None:
    """优先复用同站点上次选出的最佳浏览器，没有缓存时并行探测以缩短等待。"""
    key = _site_key(url)
    now = time.time()
    mem = _BROWSER_CACHE_MEM.get(key)
    if mem and now - mem[1] < BROWSER_CACHE_TTL and mem[0] in BROWSERS:
        print(f"  沿用 {mem[0]} 的登录 Cookie（已缓存，省去浏览器探测）")
        return mem[0]
    data = _load_browser_cache()
    item = data.get(key)
    if isinstance(item, dict) and item.get("browser") in BROWSERS \
            and now - float(item.get("ts", 0)) < BROWSER_CACHE_TTL:
        browser = item["browser"]
        _BROWSER_CACHE_MEM[key] = (browser, float(item["ts"]))
        print(f"  沿用 {browser} 的登录 Cookie（已缓存，省去浏览器探测）")
        return browser

    def probe(item: tuple[int, str]) -> tuple[int, float, str]:
        idx, browser = item
        cmd = build_ytdlp_cmd(url, out_dir, cfg, cookie_file, browser,
                              simulate=True, audio_only=audio_only) + ["-J"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                                    creationflags=NO_WINDOW)
            if result.returncode != 0:
                return idx, 0.0, browser
            info = json.loads(result.stdout)
            bitrate = max((f.get("tbr") or 0) for f in info.get("formats", []))
            return idx, bitrate, browser
        except (ValueError, subprocess.TimeoutExpired, OSError):
            return idx, 0.0, browser

    with ThreadPoolExecutor(max_workers=len(BROWSERS)) as pool:
        results = list(pool.map(probe, enumerate(BROWSERS)))

    # 码率相同时按 BROWSERS 的原始顺序优先，避免结果不稳定
    best = max(results, key=lambda r: (r[1], -r[0]))
    best_bitrate, best_browser = best[1], best[2]
    if best_bitrate > 0:
        print(f"  已读取 {best_browser} 的登录 Cookie（最高可用码率约 {best_bitrate:.0f} kbps）")
        _BROWSER_CACHE_MEM[key] = (best_browser, now)
        data[key] = {"browser": best_browser, "ts": now, "bitrate": best_bitrate}
        _save_browser_cache(data)
        return best_browser
    invalidate_browser_cache(url)
    return None


def _probe_ytdlp_formats(url: str, out_dir: Path, cfg: RequestConfig, audio_only: bool) -> bool:
    """快速检查免登录 yt-dlp 是否能取到可用格式，避免免费的音乐平台白等浏览器探测。"""
    cmd = build_ytdlp_cmd(url, out_dir, cfg, None, None, simulate=True, audio_only=audio_only) + ["-J"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=45,
                                creationflags=NO_WINDOW)
        if result.returncode != 0:
            return False
        info = json.loads(result.stdout)
        formats = info.get("formats") or []
        if audio_only:
            return any((f.get("acodec") not in (None, "none")) and (f.get("tbr") or 0) > 0
                       for f in formats)
        return any(f.get("vcodec") not in (None, "none") for f in formats)
    except (ValueError, subprocess.TimeoutExpired, OSError):
        return False


def try_ytdlp(
    url: str,
    out_dir: Path,
    cfg: RequestConfig,
    cookie_file: str | None = None,
    cookies_from_browser: str | None = "auto",
    audio_only: bool = False,
) -> bool:
    """若安装了 yt-dlp，以最高画质或最佳音轨处理平台网页。返回是否成功下载。"""
    has_cli = shutil.which("yt-dlp") is not None
    has_mod = importlib.util.find_spec("yt_dlp") is not None
    if not (has_cli or has_mod):
        return False

    browser = None
    if not cookie_file and cookies_from_browser == "auto":
        platform = detect_platform(url)
        if platform and platform.anonymous_ok and _probe_ytdlp_formats(url, out_dir, cfg, audio_only):
            print("  免登录即可获取该内容，跳过浏览器 Cookie 探测")
        else:
            browser = detect_browser_cookie(url, out_dir, cfg, None, audio_only)
    elif cookies_from_browser and cookies_from_browser != "auto":
        browser = cookies_from_browser

    valid_exts = (AUDIO_EXTS | {".webm"}) if audio_only else VIDEO_EXTS

    def new_files(before: set[str]) -> set[str]:
        return {
            p.name for p in out_dir.iterdir()
            if p.is_file() and p.suffix.lower() in valid_exts
        } - before

    cmd = build_ytdlp_cmd(url, out_dir, cfg, cookie_file, browser, audio_only=audio_only)
    before = {p.name for p in out_dir.iterdir() if p.is_file()}
    mode = "最佳音轨" if audio_only else "最高画质"
    print(f"  识别为平台页面，按{mode}调用 yt-dlp 解析...")
    result = subprocess.run(cmd, creationflags=NO_WINDOW)
    if result.returncode == 0 and new_files(before):
        return True
    invalidate_browser_cache(url)
    print("  浏览器 Cookie 读取失败或下载中断，尝试不带 Cookie 重试...")
    fallback = build_ytdlp_cmd(url, out_dir, cfg, None, None, audio_only=audio_only)
    result = subprocess.run(fallback, creationflags=NO_WINDOW)
    return result.returncode == 0 and bool(new_files(before))


def extract_media_links(page_html: str, page_url: str, prefer_audio: bool = False) -> list[str]:
    """从网页源码里捞 mp4 / m3u8 / mp3 / m4a 等媒体直链。"""
    raw = page_html.replace("\\u0026", "&").replace("\\/", "/")
    raw = html_mod.unescape(raw)
    exts = "|".join(sorted(MEDIA_EXTS, key=len, reverse=True)).lstrip(".")
    pattern = re.compile(
        rf'https?://[^\s"\'<>\\]+?\.(?:{exts})(?:\?[^\s"\'<>\\]*)?',
        re.I,
    )
    found = []
    for link in pattern.findall(raw):
        if link not in found:
            found.append(link)
    for m in re.finditer(r'<(?:source|video|audio)[^>]+src=["\']([^"\']+)["\']', raw, re.I):
        link = urllib.parse.urljoin(page_url, html_mod.unescape(m.group(1)))
        if link not in found:
            found.append(link)
    if prefer_audio:
        found.sort(key=lambda u: Path(urllib.parse.urlparse(u).path).suffix.lower() not in AUDIO_EXTS)
    return found


def download(
    url: str,
    out_dir: Path,
    filename: str | None = None,
    cfg: RequestConfig | None = None,
    cookie_file: str | None = None,
    cookies_from_browser: str | None = "auto",
    audio_only: bool = False,
    depth: int = 0,
) -> Path:
    """主流程：自动判断直链 / m3u8 / 网页，按视频或音频模式保存到 out_dir。"""
    if depth > 2:
        raise RuntimeError("跳转层数过多，未能定位到媒体文件")
    config = cfg or RequestConfig()
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n地址：{url}")
    print(f"目录：{out_dir}")
    platform = detect_platform(url)
    if platform:
        print(f"  识别平台：{platform.name} · {guess_page_type(url)}")
    if platform and platform.key == "douyin":
        url = normalize_douyin_url(url)
    if audio_only:
        print("模式：音乐 / 只取音轨")

    # 需签名 / 验证码鉴权的平台分享页：无需联网探测，直接给出取链指引
    if platform and platform.mode == "manual":
        raw_ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        if raw_ext not in MEDIA_EXTS:
            raise manual_platform_error(platform, url)

    try:
        resp = open_url(url, config)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"请求失败：HTTP {exc.code} {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"无法连接：{exc.reason}") from exc

    final_url = resp.geturl()
    content_type = resp.headers.get("Content-Type", "")
    head = resp.read(512)
    resp.close()
    url_ext = Path(urllib.parse.urlparse(final_url).path).suffix.lower()

    # 1) HLS
    if is_hls(final_url, content_type, head) or head.lstrip().startswith(b"#EXTM3U"):
        if filename:
            name = sanitize_filename(filename)
        else:
            stem = Path(urllib.parse.urlparse(final_url).path).stem
            ext = ".m4a" if audio_only else ".mp4"
            name = sanitize_filename(stem or ("audio" if audio_only else "video")) + ext
        return download_hls(final_url, out_dir / name, config)

    # 2) 音频直链：音乐网址本身就是音频文件，直接保存
    is_audio = "audio/" in content_type.lower() or url_ext in AUDIO_EXTS
    if is_audio:
        name = sanitize_filename(filename) if filename else name_from_headers(
            final_url, {}, content_type, kind="audio")
        if not Path(name).suffix:
            name += guess_audio_ext(content_type, final_url)
        resp = open_url(final_url, config)
        return download_direct(final_url, out_dir / name, config, resp)

    # 3) 视频直链：音乐模式下仅抽出音轨，视频模式直接保存
    is_video = (
        "video/" in content_type.lower()
        or "octet-stream" in content_type.lower()
        or url_ext in VIDEO_EXTS
    )
    if is_video:
        if audio_only:
            name = sanitize_filename(filename) if filename else name_from_headers(
                final_url, {}, content_type, kind="audio")
            if not Path(name).suffix:
                name += ".m4a"
            return extract_audio_from_video(final_url, out_dir / name, config)
        name = sanitize_filename(filename) if filename else name_from_headers(final_url, {}, content_type)
        if not Path(name).suffix:
            name += guess_ext(content_type, final_url)
        resp = open_url(final_url, config)
        return download_direct(final_url, out_dir / name, config, resp)

    # 4) 需签名 / 验证码鉴权的音乐平台：快速失败并给出手动取链指引
    if platform and platform.mode == "manual":
        raise manual_platform_error(platform, url)

    # 5) 网页：先试 yt-dlp（保留原 URL 的 #/song?id= 等片段），再从源码提取媒体链接
    if try_ytdlp(url, out_dir, config, cookie_file, cookies_from_browser, audio_only):
        return out_dir
    with open_url(final_url, config) as page_resp:
        page_html = page_resp.read(MAX_HTML_BYTES).decode("utf-8", errors="replace")
    links = extract_media_links(page_html, final_url, prefer_audio=audio_only)
    if links:
        print(f"  从网页中找到 {len(links)} 个媒体地址，尝试下载第一个")
        return download(links[0], out_dir, filename, config, cookie_file,
                        cookies_from_browser, audio_only, depth + 1)

    if platform and platform.mode == "ytdlp":
        hint = {
            "qqmusic": "QQ音乐需要登录态：请先在浏览器登录 QQ音乐，并在 GUI 的「Cookie 来源」选对应浏览器。",
            "netease": "网易云部分歌曲受版权 / 会员限制；免费歌曲可直接下载，会员内容请使用官方客户端。",
            "ximalaya": "喜马拉雅部分专辑需登录或会员；请在浏览器登录后重试。",
            "qingting": "蜻蜓FM 部分音频需登录；请在浏览器登录后重试。",
            "douyin": "抖音需要先在 Chrome / Edge 打开一次抖音网页、点开该视频让它正常播放，"
                      "生成新鲜 Cookie（不必登录），再在 Cookie 来源选对应浏览器重试。",
        }.get(platform.key)
        if hint:
            print(f"  提示：{hint}")

    kind = "音乐" if audio_only else "视频"
    target = f"{platform.name}网址" if platform else "该网址"
    raise RuntimeError(
        f"没能从{target}解析出{kind}。若是 B站/YouTube/抖音/网易云/QQ音乐等平台页面，"
        "请先执行 uv tool install yt-dlp 后重试；若是需要登录或签名鉴权的地址，"
        "请用 --cookies-from-browser 或 --cookies 提供登录态，"
        "也可以复制浏览器里的媒体直链（.mp4 / .m3u8 / .mp3 / .m4a）再运行。"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="输入视频或音乐网址和保存目录，自动下载媒体文件")
    parser.add_argument("url", nargs="?", help="视频或音乐网址（网页地址或直链）")
    parser.add_argument("out_dir", nargs="?", help="文件保存目录")
    parser.add_argument("--audio", "-a", action="store_true",
                        help="音乐模式：音乐网址直接下载，视频网址只提取其中的音轨")
    parser.add_argument("--filename", "-f", help="自定义保存的文件名，如 我的视频.mp4")
    parser.add_argument("--referer", "-r", help="防盗链 Referer，默认取网址所属站点")
    parser.add_argument("--user-agent", "-u", default=UA, help="自定义 User-Agent")
    parser.add_argument("--cookie", help="原始 Cookie 请求头，如 'SESSDATA=xxx; bili_jct=xxx'")
    parser.add_argument("--cookies", "-c", help="Netscape 格式 cookies.txt 文件路径")
    parser.add_argument(
        "--cookies-from-browser", "-b", default="auto",
        help="从已登录浏览器读取 Cookie：auto（默认，自动挑最高码率）/ edge / chrome / firefox / chromium / brave / none",
    )
    args = parser.parse_args()

    print("=== 音乐下载器 ===" if args.audio else "=== 视频下载器 ===")
    url = (args.url or input("请输入视频或音乐网址：")).strip().strip('"\'')
    out_dir = (args.out_dir or input("请输入保存地址（文件夹路径）：")).strip().strip('"\'')
    if not url or not out_dir:
        print("网址和保存地址都不能为空。")
        sys.exit(1)

    cookie_header = args.cookie
    if not cookie_header and args.cookies:
        cookie_header = load_cookie_header(args.cookies, url)
    cfg = RequestConfig(cookie=cookie_header, user_agent=args.user_agent, referer=args.referer)
    browser = None if args.cookies_from_browser == "none" else args.cookies_from_browser

    try:
        download(url, Path(out_dir).expanduser(), args.filename, cfg, args.cookies,
                 browser, audio_only=args.audio)
    except Exception as exc:  # noqa: BLE001 - 面向终端用户，统一友好报错
        print(f"\n下载失败：{exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
