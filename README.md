# 通用视频下载器

输入视频网址和保存目录，自动把视频下载到指定位置。**只用 Python 标准库，零第三方依赖，拿来就能跑。**

## 能做什么

- **视频直链**：mp4 / webm / mov / mkv / flv 等，流式下载，支持服务器允许时的断点续传
- **HLS (m3u8)**：自动从多个画质档位里挑码率最高的一档，下载分片并合并成 mp4；支持 AES-128 加密
- **平台网页**：装有 yt-dlp 时自动接管 B站 / YouTube / 抖音等页面；没装也会尝试从网页源码里提取媒体直链
- 自动推断文件名、清理非法字符、支持自定义 Referer 应对防盗链、带终端进度显示

## 快速开始

需要 Python 3.9 及以上，无需安装任何库：

```bash
python video_downloader.py
```

按提示依次输入「视频网址」和「保存地址（文件夹路径）」即可，目录不存在会自动创建。

也可以直接用命令行参数：

```bash
python video_downloader.py "https://example.com/video.mp4" "D:/Videos"
python video_downloader.py "https://example.com/index.m3u8" "D:/Videos" --filename 我的视频.mp4
python video_downloader.py "https://example.com/play.html" "D:/Videos" --referer "https://example.com/"
```

| 参数                 | 说明                     |
| ------------------ | ---------------------- |
| `url`              | 视频网址，支持直链、m3u8 或视频平台页面 |
| `out_dir`          | 保存目录，不存在会自动创建          |
| `--filename`, `-f` | 自定义保存的文件名              |
| `--referer`, `-r`  | 防盗链来源页，默认取网址所属站点       |

## 可选增强

基本功能不需要下面这些，遇到更复杂的站点时再装：

```bash
pip install yt-dlp        # 支持 B站 / YouTube / 抖音等平台网页
pip install cryptography  # 纯 Python 模式解密 AES-128 加密的 m3u8
```

另外把 `ffmpeg` 加入 PATH 后，m3u8 会优先交给 ffmpeg 处理，兼容性和稳定性更好。

## 常见情况

- 需要登录或带签名鉴权的视频：在浏览器开发者工具的 Network 里复制实际的 `.mp4` / `.m3u8` 请求地址，再传给脚本
- 提示 403 / 防盗链：用 `--referer` 传入视频所在页面的网址
- 中断后重新运行：直链会自动从断点继续，不会重头下

## 免责声明

本工具仅用于下载您有权保存的内容，请遵守目标网站的服务条款与相关法律法规。使用时请自行确认授权情况，仅供参考。

## 许可证

[MIT](LICENSE) © 2026 dream-swan
