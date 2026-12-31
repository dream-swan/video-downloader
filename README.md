# 通用视频与音乐下载器

输入视频或音乐网址和保存目录，自动把媒体保存到指定位置。**只用 Python 标准库，零第三方依赖，拿来就能跑。**

## 直接下载

[![下载 NeonVideo.exe](https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD-NeonVideo.exe-2F5D52?style=for-the-badge)](https://github.com/dream-swan/video-downloader/releases/latest/download/NeonVideo.exe)

双击 exe 就能用，不需要装 Python。这个链接会自动指向最新一个 Release 的附件；也可以在 [Releases 页面](https://github.com/dream-swan/video-downloader/releases) 查看各版本的更新说明与历史附件。

## **快速开始**

1、下载NeonVideo.exe

2、在你的浏览器上搜索到想要的视频（B站或者抖音）

3、复制网址

4、选择保存位置

5、开始下载并等待任务完成

![](assets/image-20261229-012217-d451621c.png)

## 能做什么

- **视频直链**：mp4 / webm / mov / mkv / flv 等，流式下载，支持服务器允许时的断点续传
- **HLS (m3u8)**：自动从多个画质档位里挑码率最高的一档，下载分片并合并成 mp4；支持 AES-128 加密
- **平台网页**：自动识别主流音视频平台，装有 yt-dlp 时接管 B站 / YouTube / 抖音 / 网易云 / QQ音乐 / 喜马拉雅 / 蜻蜓FM 等页面，默认取最高画质的视频流加最佳音频并合并成 mp4；没装也会尝试从网页源码里提取媒体直链
- **音乐模式（只取音频）**：下载模式选「音乐 · 只取音频」或命令行加 `--audio` —— 输入音乐直链或 yt-dlp 支持的歌曲页直接保存音频；输入视频网址则只提取其中的音轨，输出为 m4a / mp3，不下载画面
- **登录态与防盗链**：支持浏览器 Cookie 自动读取、cookies.txt、原始 Cookie、自定义 Referer 与 User-Agent
- 自动推断文件名、清理非法字符、带终端进度显示

## 支持网站一览：哪些能用，哪些不能

程序会先按域名识别平台，在日志里显示「识别平台：xxx」，再按下表分流。

### 1. 可以直接粘贴网址下载

| 类型 | 站点 / 网址 | 条件与说明 |
| --- | --- | --- |
| 通用媒体直链 | 任意站点的 `.mp4 / .webm / .mov / .mkv / .flv / .ts`、`.mp3 / .m4a / .flac / .ogg / .opus / .wav / .aac / .wma`、`.m3u8` | 零第三方依赖；支持断点续传、HLS 最高码率与 AES-128；防盗链需填 Referer / Cookie |
| 视频平台 | B站 `bilibili.com` / `b23.tv`、YouTube `youtube.com` / `youtu.be` | 需 yt-dlp；高清合并与视频抽音轨需 ffmpeg；B站 4K / 高码率需登录大会员 Cookie |
| 视频平台 | 抖音 `douyin.com` / `v.douyin.com` | 需 yt-dlp；搜索页 / 弹窗链接里的 `modal_id` 会自动转成标准视频地址；抖音要求浏览器里的「新鲜 Cookie」（不必登录），请先在 Chrome / Edge 打开该视频让它正常播放，再把 Cookie 来源选成那个浏览器 |
| 音乐平台 | 网易云音乐 `music.163.com` | 需 yt-dlp；免费歌曲免登录直接下载，高音质 / 会员内容需登录态且仅限有权内容 |
| 音乐平台 | QQ音乐 `y.qq.com` | 需 yt-dlp + 浏览器登录态；会员 / 付费歌曲不支持 |
| 音频平台 | 喜马拉雅 `ximalaya.com`、蜻蜓FM `qingting.fm`、SoundCloud `soundcloud.com` | 需 yt-dlp；部分专辑 / 曲目需登录或会员 |

未列出的站点，只要 yt-dlp 官方支持（可用 `yt-dlp --list-extractors` 查看），也会自动尝试解析；此外程序还会兜底从网页源码里提取媒体直链。音乐模式下输入视频网址，会只提取其中的音轨（需 ffmpeg）。

### 2. 能识别，但不能直接粘贴歌曲页下载

这些站点的网页**不公开音频文件地址**，播放链接需要客户端签名、验证码或登录态向服务器换取，因此粘贴歌曲页网址会直接给出取链指引，而不会空等：

| 平台 | 网址示例 | 为什么不能直接下 |
| --- | --- | --- |
| 酷狗音乐 | `kugou.com/mixsong/...`、`kugou.com/yy/html/swiper.html?hash=...` | 页面只给歌曲 hash，播放地址需客户端签名鉴权 |
| 歌曲宝 | `gequbao.com/music/...` | 页面不公开直链，下载入口带验证码 / 会员限制 |
| 酷我音乐 | `kuwo.cn/song/...` | 无稳定公开直链，yt-dlp 的酷我解析器已失效（BROKEN） |
| 咪咕音乐 | `music.migu.cn/...` | yt-dlp 无解析器，播放地址需接口鉴权 |

**怎么下**：在浏览器播放或点击下载 → F12 打开 Network → 筛选「媒体 / Media」→ 找到实际的 `.mp3` / `.m4a` 请求 → 复制完整 URL（含 token 等参数），再连同 Cookie 和对应站点的 Referer 填入程序即可下载。复制来的音频直链走正常下载流程，不受上表限制。

### 3. 明确不支持

- 绕过会员鉴权、VIP / 无损音质解锁、逆向站点签名或验证码、第三方 VIP 解析站
- 受 DRM 保护的内容，以及需要额外付费购买的曲目 / 专辑
- 直播流（仅保证点播资源）

## 图形界面（推荐）

双击 `dist/NeonVideo.exe` 即可打开视频捕获终端，不需要装 Python。在「01 任务参数」里选好下载模式（「视频 · 最高画质」或「音乐 · 只取音频」），填入网址和保存目录，点「开始捕获」即可，实时显示终端日志与能量条进度；支持选择 Cookie 来源、cookies.txt、原始 Cookie、Referer、User-Agent 和自定义文件名，还能一键终止或打开保存目录。

右上角「配色」下拉可随时切换六套主题，选择会自动记住：

| 主题           | 风格                                 |
| ------------ | ---------------------------------- |
| 霓虹暗夜 · 游戏HUD | 深蓝黑底、青紫霓虹、斜切角战术面板                  |
| 清新简约 · 晨雾白   | 白底浅灰蓝、薄荷青点缀、干净留白                   |
| 炫酷科技 · 深空蓝   | 深石墨底、电光蓝与冰青、密集网格与仪表刻度              |
| 鲜艳明丽 · 日光橙   | 暖白奶油底、珊瑚红与亮紫撞色、活泼明快                |
| 流萤同款 · 晨雾萤绿  | 雾灰白与净白为底、墨绿主色、青绿状态、萤黄极小面积点缀，墨炭黑细侧栏 |
| 流萤同款 · 夜空萤光  | 夜空底与深灰绿卡、萤光青绿主色、暖萤黄点缀（默认）          |

流萤两套配色取自资料库《firefly-ui-design.html》的核心色板与深色模式映射，关键文字与按钮对比度均通过 WCAG 2.1 AA/AAA 核验。

流萤主题的问候语按本机时间自动变化：05:00–10:59「早上好」、11:00–13:59「中午好」、14:00–17:59「下午好」、18:00–22:59「晚上好」、23:00–04:59「晚安」，窗口标题、大标题副标、标语与开机画面会一起更新，跨时段时也会自动刷新。

右侧「04 终端输出」上方在流萤主题下有一行专属的萤火台词

想自己从源码启动界面：

```bash
python video_downloader_gui.py
```

重新打包 exe（需先安装 PyInstaller）：

```bash
uv tool install pyinstaller
pyinstaller --noconfirm --onefile --windowed --clean --icon neon_icon.ico --name NeonVideo video_downloader_gui.py
```

图标与界面均复用同一套下载内核 `video_downloader.py`。exe 运行时会调用系统里的 `yt-dlp` 与 `ffmpeg` 来处理平台网页和高清音视频合并；若换了新电脑，先执行 `uv tool install yt-dlp` 并把 `ffmpeg` 加入 PATH 即可。

## 命令行

需要 Python 3.9 及以上，无需安装任何库：

```bash
python video_downloader.py
```

按提示依次输入「网址」和「保存地址（文件夹路径）」即可，目录不存在会自动创建。

也可以直接用命令行参数：

```bash
python video_downloader.py "https://example.com/video.mp4" "D:/Videos"
python video_downloader.py "https://example.com/index.m3u8" "D:/Videos" --filename 我的视频.mp4
python video_downloader.py "https://www.bilibili.com/video/BV..." "D:/Videos" --cookies-from-browser chrome
python video_downloader.py "https://example.com/play.html" "D:/Videos" --cookies cookies.txt --referer "https://example.com/"
python video_downloader.py "https://example.com/song.mp3" "D:/Music" --audio
python video_downloader.py "https://www.bilibili.com/video/BV..." "D:/Music" --audio
```

| 参数                             | 说明                                                                                                |
| ------------------------------ | ------------------------------------------------------------------------------------------------- |
| `url`                          | 视频或音乐网址，支持直链、m3u8 或平台页面                                                                           |
| `out_dir`                      | 保存目录，不存在会自动创建                                                                                     |
| `--audio`, `-a`                | 音乐模式：音乐网址直接下载，视频网址只提取音轨（不下载画面）                                                                  |
| `--filename`, `-f`             | 自定义保存的文件名                                                                                         |
| `--referer`, `-r`              | 防盗链来源页，默认取网址所属站点                                                                                  |
| `--user-agent`, `-u`           | 自定义 User-Agent                                                                                    |
| `--cookies-from-browser`, `-b` | 读取浏览器登录态：`auto`（默认，自动选能拿到最高码率的浏览器）/ `edge` / `chrome` / `firefox` / `chromium` / `brave` / `none` |
| `--cookies`, `-c`              | Netscape 格式 `cookies.txt` 路径，优先级高于浏览器读取                                                           |
| `--cookie`                     | 原始 Cookie 请求头，如 `"SESSDATA=xxx; bili_jct=xxx"`                                                    |

画质固定取当前登录态能拿到的最高档：yt-dlp 使用 `bv*+ba/b` 并合并为 mp4。以 B站为例，未登录时最高通常是 1080P；登录大会员后才能解锁 1080P 高码率与 4K，此时 `--cookies-from-browser auto` 会自动从已登录的浏览器里挑出码率最高的那一家。加 `--audio` 后改用 `ba/b` 只取最佳音轨，有 ffmpeg 时再抽出音频流（保留原始编码、不重编码降质）。

首次使用会自动探测浏览器并记住该站点的最佳登录态（缓存在 `%LOCALAPPDATA%\NeonVideo\browser_cache.json`，7 天有效），之后下载直接复用、省去每次几秒的探测等待；如果登录态失效或下载失败，缓存会自动作废并重新探测。

## 可选增强

基本功能不需要下面这些，遇到更复杂的站点时再装：

```bash
uv tool install yt-dlp                                   # 支持 B站 / YouTube / 抖音 / 网易云 / QQ音乐等平台网页
python -m pip install --break-system-packages cryptography  # 纯 Python 模式解密 AES-128 加密的 m3u8
```

另外把 `ffmpeg` 加入 PATH 后，平台网页的音视频会自动合并成一个 mp4，m3u8 会优先交给 ffmpeg 处理，音乐模式下从视频网址提取音轨也依赖 ffmpeg（优先无损复制音轨，编码不兼容时再转码为 mp3），兼容性和稳定性更好。

## 常见情况

- 需要登录或带签名鉴权的音视频（如酷狗、歌曲宝、酷我、咪咕）：在浏览器开发者工具的 Network 里复制实际的 `.mp4` / `.m3u8` / `.mp3` / `.m4a` 请求地址，再连同 Cookie 和 Referer 传给脚本
- 提示 403 / 防盗链：用 `--referer` 传入视频所在页面的网址
- 中断后重新运行：直链会自动从断点继续，不会重头下

## 免责声明

本工具仅用于下载您有权保存的内容，请遵守目标网站的服务条款与相关法律法规。使用时请自行确认授权情况，仅供参考。

## 许可证

[MIT](LICENSE) © 2026 dream-swan
