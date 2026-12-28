#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NEON CORE // 视频捕获终端 —— 通用视频下载器的图形界面。

完全复用 video_downloader.py 的下载内核，支持直链 / m3u8 / 平台网页、
浏览器 Cookie 自动探测、最高画质合并输出。

运行：
    python video_downloader_gui.py
打包：
    pyinstaller --onefile --windowed --name "NeonVideo" video_downloader_gui.py
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import video_downloader as vd


# ============================================================================
# 视觉主题：暗黑霓虹 + 战术 HUD
# ============================================================================
BG = "#060A12"
BG_DEEP = "#03060C"
PANEL = "#0C1322"
PANEL_ALT = "#101A2E"
LINE = "#1C2C47"
CYAN = "#00E8FF"
CYAN_DIM = "#0B6B7A"
PURPLE = "#A855F7"
PINK = "#FF3B8D"
GREEN = "#39FF9E"
AMBER = "#FFB020"
TEXT = "#E6F3FF"
MUTED = "#7389A6"
WHITE = "#FFFFFF"

FONT_UI = ("Microsoft YaHei UI", 10)
FONT_UI_B = ("Microsoft YaHei UI", 10, "bold")
FONT_TITLE = ("Bahnschrift", 22, "bold")
FONT_MONO = ("Consolas", 9)
UI_SCALE = 1.0

BROWSERS = [
    ("auto  ·  自动挑最高码率", "auto"),
    ("chrome", "chrome"),
    ("edge", "edge"),
    ("firefox", "firefox"),
    ("chromium", "chromium"),
    ("brave", "brave"),
    ("none  ·  不使用登录态", "none"),
]
BROWSER_LABELS = {label: code for label, code in BROWSERS}


def rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend(a: str, b: str, t: float) -> str:
    ca, cb = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ca, cb))


# ============================================================================
# HUD 装饰控件：斜切角面板 / 流光进度条 / 脉冲状态灯
# ============================================================================
class HudFrame(tk.Frame):
    """带斜切角描边与角落刻线的战术面板。"""

    def __init__(self, master, accent: str = CYAN, cut: int = 12, **kw):
        kw.setdefault("bg", PANEL)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, **kw)
        self.accent = accent
        self.cut = max(8, int(cut * UI_SCALE))
        self._in_redraw = False
        self.canvas = tk.Canvas(self, bg=kw["bg"], highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=kw["bg"])
        self.body_window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", self._redraw)
        self.body.bind("<Configure>", self._sync_size)

    def _redraw(self, event=None):
        if self._in_redraw:
            return
        self._in_redraw = True
        try:
            self._do_redraw(event)
        finally:
            self._in_redraw = False

    def _do_redraw(self, event=None):
        w, h = event.width if event else self.canvas.winfo_width(), \
               event.height if event else self.canvas.winfo_height()
        if w < 2 or h < 2:
            return
        c = self.canvas
        c.delete("hud")
        cut = self.cut
        pts = [cut, 1, w - 1, 1, w - 1, h - cut, w - cut, h - 1, 1, h - 1, 1, cut]
        c.create_polygon(pts, outline=blend(self.accent, LINE, 0.45), fill="", width=1, tags="hud")
        c.create_line(cut, 1, cut + 28, 1, fill=self.accent, width=2, tags="hud")
        c.create_line(1, cut, 1, cut + 20, fill=self.accent, width=2, tags="hud")
        c.create_line(w - cut - 28, h - 1, w - cut, h - 1, fill=self.accent, width=2, tags="hud")
        c.create_line(w - 1, h - cut - 20, w - 1, h - cut, fill=self.accent, width=2, tags="hud")
        pad = int(14 * UI_SCALE)
        c.coords(self.body_window, pad, int(12 * UI_SCALE))
        c.itemconfigure(self.body_window,
                        width=max(w - pad * 2, 10),
                        height=max(h - pad * 2, self.body.winfo_reqheight()))

    def _sync_size(self, event=None):
        h = max(self.body.winfo_reqheight() + 24, 10)
        if self.canvas.winfo_height() < h:
            self.canvas.configure(height=h)
        self._redraw()


class NeonButton(tk.Canvas):
    """带悬停发光与斜切角的霓虹按钮。"""

    def __init__(self, master, text: str, command=None, accent: str = CYAN,
                 width: int = 180, height: int = 40, primary: bool = False):
        super().__init__(master, width=int(width * UI_SCALE), height=int(height * UI_SCALE),
                         bg=BG, highlightthickness=0, bd=0)
        self.text = text
        self.command = command
        self.accent = accent
        self.primary = primary
        self.hover = False
        self.disabled = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", self._click)
        self.bind("<Configure>", lambda e: self._paint())
        self._paint()

    def _set_hover(self, val: bool):
        if self.disabled:
            return
        self.hover = val
        self._paint()

    def set_text(self, text: str):
        self.text = text
        self._paint()

    def set_disabled(self, val: bool):
        self.disabled = val
        self._paint()

    def _paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        self.delete("all")
        cut = max(8, int(10 * UI_SCALE))
        accent = MUTED if self.disabled else self.accent
        fill = PANEL_ALT if self.disabled else (
            blend(BG_DEEP, accent, 0.28 if self.hover else (0.20 if self.primary else 0.10))
        )
        outline = blend(LINE, accent, 0.3 if self.disabled else (1.0 if self.hover else 0.75))
        pts = [cut, 1, w - 1, 1, w - 1, h - cut, w - cut, h - 1, 1, h - 1, 1, cut]
        if self.primary and not self.disabled:
            self.create_polygon(pts, fill=blend(BG_DEEP, accent, 0.12 if self.hover else 0.07), outline="")
        self.create_polygon(pts, fill=fill, outline=outline, width=2 if self.primary else 1)
        self.create_line(cut, 1, cut + 22, 1, fill=accent, width=2)
        self.create_line(w - cut - 22, h - 1, w - cut, h - 1, fill=accent, width=2)
        fg = MUTED if self.disabled else (WHITE if self.primary else blend(TEXT, accent, 0.35))
        self.create_text(w / 2, h / 2, text=self.text, fill=fg,
                         font=("Microsoft YaHei UI", 11, "bold"), tags="label")

    def _click(self, _event=None):
        if not self.disabled and self.command:
            self.command()


class EnergyBar(tk.Canvas):
    """游戏能量条风格的进度显示，带分段刻度与流光。"""

    def __init__(self, master, width: int = 660, height: int = 26):
        super().__init__(master, width=int(width * UI_SCALE), height=int(height * UI_SCALE),
                         bg=BG, highlightthickness=0, bd=0)
        self.value = 0.0
        self.phase = 0.0
        self.label = "STANDBY"
        self.bind("<Configure>", lambda e: self._paint())
        self._paint()

    def set(self, value: float, label: str | None = None):
        self.value = max(0.0, min(1.0, value))
        if label is not None:
            self.label = label
        self._paint()

    def pulse(self):
        if self.value <= 0 or self.value >= 1:
            return
        self.phase = (self.phase + 0.06) % 1.0
        self._paint()

    def _paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2:
            return
        self.delete("all")
        self.create_rectangle(0, 0, w - 1, h - 1, fill=BG_DEEP, outline=LINE, width=1)
        bar_w = int((w - 4) * self.value)
        if bar_w > 2:
            color = GREEN if self.value >= 1.0 else CYAN if self.value < 0.85 else PURPLE
            self.create_rectangle(2, 2, 2 + bar_w, h - 3, fill=blend(BG_DEEP, color, 0.42), outline="")
            self.create_rectangle(2, 2, 2 + bar_w, 5, fill=color, outline="")
            if self.value < 1.0:
                glow_x = 2 + int(bar_w * self.phase)
                self.create_line(glow_x, 6, glow_x, h - 4, fill=WHITE, width=2)
            self.create_line(2 + bar_w, 1, 2 + bar_w, h - 2, fill=color, width=2)
        # 分段刻度
        for i in range(1, 20):
            x = int(w * i / 20)
            self.create_line(x, h - 7, x, h - 2, fill=blend(LINE, CYAN, 0.25), width=1)
        pct = f"{int(self.value * 100):3d}%"
        self.create_text(w - 10, h / 2, text=f"{pct}  {self.label}", anchor="e",
                         fill=TEXT if self.value >= 1 else MUTED, font=FONT_MONO)


class HudEntry(tk.Frame):
    """带霓虹聚焦边框的输入框。"""

    def __init__(self, master, label: str, default: str = "", mono: bool = False,
                 placeholder: str = "", browse: bool = False, is_file: bool = False,
                 accent: str = CYAN):
        super().__init__(master, bg=PANEL)
        self.accent = accent
        self.browse = browse
        self.is_file = is_file
        self.placeholder = placeholder
        self.var = tk.StringVar(value=default)
        tk.Label(self, text=label, bg=PANEL, fg=MUTED, font=FONT_UI_B, anchor="w").pack(fill="x")
        row = tk.Frame(self, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        self.outline = tk.Frame(row, bg=LINE, padx=1, pady=1)
        self.outline.pack(fill="x", side="left", expand=True)
        self.entry = tk.Entry(
            self.outline, textvariable=self.var, bg=BG_DEEP, fg=TEXT,
            insertbackground=CYAN, relief="flat", bd=0,
            font=FONT_MONO if mono else FONT_UI,
            highlightthickness=0,
        )
        self.entry.pack(fill="x", ipady=7, padx=9)
        if placeholder:
            self.entry.insert(0, placeholder)
            self.entry.configure(fg=MUTED)
            self.entry.bind("<FocusIn>", self._focus_in)
            self.entry.bind("<FocusOut>", self._focus_out)
        else:
            self.entry.bind("<FocusIn>", lambda e: self.outline.configure(bg=accent))
            self.entry.bind("<FocusOut>", lambda e: self.outline.configure(bg=LINE))
        if browse:
            btn = NeonButton(row, "选择", command=self._choose, accent=PURPLE, width=68, height=34)
            btn.pack(side="right", padx=(8, 0))

    def _focus_in(self, _event=None):
        self.outline.configure(bg=self.accent)
        if self.var.get() == self.placeholder:
            self.var.set("")
            self.entry.configure(fg=TEXT)

    def _focus_out(self, _event=None):
        self.outline.configure(bg=LINE)
        if not self.var.get().strip():
            self.var.set(self.placeholder)
            self.entry.configure(fg=MUTED)

    def _choose(self):
        if self.is_file:
            path = filedialog.askopenfilename(
                title="选择 cookies.txt",
                filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            )
        else:
            path = filedialog.askdirectory(title="选择保存目录")
        if path:
            self.var.set(path)

    def get(self) -> str:
        val = self.var.get().strip().strip('"\'')
        return "" if val == self.placeholder else val


# ============================================================================
# 线程安全输出重定向
# ============================================================================
class QueueWriter:
    def __init__(self, q: queue.Queue, stream_name: str):
        self.q = q
        self.stream_name = stream_name
        self._buf = ""

    def write(self, text: str):
        self._buf += text
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            if line.strip():
                self.q.put((self.stream_name, line.rstrip()))
        return len(text)

    def flush(self):
        if self._buf.strip():
            self.q.put((self.stream_name, self._buf.rstrip()))
        self._buf = ""

    def isatty(self):
        return False


# ============================================================================
# 主界面
# ============================================================================
class NeonVideoApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NEON CORE  //  视频捕获终端")
        self.root.geometry(f"{int(980 * UI_SCALE)}x{int(800 * UI_SCALE)}")
        self.root.minsize(int(900 * UI_SCALE), int(700 * UI_SCALE))
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self._set_icon()
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Neon.TCombobox",
            fieldbackground=BG_DEEP, background=BG_DEEP, foreground=TEXT,
            selectbackground=blend(BG_DEEP, CYAN, 0.35), selectforeground=WHITE,
            bordercolor=LINE, arrowcolor=CYAN, padding=6,
        )
        style.map(
            "Neon.TCombobox",
            fieldbackground=[("readonly", BG_DEEP), ("active", PANEL_ALT)],
            foreground=[("readonly", TEXT)],
            arrowcolor=[("active", PURPLE)],
        )

        self.q: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.running = False
        self.active_procs: list[subprocess.Popen] = []
        self.proc_lock = threading.Lock()
        self._orig_subprocess_run = vd.subprocess.run
        self.start_time = 0.0

        self._build_background()
        self._build_ui()
        self._poll_queue()
        self._scan_engines()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _set_icon(self):
        ico = Path(__file__).with_name("neon_icon.ico")
        if ico.exists():
            try:
                self.root.iconbitmap(str(ico))
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 背景：细网格 + 斜向装饰光带
    # ------------------------------------------------------------------
    def _build_background(self):
        bg = tk.Canvas(self.root, bg=BG, highlightthickness=0, bd=0)
        bg.place(x=0, y=0, relwidth=1, relheight=1)
        self.bg_canvas = bg

        def draw(event=None):
            w, h = bg.winfo_width(), bg.winfo_height()
            bg.delete("all")
            step = 36
            for x in range(0, w, step):
                bg.create_line(x, 0, x, h, fill="#0B1322", width=1)
            for y in range(0, h, step):
                bg.create_line(0, y, w, y, fill="#0B1322", width=1)
            bg.create_polygon([w - 260, 0, w, 0, w, 190],
                              fill=blend(BG, PURPLE, 0.08), outline="")
            bg.create_polygon([0, h - 160, 200, h, 0, h],
                              fill=blend(BG, CYAN, 0.06), outline="")

        bg.bind("<Configure>", draw)
        self._draw_bg = draw

    # ------------------------------------------------------------------
    # 主布局
    # ------------------------------------------------------------------
    def _build_ui(self):
        outer = tk.Frame(self.root, bg=BG)
        outer.place(relx=0.5, rely=0.5, anchor="center", relwidth=1.0, relheight=1.0)

        # 顶部标题 HUD
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", padx=18, pady=(14, 6))
        title_col = tk.Frame(header, bg=BG)
        title_col.pack(side="left")
        tk.Label(title_col, text="NEON CORE", bg=BG, fg=CYAN,
                 font=("Bahnschrift", 24, "bold")).pack(side="left")
        tk.Label(title_col, text="  //  视频捕获终端", bg=BG, fg=TEXT,
                 font=("Microsoft YaHei UI", 15, "bold")).pack(side="left", pady=(6, 0))
        tk.Label(title_col, text="ZERO-DEPENDENCY  ·  MAX QUALITY  ·  AUTO COOKIE",
                 bg=BG, fg=MUTED, font=FONT_MONO).pack(anchor="w", pady=(2, 0))

        status_col = tk.Frame(header, bg=BG)
        status_col.pack(side="right", pady=(4, 0))
        self.lamp = tk.Canvas(status_col, width=18, height=18, bg=BG, highlightthickness=0)
        self.lamp.pack(side="left", padx=(0, 8))
        self.status_label = tk.Label(status_col, text="系统就绪 / STANDBY", bg=BG,
                                     fg=GREEN, font=FONT_UI_B)
        self.status_label.pack(side="left")

        # 主体容器
        main = tk.Frame(outer, bg=BG)
        main.pack(fill="both", expand=True, padx=18, pady=(4, 8))

        # 左侧：任务配置
        left = HudFrame(main, accent=CYAN)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        body = left.body
        body.configure(width=500)
        tk.Label(body, text="01  //  任务参数", bg=PANEL, fg=CYAN,
                 font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(fill="x", pady=(0, 10))

        self.url = HudEntry(body, "视频网址  /  TARGET URL",
                            placeholder="粘贴 mp4 / m3u8 直链或 B站、YouTube 等播放页地址")
        self.url.pack(fill="x", pady=(0, 12))

        default_dir = str(Path.home() / "Videos")
        self.out_dir = HudEntry(body, "保存目录  /  OUTPUT PATH", default=default_dir, browse=True)
        self.out_dir.pack(fill="x", pady=(0, 12))

        self.filename = HudEntry(body, "自定义文件名（可选）  /  FILENAME",
                                 placeholder="留空则自动从视频标题推断")
        self.filename.pack(fill="x", pady=(0, 12))

        # 高级配置
        adv = tk.LabelFrame(body, text=" 02  //  登录态与防盗链  ", bg=PANEL, fg=PURPLE,
                            font=FONT_UI_B, bd=1, relief="flat", highlightbackground=LINE,
                            highlightthickness=1, labelanchor="nw")
        adv.pack(fill="x", pady=(2, 0))
        adv_inner = tk.Frame(adv, bg=PANEL)
        adv_inner.pack(fill="x", padx=12, pady=(18, 12))

        tk.Label(adv_inner, text="Cookie 来源", bg=PANEL, fg=MUTED, font=FONT_UI_B,
                 anchor="w").pack(fill="x")
        self.browser_var = tk.StringVar(value=BROWSERS[0][0])
        combo = ttk.Combobox(adv_inner, textvariable=self.browser_var,
                             values=[label for label, _ in BROWSERS], state="readonly",
                             style="Neon.TCombobox", font=FONT_UI)
        combo.current(0)
        combo.pack(fill="x", pady=(4, 10))
        combo.bind("<<ComboboxSelected>>", self._on_browser_change)

        self.cookie_file = HudEntry(adv_inner, "cookies.txt 路径（可选）",
                                    browse=True, is_file=True)
        self.cookie_file.pack(fill="x", pady=(0, 10))
        self.raw_cookie = HudEntry(adv_inner, "原始 Cookie（可选）", mono=True,
                                   placeholder="SESSDATA=xxx; bili_jct=xxx")
        self.raw_cookie.pack(fill="x", pady=(0, 10))
        self.referer = HudEntry(adv_inner, "Referer（可选）", mono=True,
                                placeholder="默认取视频网址所属站点")
        self.referer.pack(fill="x", pady=(0, 10))
        self.ua = HudEntry(adv_inner, "User-Agent", default=vd.UA, mono=True)
        self.ua.pack(fill="x")

        # 操作按钮区
        actions = tk.Frame(body, bg=PANEL)
        actions.pack(fill="x", pady=(18, 4))
        self.start_btn = NeonButton(actions, "▶  开始捕获  /  START", command=self._start,
                                    accent=CYAN, width=210, height=46, primary=True)
        self.start_btn.pack(side="left")
        self.stop_btn = NeonButton(actions, "■  终止", command=self._stop,
                                   accent=PINK, width=96, height=46)
        self.stop_btn.pack(side="left", padx=(10, 0))
        self.stop_btn.set_disabled(True)
        self.open_btn = NeonButton(actions, "打开目录", command=self._open_folder,
                                   accent=PURPLE, width=110, height=46)
        self.open_btn.pack(side="right")

        # 右侧：进度与终端日志
        right = HudFrame(main, accent=PURPLE)
        right.pack(side="right", fill="both", expand=True, padx=(8, 0))
        rbody = right.body
        rbody.configure(width=380)
        tk.Label(rbody, text="03  //  实时状态", bg=PANEL, fg=PURPLE,
                 font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(fill="x", pady=(0, 8))

        self.bar = EnergyBar(rbody, width=360, height=28)
        self.bar.pack(fill="x", pady=(0, 6))
        self.detail = tk.Label(rbody, text="等待任务指令...", bg=PANEL, fg=MUTED,
                               font=FONT_MONO, anchor="w", justify="left", wraplength=360)
        self.detail.pack(fill="x", pady=(0, 10))

        tk.Label(rbody, text="04  //  终端输出", bg=PANEL, fg=CYAN,
                 font=("Microsoft YaHei UI", 11, "bold"), anchor="w").pack(fill="x", pady=(0, 6))
        log_wrap = tk.Frame(rbody, bg=LINE, padx=1, pady=1)
        log_wrap.pack(fill="both", expand=True)
        self.log = tk.Text(log_wrap, bg=BG_DEEP, fg="#B8E6F5", font=FONT_MONO,
                           relief="flat", bd=0, wrap="word", state="disabled",
                           highlightthickness=0, padx=10, pady=8)
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("sys", foreground=CYAN)
        self.log.tag_configure("ok", foreground=GREEN)
        self.log.tag_configure("err", foreground=PINK)
        self.log.tag_configure("warn", foreground=AMBER)
        self.log.tag_configure("dim", foreground=MUTED)
        self.log.tag_configure("info", foreground="#B8E6F5")

        # 底部引擎状态栏
        footer = tk.Frame(outer, bg=BG)
        footer.pack(fill="x", padx=18, pady=(0, 10))
        self.engine_label = tk.Label(footer, text="", bg=BG, fg=MUTED, font=FONT_MONO, anchor="w")
        self.engine_label.pack(side="left")
        tk.Label(footer, text="仅供保存您有权保存的内容  ·  NEON CORE v1.0",
                 bg=BG, fg=blend(MUTED, LINE, 0.3), font=FONT_MONO).pack(side="right")

        self._animate_lamp()

    def _animate_lamp(self):
        t = (time.monotonic() * 1.6) % 2
        color = AMBER if self.running else GREEN
        bright = 0.45 + 0.55 * abs(1 - t)
        self.lamp.delete("all")
        self.lamp.create_oval(3, 3, 15, 15, fill=blend(BG, color, bright * 0.35),
                              outline=blend(BG, color, 0.6), width=1)
        self.lamp.create_oval(6, 6, 12, 12, fill=blend(BG, color, bright))
        self.bar.pulse()
        self.root.after(90, self._animate_lamp)

    def _on_browser_change(self, _event=None):
        if BROWSER_LABELS.get(self.browser_var.get()) == "none":
            self._log("提示：不使用浏览器登录态，平台页面将只取免登录可用的画质。", "warn")

    def _scan_engines(self):
        ytdlp = vd.shutil.which("yt-dlp") or ("yt_dlp" if vd.importlib.util.find_spec("yt_dlp") else None)
        ffmpeg = vd.shutil.which("ffmpeg")
        parts = [f"yt-dlp: {'OK' if ytdlp else '未装'}",
                 f"ffmpeg: {'OK' if ffmpeg else '未装'}",
                 "画质: 最高可用"]
        self.engine_label.configure(text="   |   ".join(parts))
        banner = [
            "███╗   ██╗███████╗ ██████╗ ███╗   ██╗",
            "████╗  ██║██╔════╝██╔═══██╗████╗  ██║",
            "██╔██╗ ██║█████╗  ██║   ██║██╔██╗ ██║",
            "██║╚██╗██║██╔══╝  ██║   ██║██║╚██╗██║",
            "██║ ╚████║███████╗╚██████╔╝██║ ╚████║",
            "╚═╝  ╚═══╝╚══════╝ ╚═════╝ ╚═╝  ╚═══╝",
        ]
        for line in banner:
            self._log(line, "sys")
        self._log("  CORE ONLINE  //  MAX QUALITY LOCKED  //  v1.0", "ok")
        self._log("  在左侧输入视频网址与保存目录，点击「开始捕获」", "dim")
        if not ytdlp:
            self._log("未检测到 yt-dlp，播放页网址可能无法解析（建议 uv tool install yt-dlp）", "warn")
        if not ffmpeg:
            self._log("未检测到 ffmpeg，高清音视频可能无法自动合并", "warn")

    def _log(self, text: str, tag: str = "info"):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _poll_queue(self):
        try:
            while True:
                stream, line = self.q.get_nowait()
                low = line.lower()
                if "下载失败" in line or "error" in low or "失败" in line or "traceback" in low:
                    tag = "err"
                elif "完成" in line or "已保存" in line or "逐字节" in line:
                    tag = "ok"
                elif "cookie" in low or "已读取" in line or "画质" in line or "个画质" in line:
                    tag = "sys"
                elif "警告" in line or "失败" in low or "fallback" in low:
                    tag = "warn"
                else:
                    tag = "info"
                self._log(line, tag)
                if "进度" in line and "%" in line:
                    try:
                        pct = float(line.split("%")[0].strip().split()[-1]) / 100
                        self.bar.set(pct, "DOWNLOADING")
                    except (ValueError, IndexError):
                        pass
                elif "分片" in line and "/" in line:
                    try:
                        frag = [s for s in line.split() if "/" in s][0].split("/")
                        self.bar.set(int(frag[0]) / max(int(frag[1]), 1), "MERGING")
                    except (ValueError, IndexError):
                        pass
        except queue.Empty:
            pass
        self.root.after(60, self._poll_queue)

    # ------------------------------------------------------------------
    # 下载控制
    # ------------------------------------------------------------------
    def _tracked_run(self, *args, **kwargs):
        """包一层 subprocess.run：支持「终止」按钮，并把子进程输出实时转发到日志。"""
        popen_kwargs = dict(kwargs)
        popen_kwargs.pop("check", None)
        timeout = popen_kwargs.pop("timeout", None)
        input_data = popen_kwargs.pop("input", None)
        capture = popen_kwargs.pop("capture_output", False)
        stream_to_log = not capture and "stdout" not in popen_kwargs
        if capture:
            popen_kwargs["stdout"] = subprocess.PIPE
            popen_kwargs["stderr"] = subprocess.PIPE
        elif stream_to_log:
            popen_kwargs["stdout"] = subprocess.PIPE
            popen_kwargs["stderr"] = subprocess.STDOUT
        if popen_kwargs.get("text"):
            popen_kwargs.setdefault("encoding", "utf-8")
            popen_kwargs.setdefault("errors", "replace")
        # 不创建独立控制台窗口，彻底消除下载过程中闪现的 cmd 黑框
        popen_kwargs.setdefault("creationflags", getattr(vd, "NO_WINDOW", 0))
        proc = subprocess.Popen(args[0], **popen_kwargs)
        with self.proc_lock:
            self.active_procs.append(proc)

        pump = None
        if stream_to_log and proc.stdout:
            def _pump(pipe):
                try:
                    for line in iter(pipe.readline, ""):
                        if line.strip():
                            self.q.put(("out", line.rstrip()))
                finally:
                    pipe.close()
            pump = threading.Thread(target=_pump, args=(proc.stdout,), daemon=True)
            pump.start()
        try:
            if pump is not None:
                proc.wait(timeout=timeout)
                out, err = "", ""
            else:
                out, err = proc.communicate(input=input_data, timeout=timeout)
        finally:
            with self.proc_lock:
                if proc in self.active_procs:
                    self.active_procs.remove(proc)
        return subprocess.CompletedProcess(args[0], proc.returncode, out, err)

    def _start(self):
        if self.running:
            return
        url = self.url.get()
        out = self.out_dir.get()
        if not url or not out:
            messagebox.showwarning("缺少参数", "请填写视频网址和保存目录。", parent=self.root)
            return
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning("网址格式", "视频网址需要以 http:// 或 https:// 开头。", parent=self.root)
            return

        browser = BROWSER_LABELS.get(self.browser_var.get(), "auto")
        cfg = vd.RequestConfig(
            cookie=self.raw_cookie.get() or None,
            user_agent=self.ua.get() or vd.UA,
            referer=self.referer.get() or None,
        )
        filename = self.filename.get() or None
        cookie_file = self.cookie_file.get() or None

        self.running = True
        self.start_time = time.monotonic()
        self.bar.set(0.0, "INITIALIZING")
        self.detail.configure(text="正在初始化任务，最高画质模式已锁定...", fg=CYAN)
        self.status_label.configure(text="捕获中 / CAPTURING", fg=AMBER)
        self.start_btn.set_disabled(True)
        self.stop_btn.set_disabled(False)
        self._log("=" * 58, "sys")
        self._log(f"TARGET  {url}", "sys")
        self._log(f"OUTPUT  {out}", "sys")
        self._log(f"COOKIE  {browser}  |  QUALITY  bv*+ba (MAX)", "sys")

        vd.subprocess.run = self._tracked_run
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = QueueWriter(self.q, "out")
        sys.stderr = QueueWriter(self.q, "err")

        def job():
            try:
                result = vd.download(
                    url, Path(out).expanduser(), filename=filename, cfg=cfg,
                    cookie_file=cookie_file, cookies_from_browser=browser,
                )
                elapsed = time.monotonic() - self.start_time
                self.root.after(0, lambda: self._done(True, result, elapsed))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._done(False, str(e),
                                                             time.monotonic() - self.start_time))
            finally:
                sys.stdout, sys.stderr = old_out, old_err
                vd.subprocess.run = self._orig_subprocess_run

        self.worker = threading.Thread(target=job, daemon=True)
        self.worker.start()

    def _stop(self):
        if not self.running:
            return
        self._log("用户请求终止，正在中断子进程...", "warn")
        self.detail.configure(text="正在终止任务...", fg=AMBER)
        with self.proc_lock:
            for proc in list(self.active_procs):
                try:
                    proc.terminate()
                except OSError:
                    pass

    def _done(self, ok: bool, info, elapsed: float):
        self.running = False
        self.start_btn.set_disabled(False)
        self.stop_btn.set_disabled(True)
        if ok:
            self.bar.set(1.0, "COMPLETE")
            self.status_label.configure(text="捕获完成 / COMPLETE", fg=GREEN)
            self.detail.configure(text=f"任务完成，用时 {elapsed:.1f} 秒", fg=GREEN)
            self._log(f"任务完成 · 用时 {elapsed:.1f} 秒", "ok")
        else:
            self.bar.set(0.0, "FAILED")
            self.status_label.configure(text="任务失败 / FAILED", fg=PINK)
            self.detail.configure(text=f"下载失败：{info}", fg=PINK)
            self._log(f"下载失败：{info}", "err")

    def _open_folder(self):
        path = Path(self.out_dir.get() or ".").expanduser()
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(path))  # noqa: S606 - Windows 资源管理器
        except OSError:
            messagebox.showinfo("保存目录", str(path), parent=self.root)

    def _on_close(self):
        if self.running:
            if not messagebox.askyesno("任务进行中", "下载还没结束，确定要退出吗？", parent=self.root):
                return
            self._stop()
        self.root.destroy()


def main():
    global UI_SCALE
    root = tk.Tk()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
        dpi = windll.user32.GetDpiForSystem()
        UI_SCALE = max(1.0, dpi / 96.0)
        root.tk.call("tk", "scaling", UI_SCALE)
    except Exception:
        UI_SCALE = 1.0
    NeonVideoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
