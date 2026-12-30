#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NEON CORE // 视频捕获终端 —— 通用视频 / 音乐下载器的图形界面。

完全复用 video_downloader.py 的下载内核，支持直链 / m3u8 / 平台网页、
浏览器 Cookie 自动探测、最高画质视频与最佳音轨音乐两种模式。

运行：
    python video_downloader_gui.py
打包：
    pyinstaller --onefile --windowed --name "NeonVideo" video_downloader_gui.py
"""

from __future__ import annotations

import math
import os
import queue
import random
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import video_downloader as vd

MODE_VIDEO = "视频 · 最高画质"
MODE_AUDIO = "音乐 · 只取音频"

# ============================================================================
# 视觉主题：六套可切换配色（霓虹暗夜 / 清新简约 / 炫酷科技 / 鲜艳明丽 / 流萤浅色 / 流萤深色）
# 流萤两套配色取自资料库《firefly-ui-design.html》的核心色板与深色模式映射
# ============================================================================
PALETTES = {
    "neon": {
        "label": "霓虹暗夜 · 游戏HUD",
        "dark": True, "style": "hud", "cut": 12, "grid": 36, "sys_color": "#00E8FF",
        "bg": "#060A12", "bg_deep": "#03060C", "panel": "#0C1322", "panel_alt": "#101A2E",
        "line": "#1C2C47", "accent": "#00E8FF", "accent2": "#A855F7", "accent3": "#FF3B8D",
        "ok": "#39FF9E", "warn": "#FFB020", "err": "#FF3B8D",
        "text": "#E6F3FF", "muted": "#7389A6", "white": "#FFFFFF", "log_text": "#B8E6F5",
        "title": "NEON CORE", "subtitle": "视频捕获终端",
        "tagline": "ZERO-DEPENDENCY  ·  MAX QUALITY  ·  AUTO COOKIE",
        "banner": [
            "███╗   ██╗███████╗ ██████╗ ███╗   ██╗",
            "████╗  ██║██╔════╝██╔═══██╗████╗  ██║",
            "██╔██╗ ██║█████╗  ██║   ██║██╔██╗ ██║",
            "██║╚██╗██║██╔══╝  ██║   ██║██║╚██╗██║",
            "██║ ╚████║███████╗╚██████╔╝██║ ╚████║",
            "╚═╝  ╚═══╝╚══════╝ ╚═════╝ ╚═╝  ╚═══╝",
        ],
    },
    "fresh": {
        "label": "清新简约 · 晨雾白",
        "dark": False, "style": "clean", "cut": 0, "grid": 0, "sys_color": "#159B8C",
        "bg": "#F3F7F8", "bg_deep": "#FFFFFF", "panel": "#FFFFFF", "panel_alt": "#EBF3F4",
        "line": "#D5E3E6", "accent": "#159B8C", "accent2": "#4A8FD6", "accent3": "#6E7FE0",
        "ok": "#159957", "warn": "#C77800", "err": "#D9385A",
        "text": "#1F3540", "muted": "#6C8792", "white": "#FFFFFF", "log_text": "#2C4B57",
        "title": "FRESH MIST", "subtitle": "轻量视频捕获",
        "tagline": "CLEAN  ·  SIMPLE  ·  MAX QUALITY",
        "banner": [
            "┌──────────────────────────────────────────┐",
            "│   F R E S H   M I S T   ·   轻量视频捕获   │",
            "│   粘贴网址，选好目录，剩下的交给我就好       │",
            "└──────────────────────────────────────────┘",
        ],
    },
    "tech": {
        "label": "炫酷科技 · 深空蓝",
        "dark": True, "style": "tech", "cut": 7, "grid": 24, "sys_color": "#38BDF8",
        "bg": "#070D14", "bg_deep": "#03080E", "panel": "#0C1622", "panel_alt": "#112231",
        "line": "#1D3A50", "accent": "#38BDF8", "accent2": "#22D3EE", "accent3": "#818CF8",
        "ok": "#34D399", "warn": "#FBBF24", "err": "#FB7185",
        "text": "#E3F4FF", "muted": "#6E96AD", "white": "#F8FCFF", "log_text": "#A9D9F0",
        "title": "CYBER GRID", "subtitle": "数据流捕获终端",
        "tagline": "SYS.LINK  ·  STREAM DECODE  ·  QUALITY.MAX",
        "banner": [
            "╔═╗╦═╗╔╦╗╔═╗╔╗╔╔═╗╦ ╦╔╗╔╦╔═╗╦  ╔═╗╔═╗",
            "║  ╠╦╝ ║ ║╣ ║║║║╣ ║║║║║║╠╩╗║  ║╣ ╚═╗",
            "╚═╝╩╚═ ╩ ╚═╝╝╚╝╚═╝╚╩╝╝╚╝╩ ╩╩═╝╚═╝╚═╝",
            "  >> DATA STREAM INTERFACE ONLINE <<",
        ],
    },
    "vivid": {
        "label": "鲜艳明丽 · 日光橙",
        "dark": False, "style": "pop", "cut": 0, "grid": 0, "sys_color": "#7C3AED",
        "bg": "#FFF6EC", "bg_deep": "#FFFFFF", "panel": "#FFFFFF", "panel_alt": "#FFF0E0",
        "line": "#FFD5B0", "accent": "#FF5A5F", "accent2": "#7C3AED", "accent3": "#F59E0B",
        "ok": "#10A37F", "warn": "#E08600", "err": "#E63946",
        "text": "#2B1B3D", "muted": "#8B6F8E", "white": "#FFFFFF", "log_text": "#4C2E5C",
        "title": "SOLAR POP", "subtitle": "视频捕获站",
        "tagline": "BRIGHT  ·  BOLD  ·  MAX QUALITY",
        "banner": [
            "★  S O L A R   P O P  ·  视频捕获站  ★",
            "  亮起来，把喜欢的视频稳稳收进文件夹吧！",
        ],
    },
    "firefly": {
        "label": "流萤同款 · 晨雾萤绿",
        "dark": False, "style": "firefly", "cut": 0, "grid": 0, "sys_color": "#2F5D52",
        "bg": "#F4F6F3", "bg_deep": "#FFFFFF", "panel": "#FFFFFF", "panel_alt": "#E6F2ED",
        "line": "#D8E2DD", "accent": "#2F5D52", "accent2": "#48A999", "accent3": "#E8C15A",
        "ok": "#2F5D52", "warn": "#A66E16", "err": "#B54646",
        "text": "#1F2928", "muted": "#5B6B68", "white": "#FFFFFF", "log_text": "#1F2928",
        "title": "FIREFLY", "subtitle": "晚安，开拓者",
        "tagline": "晚安，开拓者  ·  萤火落处，光都被好好收起来",
        "banner": [
            "✦   F I R E F L Y   ·   流萤同款   ✦",
            "   晚安，开拓者。今晚想收下哪一段光？",
        ],
    },
    "firefly_night": {
        "label": "流萤同款 · 夜空萤光",
        "dark": True, "style": "firefly", "cut": 0, "grid": 0, "sys_color": "#52B9A4",
        "bg": "#151C1B", "bg_deep": "#101615", "panel": "#1D2725", "panel_alt": "#253631",
        "line": "#2E3D39", "accent": "#52B9A4", "accent2": "#6CCDB9", "accent3": "#F0CC6B",
        "ok": "#52B9A4", "warn": "#F0CC6B", "err": "#E58A8A",
        "text": "#E8F1ED", "muted": "#9BB0A9", "white": "#E8F1ED", "log_text": "#C6DCD4",
        "title": "FIREFLY NIGHT", "subtitle": "晚安，开拓者",
        "tagline": "夜色正好  ·  让每一粒萤光，都落在该去的地方",
        "banner": [
            "✦   F I R E F L Y   N I G H T   ✦",
            "   夜色正好，把喜欢的光轻轻收进文件夹吧",
        ],
    },
}

THEME_ORDER = ("neon", "fresh", "tech", "vivid", "firefly", "firefly_night")
THEME_BY_LABEL = {PALETTES[k]["label"]: k for k in THEME_ORDER}
THEME_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NeonVideo" / "theme.txt"
THEME = "firefly_night"

# 按本地时间切换流萤主题的问候语：(起始时, 结束时, 问候, 时段意境)
GREETING_SLOTS = (
    (5, 11, "早上好", "晨光正好"),
    (11, 14, "中午好", "日色正暖"),
    (14, 18, "下午好", "午后风轻"),
    (18, 23, "晚上好", "暮色渐起"),
    (23, 5, "晚安", "夜色正好"),
)


def current_greeting(now: datetime | None = None) -> tuple[str, str]:
    """按小时返回流萤问候语与对应标语意境。"""
    hour = (now or datetime.now()).hour
    for start, end, word, mood in GREETING_SLOTS:
        if start < end and start <= hour < end:
            return word, mood
        if start > end and (hour >= start or hour < end):
            return word, mood
    return "晚上好", "暮色渐起"


# 流萤经典台词（官方出处见 README）
# 1~2、4~5：米游社官方 Wiki 开拓任务「上升的一切必将汇合」
#   https://bbs.mihoyo.com/sr/wiki/content/2803/detail
# 3：角色 PV「壳中萤火」官方发布文案 / 角色语音「闲谈·火萤」
#   https://m.bilibili.com/opus/944226415441608708
FIREFLY_QUOTES = (
    "愿我们，在清醒的现实再会。",
    "飞萤扑火，向死而生。",
    "但在那之前的每一个夜晚，它们的光芒会比星星更耀眼。",
    "愿你们的「开拓」之旅——永不终结。",
    "我梦见一片焦土，一株破土而生的新蕊，它迎着朝阳绽放，向我低语呢喃……",
)


def _load_theme() -> str:
    try:
        name = THEME_FILE.read_text(encoding="utf-8").strip()
        if name in PALETTES:
            return name
    except OSError:
        pass
    return "firefly_night"


def _save_theme(name: str):
    try:
        THEME_FILE.parent.mkdir(parents=True, exist_ok=True)
        THEME_FILE.write_text(name, encoding="utf-8")
    except OSError:
        pass


def set_theme(name: str) -> str:
    """切换全局配色变量，界面重建后即应用新主题。"""
    global THEME, DARK, HUD_STYLE, HUD_CUT, GRID_STEP, GRID
    global BG, BG_DEEP, PANEL, PANEL_ALT, LINE, CYAN, CYAN_DIM, PURPLE, PINK, SYS
    global GREEN, AMBER, TEXT, MUTED, WHITE, LOG_TEXT, TITLE_TEXT, SUBTITLE_TEXT, TAGLINE, BANNER
    global GOLD, SEC_SUB
    name = name if name in PALETTES else "neon"
    p = dict(PALETTES[name])
    THEME = name
    if name.startswith("firefly"):
        word, mood = current_greeting()
        p["subtitle"] = f"{word}，开拓者"
        if name == "firefly":
            p["tagline"] = f"{word}，开拓者  ·  萤火落处，光都被好好收起来"
            p["banner"] = [
                "✦   F I R E F L Y   ·   流萤同款   ✦",
                f"   {word}，开拓者。今天想把哪一段光收好？",
            ]
        else:
            p["tagline"] = f"{mood}  ·  让每一粒萤光，都落在该去的地方"
            p["banner"] = [
                "✦   F I R E F L Y   N I G H T   ✦",
                f"   {mood}，把喜欢的光轻轻收进文件夹吧",
            ]
    GOLD = p["accent3"]
    SEC_SUB = (blend(p["accent"], p["accent2"], 0.35) if not p["dark"] else p["accent2"]) \
        if p["style"] == "firefly" else p["accent2"]
    DARK = p["dark"]
    HUD_STYLE = p["style"]
    HUD_CUT = p["cut"]
    GRID_STEP = p["grid"]
    GRID = {
        "neon": "#0B1322", "fresh": "#EAF1F3", "tech": "#0E1F2C", "vivid": "#FDEBD9",
        "firefly": "#E6F2ED", "firefly_night": "#1D2725",
    }[name]
    BG = p["bg"]
    BG_DEEP = p["bg_deep"]
    PANEL = p["panel"]
    PANEL_ALT = p["panel_alt"]
    LINE = p["line"]
    CYAN = p["accent"]
    SYS = p["sys_color"]
    CYAN_DIM = blend(p["bg_deep"], p["accent"], 0.35)
    PURPLE = p["accent2"]
    PINK = p["err"]
    GREEN = p["ok"]
    AMBER = p["warn"]
    TEXT = p["text"]
    MUTED = p["muted"]
    WHITE = p["white"]
    LOG_TEXT = p["log_text"]
    TITLE_TEXT = p["title"]
    SUBTITLE_TEXT = p["subtitle"]
    TAGLINE = p["tagline"]
    BANNER = p["banner"]
    return name


FONT_UI = ("Microsoft YaHei UI", 13)
FONT_UI_B = ("Microsoft YaHei UI", 13, "bold")
FONT_TITLE = ("Bahnschrift", 30, "bold")
FONT_MONO = ("Consolas", 12)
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


set_theme(_load_theme())


# ============================================================================
# HUD 装饰控件：斜切角面板 / 流光进度条 / 脉冲状态灯
# ============================================================================
class HudFrame(tk.Frame):
    """带斜切角描边与角落刻线的战术面板。"""

    def __init__(self, master, accent: str | None = None, **kw):
        kw.setdefault("bg", PANEL)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, **kw)
        self.accent = accent or CYAN
        self.cut = max(0, int(HUD_CUT * UI_SCALE))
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
        style = HUD_STYLE
        cut = self.cut if style in ("hud", "tech") else 0
        if cut:
            pts = [cut, 1, w - 1, 1, w - 1, h - cut, w - cut, h - 1, 1, h - 1, 1, cut]
            c.create_polygon(pts, outline=blend(self.accent, LINE, 0.45), fill="", width=1, tags="hud")
            if style == "hud":
                c.create_line(cut, 1, cut + 28, 1, fill=self.accent, width=2, tags="hud")
                c.create_line(1, cut, 1, cut + 20, fill=self.accent, width=2, tags="hud")
                c.create_line(w - cut - 28, h - 1, w - cut, h - 1, fill=self.accent, width=2, tags="hud")
                c.create_line(w - 1, h - cut - 20, w - 1, h - cut, fill=self.accent, width=2, tags="hud")
            else:  # tech：精密仪表刻度
                c.create_line(cut, 1, w - 1, 1, fill=self.accent, width=1, tags="hud")
                for i in range(4):
                    x = w - 20 - i * 8
                    c.create_line(x, h - 1, x, h - (7 if i == 0 else 4),
                                  fill=self.accent, width=1, tags="hud")
        else:
            c.create_rectangle(1, 1, w - 2, h - 2, outline=LINE, width=1, tags="hud")
            c.create_line(1, 2, min(w - 2, 60), 2,
                          fill=self.accent, width=3 if style == "pop" else 2, tags="hud")
            if style == "pop":
                c.create_rectangle(w - 34, 1, w - 2, 4, fill=PURPLE, outline="", tags="hud")
            elif style == "firefly":
                # 青绿细线 + 极小面积萤黄点缀，像兔子结那样只点一下
                c.create_line(1, 2, min(w - 2, 84), 2, fill=CYAN_DIM, width=2, tags="hud")
                c.create_oval(w - 18, 6, w - 12, 12, fill=GOLD, outline="", tags="hud")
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

    def __init__(self, master, text: str, command=None, accent: str | None = None,
                 width: int = 180, height: int = 40, primary: bool = False):
        super().__init__(master, width=int(width * UI_SCALE), height=int(height * UI_SCALE),
                         bg=BG, highlightthickness=0, bd=0)
        self.text = text
        self.command = command
        self.accent = accent or CYAN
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
        cut = max(0, int((min(HUD_CUT, 10) if HUD_STYLE in ("hud", "tech") else 0) * UI_SCALE))
        accent = MUTED if self.disabled else self.accent
        firefly_primary = HUD_STYLE == "firefly" and self.primary and not self.disabled
        if firefly_primary:
            fill = blend(accent, WHITE, 0.12) if self.hover else accent
            outline = fill
            fg = BG if DARK else WHITE
        elif DARK:
            fill = PANEL_ALT if self.disabled else blend(
                BG_DEEP, accent, 0.28 if self.hover else (0.20 if self.primary else 0.10))
            outline = blend(LINE, accent, 0.3 if self.disabled else (1.0 if self.hover else 0.75))
            fg = MUTED if self.disabled else (WHITE if self.primary else blend(TEXT, accent, 0.35))
        else:
            if self.primary and not self.disabled:
                fill = blend(accent, WHITE, 0.12 if self.hover else 0.0)
                outline = fill
                fg = WHITE
            else:
                fill = PANEL_ALT if self.disabled else blend(
                    PANEL, accent, 0.18 if self.hover else 0.07)
                outline = LINE if self.disabled else blend(LINE, accent, 0.6 if self.hover else 0.32)
                fg = MUTED if self.disabled else blend(TEXT, accent, 0.45)
        if HUD_STYLE == "firefly":
            # 流萤官方感：柔角切边 + 萤黄丝带与星芒点缀，悬停时泛起萤光
            r = max(6, int(9 * UI_SCALE))
            pts = [r, 1, w - 1 - r, 1, w - 1, r, w - 1, h - 1 - r,
                   w - 1 - r, h - 1, r, h - 1, 1, h - 1 - r, 1, r]
            self.create_polygon(pts, fill=fill, outline=outline,
                                width=2 if self.primary else 1)
            if not self.disabled:
                self.create_line(r + 6, 3, w - r - 6, 3,
                                 fill=blend(fill, WHITE if DARK else GOLD, 0.45), width=1)
                if firefly_primary:
                    # 萤黄小丝带（像兔子结的垂尾）+ 星芒
                    self.create_rectangle(7, r, 11, h - r, fill=GOLD, outline="")
                    cx, cy, rr = w - 24, h / 2, max(5, int(6 * UI_SCALE))
                    self.create_polygon(
                        [cx, cy - rr, cx + rr * 0.28, cy - rr * 0.28, cx + rr, cy,
                         cx + rr * 0.28, cy + rr * 0.28, cx, cy + rr,
                         cx - rr * 0.28, cy + rr * 0.28, cx - rr, cy,
                         cx - rr * 0.28, cy - rr * 0.28],
                        fill=GOLD, outline="")
                elif self.hover:
                    self.create_oval(w - 20, h / 2 - 3, w - 14, h / 2 + 3,
                                     fill=blend(fill, GOLD, 0.65), outline="")
        elif cut:
            pts = [cut, 1, w - 1, 1, w - 1, h - cut, w - cut, h - 1, 1, h - 1, 1, cut]
            self.create_polygon(pts, fill=fill, outline=outline, width=2 if self.primary else 1)
            self.create_line(cut, 1, cut + 22, 1, fill=accent, width=2)
            self.create_line(w - cut - 22, h - 1, w - cut, h - 1, fill=accent, width=2)
        else:
            self.create_rectangle(1, 1, w - 2, h - 2, fill=fill,
                                  outline=outline, width=2 if self.primary else 1)
            if HUD_STYLE == "pop" and self.primary and not self.disabled:
                self.create_rectangle(1, h - 4, w - 2, h - 2, fill=PURPLE, outline="")
        self.create_text(w / 2 - (8 if firefly_primary else 0), h / 2, text=self.text, fill=fg,
                         font=("Microsoft YaHei UI", 13 if HUD_STYLE == "firefly" else 11, "bold"),
                         tags="label")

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
            if HUD_STYLE == "firefly":
                # 墨绿 → 青绿的方向性渐变，萤黄只做最前端的一点萤光
                steps = max(2, min(40, bar_w // 6))
                for i in range(steps):
                    x0 = 2 + bar_w * i / steps
                    x1 = 2 + bar_w * (i + 1) / steps + 1
                    self.create_rectangle(x0, 2, x1, h - 3,
                                          fill=blend(CYAN, PURPLE, i / max(steps - 1, 1)),
                                          outline="")
                self.create_rectangle(2 + bar_w - 3, 2, 2 + bar_w, h - 3, fill=GOLD, outline="")
            else:
                color = GREEN if self.value >= 1.0 else CYAN if self.value < 0.85 else PURPLE
                self.create_rectangle(2, 2, 2 + bar_w, h - 3,
                                      fill=blend(BG_DEEP, color, 0.42 if DARK else 0.82), outline="")
                self.create_rectangle(2, 2, 2 + bar_w, 5, fill=color, outline="")
                if self.value < 1.0 and DARK:
                    glow_x = 2 + int(bar_w * self.phase)
                    self.create_line(glow_x, 6, glow_x, h - 4, fill=WHITE, width=2)
                if DARK:
                    self.create_line(2 + bar_w, 1, 2 + bar_w, h - 2, fill=color, width=2)
        if DARK and HUD_STYLE != "firefly":
            # 分段刻度
            for i in range(1, 20):
                x = int(w * i / 20)
                self.create_line(x, h - 7, x, h - 2, fill=blend(LINE, CYAN, 0.25), width=1)
        pct = f"{int(self.value * 100):3d}%"
        if HUD_STYLE == "firefly":
            pct_fg = (BG if DARK else TEXT) if self.value > 0.88 else MUTED
        else:
            pct_fg = WHITE if (not DARK and self.value > 0.88) else (TEXT if self.value >= 1 else MUTED)
        self.create_text(w - 10, h / 2, text=f"{pct}  {self.label}", anchor="e",
                         fill=pct_fg, font=FONT_MONO)


class HudEntry(tk.Frame):
    """带霓虹聚焦边框的输入框。"""

    def __init__(self, master, label: str, default: str = "", mono: bool = False,
                 placeholder: str = "", browse: bool = False, is_file: bool = False,
                 accent: str | None = None, inline: bool = False):
        super().__init__(master, bg=PANEL)
        self.accent = accent or CYAN
        self.browse = browse
        self.is_file = is_file
        self.placeholder = placeholder
        self.var = tk.StringVar(value=default)
        if inline:
            row = tk.Frame(self, bg=PANEL)
            row.pack(fill="x", pady=(5, 0))
            holder = tk.Frame(row, bg=PANEL, width=int(204 * UI_SCALE))
            holder.pack(side="left", fill="y")
            holder.pack_propagate(False)
            tk.Label(holder, text=label, bg=PANEL, fg=MUTED,
                     font=FONT_UI_B, anchor="w").pack(fill="x")
        else:
            tk.Label(self, text=label, bg=PANEL, fg=MUTED, font=FONT_UI_B, anchor="w").pack(fill="x")
            row = tk.Frame(self, bg=PANEL)
            row.pack(fill="x", pady=(3, 0))
        self.outline = tk.Frame(row, bg=LINE, padx=1, pady=1)
        self.outline.pack(fill="x", side="left", expand=True)
        self.entry = tk.Entry(
            self.outline, textvariable=self.var, bg=BG_DEEP, fg=TEXT,
            insertbackground=CYAN, relief="flat", bd=0,
            font=FONT_MONO if mono else FONT_UI,
            highlightthickness=0,
        )
        self.entry.pack(fill="x", ipady=6, padx=9)
        if placeholder:
            self.entry.insert(0, placeholder)
            self.entry.configure(fg=MUTED)
            self.entry.bind("<FocusIn>", self._focus_in)
            self.entry.bind("<FocusOut>", self._focus_out)
        else:
            self.entry.bind("<FocusIn>", lambda e: self.outline.configure(bg=accent))
            self.entry.bind("<FocusOut>", lambda e: self.outline.configure(bg=LINE))
        if browse:
            btn = NeonButton(row, "选择", command=self._choose, accent=PURPLE, width=86, height=40)
            btn.pack(side="right", padx=(8, 0))

    def set_placeholder(self, text: str):
        """更新灰字提示；当前仍是旧提示或空时才替换，不覆盖用户输入。"""
        old = self.placeholder
        self.placeholder = text
        if self.var.get() == old or not self.var.get().strip():
            self.var.set(text)
            self.entry.configure(fg=MUTED)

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

    def set_value(self, value: str):
        """恢复输入内容，并按占位符规则同步文字颜色。"""
        self.var.set(value)
        if self.placeholder:
            is_ph = value == self.placeholder
            self.entry.configure(fg=MUTED if is_ph else TEXT)
            self.outline.configure(bg=LINE)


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
        self.root.title(f"{TITLE_TEXT}  //  {SUBTITLE_TEXT}")
        win_w, win_h = int(1120 * UI_SCALE), int(660 * UI_SCALE)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2 - int(20 * UI_SCALE))
        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(int(1000 * UI_SCALE), int(600 * UI_SCALE))
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self._lamp_after: str | None = None
        self._ff_after: str | None = None
        self._greet_after: str | None = None
        self._quote_after: str | None = None
        self._last_quote: str | None = None
        self._set_icon()
        self._apply_ttk_style()

        self.q: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.running = False
        self.active_procs: list[subprocess.Popen] = []
        self.proc_lock = threading.Lock()
        self._orig_subprocess_run = vd.subprocess.run
        self.start_time = 0.0
        self.log_lines: list[tuple[str, str]] = []
        self.outer: tk.Frame | None = None

        self._build_background()
        self._build_ui()
        self._poll_queue()
        self._scan_engines()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _apply_ttk_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Neon.TCombobox",
            fieldbackground=BG_DEEP, background=BG_DEEP, foreground=TEXT,
            selectbackground=blend(BG_DEEP, CYAN, 0.35 if DARK else 0.18),
            selectforeground=TEXT if DARK else WHITE,
            bordercolor=LINE, arrowcolor=CYAN, padding=6,
        )
        style.map(
            "Neon.TCombobox",
            fieldbackground=[("readonly", BG_DEEP), ("active", PANEL_ALT)],
            foreground=[("readonly", TEXT)],
            arrowcolor=[("active", PURPLE)],
        )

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
            if GRID_STEP:
                for x in range(0, w, GRID_STEP):
                    bg.create_line(x, 0, x, h, fill=GRID, width=1)
                for y in range(0, h, GRID_STEP):
                    bg.create_line(0, y, w, y, fill=GRID, width=1)
            if HUD_STYLE == "hud":
                bg.create_polygon([w - 260, 0, w, 0, w, 190],
                                  fill=blend(BG, PURPLE, 0.08), outline="")
                bg.create_polygon([0, h - 160, 200, h, 0, h],
                                  fill=blend(BG, CYAN, 0.06), outline="")
            elif HUD_STYLE == "tech":
                bg.create_polygon([w - 340, 0, w, 0, w, 260],
                                  fill=blend(BG, CYAN, 0.07), outline="")
                for y in range(0, h, 36):
                    bg.create_line(0, y, w, y, fill=blend(BG, CYAN, 0.04), width=1)
            elif HUD_STYLE == "pop":
                bg.create_oval(w - 150, -70, w + 60, 140, fill=blend(BG, AMBER, 0.22), outline="")
                bg.create_oval(-80, h - 150, 110, h + 40, fill=blend(BG, CYAN, 0.16), outline="")
                bg.create_oval(w - 60, h - 90, w + 40, h + 10, fill=blend(BG, PURPLE, 0.12), outline="")
            elif HUD_STYLE == "firefly":
                # 墨炭黑细侧栏（披肩/头箍）+ 会轻轻浮动的萤火虫光点
                rail = "#22292A" if not DARK else "#101615"
                bg.create_rectangle(0, 0, 8, h, fill=rail, outline="")
                bg.create_oval(w - 150, -80, w + 60, 130,
                               fill=blend(BG, GOLD, 0.10 if not DARK else 0.07), outline="")
                bg.create_oval(-80, h - 160, 110, h + 40,
                               fill=blend(BG, PURPLE, 0.08 if not DARK else 0.05), outline="")
                self._ff_dots = []
                for fx, fy in ((w - 78, 92), (w - 170, 140), (54, h - 110),
                               (w - 120, h - 70), (96, 118)):
                    r = 3
                    bg.create_oval(fx - r * 2, fy - r * 2, fx + r * 2, fy + r * 2,
                                   fill=blend(BG, GOLD, 0.16), outline="")
                    dot = bg.create_oval(fx - r, fy - r, fx + r, fy + r,
                                         fill=GOLD, outline="", tags="ff_dot")
                    self._ff_dots.append((dot, fx, fy, r, fx * 0.017 + fy * 0.011))
                if not getattr(self, "_ff_after", None):
                    self._animate_fireflies()
            else:
                bg.create_rectangle(0, 0, w, 4, fill=blend(BG, CYAN, 0.18), outline="")

        bg.bind("<Configure>", draw)
        self._draw_bg = draw

    # ------------------------------------------------------------------
    # 主布局
    # ------------------------------------------------------------------
    def _build_ui(self, start_anim: bool = True):
        outer = tk.Frame(self.root, bg=BG)
        outer.place(relx=0.5, rely=0.5, anchor="center", relwidth=1.0, relheight=1.0)
        self.outer = outer

        # 顶部标题 HUD：第一行标题 + 配色切换，第二行标语 + 状态灯
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", padx=18, pady=(14, 6))
        title_row = tk.Frame(header, bg=BG)
        title_row.pack(fill="x")
        title_col = tk.Frame(title_row, bg=BG)
        title_col.pack(side="left")
        if HUD_STYLE == "firefly":
            # 流萤标志性萤黄蝴蝶结徽记 + 星穹风格宽字距标题
            s = int(34 * UI_SCALE)
            emblem = tk.Canvas(title_col, width=s, height=s, bg=BG, highlightthickness=0)
            emblem.pack(side="left", padx=(0, int(10 * UI_SCALE)))
            c = s / 2
            emblem.create_oval(2, 2, s - 2, s - 2, fill=blend(BG, GOLD, 0.16 if not DARK else 0.10), outline="")
            emblem.create_oval(c - 13, c - 6, c - 2, c + 5, fill=GOLD, outline="")
            emblem.create_oval(c + 2, c - 6, c + 13, c + 5, fill=GOLD, outline="")
            emblem.create_polygon([c - 3, c + 1, c + 3, c + 1, c + 8, s - 4, c + 2, s - 6],
                                  fill=GOLD, outline="")
            emblem.create_polygon([c - 3, c + 1, c + 3, c + 1, c - 8, s - 4, c - 2, s - 6],
                                  fill=GOLD, outline="")
            emblem.create_oval(c - 3, c - 3, c + 3, c + 3,
                               fill=blend(GOLD, WHITE, 0.4), outline="")
            emblem.create_text(s - 5, 6, text="✦", fill=GOLD,
                               font=("Segoe UI Symbol", int(9 * UI_SCALE)), anchor="ne")
            title_text = "F I R E F L Y"
            sub_text = f"  ✦  流萤 · {SUBTITLE_TEXT}"
        else:
            title_text = TITLE_TEXT
            sub_text = ("  //  " if DARK else "  ·  ") + SUBTITLE_TEXT
        tk.Label(title_col, text=title_text, bg=BG, fg=CYAN,
                 font=("Bahnschrift", 30, "bold")).pack(side="left")
        self.sub_title_label = tk.Label(title_col, text=sub_text, bg=BG, fg=TEXT,
                                        font=("Microsoft YaHei UI", 18, "bold"))
        self.sub_title_label.pack(side="left", pady=(7, 0))

        # 配色切换器
        theme_col = tk.Frame(title_row, bg=BG)
        theme_col.pack(side="right", pady=(12, 0))
        tk.Label(theme_col, text="配色", bg=BG, fg=MUTED, font=FONT_UI_B).pack(side="left", padx=(16, 6))
        self.theme_var = tk.StringVar(value=PALETTES[THEME]["label"])
        theme_combo = ttk.Combobox(
            theme_col, textvariable=self.theme_var,
            values=[PALETTES[k]["label"] for k in THEME_ORDER],
            state="readonly", style="Neon.TCombobox", font=FONT_UI, width=23,
        )
        theme_combo.pack(side="left")
        theme_combo.bind("<<ComboboxSelected>>", self._on_theme_change)

        sub_row = tk.Frame(header, bg=BG)
        sub_row.pack(fill="x", pady=(2, 0))
        self.tagline_label = tk.Label(sub_row, text=TAGLINE, bg=BG, fg=MUTED,
                                      font=FONT_UI if HUD_STYLE == "firefly" else FONT_MONO)
        self.tagline_label.pack(side="left")
        status_col = tk.Frame(sub_row, bg=BG)
        status_col.pack(side="right")
        self.lamp = tk.Canvas(status_col, width=20, height=20, bg=BG, highlightthickness=0)
        self.lamp.pack(side="left", padx=(0, 8))
        self.status_label = tk.Label(status_col, text="系统就绪 / STANDBY", bg=BG,
                                     fg=GREEN, font=FONT_UI_B)
        self.status_label.pack(side="left")

        # 主体容器
        main = tk.Frame(outer, bg=BG)
        main.pack(fill="both", expand=True, padx=18, pady=(4, 8))

        # 左右分栏（按权重分配，保证右侧日志区始终有足够宽度）
        main.columnconfigure(0, weight=12)
        main.columnconfigure(1, weight=10)
        main.rowconfigure(0, weight=1)

        sec_pfx = "✦  " if HUD_STYLE == "firefly" else ""
        # 左侧：任务配置
        left = HudFrame(main, accent=CYAN)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        body = left.body
        body.configure(width=560)
        sec01 = tk.Frame(body, bg=PANEL)
        sec01.pack(fill="x", pady=(0, 10))
        tk.Label(sec01, text=f"{sec_pfx}01  //  任务参数", bg=PANEL, fg=CYAN,
                 font=("Microsoft YaHei UI", 14, "bold"), anchor="w").pack(side="left")
        mode_col = tk.Frame(sec01, bg=PANEL)
        mode_col.pack(side="right", padx=(0, 4))
        tk.Label(mode_col, text="下载模式", bg=PANEL, fg=MUTED,
                 font=FONT_UI_B).pack(side="left", padx=(0, 6))
        self.mode_var = tk.StringVar(value=MODE_VIDEO)
        mode_combo = ttk.Combobox(
            mode_col, textvariable=self.mode_var,
            values=[MODE_VIDEO, MODE_AUDIO], state="readonly",
            style="Neon.TCombobox", font=FONT_UI, width=18,
        )
        mode_combo.pack(side="left")
        mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        self.url = HudEntry(body, "视频或音乐网址  /  TARGET URL",
                            placeholder="粘贴 mp4 / m3u8 直链或 B站、YouTube 等播放页地址")
        self.url.pack(fill="x", pady=(0, 6))

        default_dir = str(Path.home() / "Videos")
        self.out_dir = HudEntry(body, "保存目录  /  OUTPUT PATH", default=default_dir, browse=True)
        self.out_dir.pack(fill="x", pady=(0, 6))

        self.filename = HudEntry(body, "自定义文件名（可选）  /  FILENAME",
                                 placeholder="留空则自动从标题推断")
        self.filename.pack(fill="x", pady=(0, 6))

        # 高级配置
        adv = tk.LabelFrame(body, text=f" {sec_pfx}02  //  登录态与防盗链  ", bg=PANEL, fg=SEC_SUB,
                            font=FONT_UI_B, bd=1, relief="flat", highlightbackground=LINE,
                            highlightthickness=1, labelanchor="nw")
        adv.pack(fill="x", pady=(2, 0))
        adv_inner = tk.Frame(adv, bg=PANEL)
        adv_inner.pack(fill="x", padx=12, pady=(10, 6))

        tk.Label(adv_inner, text="Cookie 来源", bg=PANEL, fg=MUTED, font=FONT_UI_B,
                 anchor="w").pack(fill="x")
        self.browser_var = tk.StringVar(value=BROWSERS[0][0])
        combo = ttk.Combobox(adv_inner, textvariable=self.browser_var,
                             values=[label for label, _ in BROWSERS], state="readonly",
                             style="Neon.TCombobox", font=FONT_UI)
        combo.current(0)
        combo.pack(fill="x", pady=(3, 5))
        combo.bind("<<ComboboxSelected>>", self._on_browser_change)

        self.cookie_file = HudEntry(adv_inner, "cookies.txt",
                                    browse=True, is_file=True, inline=True)
        self.cookie_file.pack(fill="x", pady=(0, 4))
        self.raw_cookie = HudEntry(adv_inner, "原始 Cookie", mono=True, inline=True,
                                   placeholder="SESSDATA=xxx; bili_jct=xxx")
        self.raw_cookie.pack(fill="x", pady=(0, 4))
        self.referer = HudEntry(adv_inner, "Referer", mono=True, inline=True,
                                placeholder="默认取视频网址所属站点")
        self.referer.pack(fill="x", pady=(0, 4))
        self.ua = HudEntry(adv_inner, "User-Agent", default=vd.UA, mono=True, inline=True)
        self.ua.pack(fill="x")

        # 操作按钮区
        actions = tk.Frame(body, bg=PANEL)
        actions.pack(fill="x", pady=(10, 2))
        start_label = "✦  开始捕获  /  START" if HUD_STYLE == "firefly" else "▶  开始捕获  /  START"
        self.start_btn = NeonButton(actions, start_label, command=self._start,
                                    accent=CYAN, width=268, height=52, primary=True)
        self.start_btn.pack(side="left")
        self.stop_btn = NeonButton(actions, "■  终止", command=self._stop,
                                   accent=PINK, width=112, height=52)
        self.stop_btn.pack(side="left", padx=(10, 0))
        self.stop_btn.set_disabled(True)
        self.open_btn = NeonButton(actions, "打开目录", command=self._open_folder,
                                   accent=PURPLE, width=130, height=52)
        self.open_btn.pack(side="right")

        # 右侧：进度与终端日志
        right = HudFrame(main, accent=PURPLE)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        rbody = right.body
        rbody.configure(width=440)
        tk.Label(rbody, text=f"{sec_pfx}03  //  实时状态", bg=PANEL, fg=SEC_SUB,
                 font=("Microsoft YaHei UI", 14, "bold"), anchor="w").pack(fill="x", pady=(0, 8))

        self.bar = EnergyBar(rbody, width=420, height=32)
        self.bar.pack(fill="x", pady=(0, 6))
        self.detail = tk.Label(rbody, text="等待任务指令...", bg=PANEL, fg=MUTED,
                               font=FONT_MONO, anchor="w", justify="left", wraplength=420)
        self.detail.pack(fill="x", pady=(0, 10))

        sec04 = tk.Frame(rbody, bg=PANEL)
        sec04.pack(fill="x", pady=(0, 6))
        tk.Label(sec04, text=f"{sec_pfx}04  //  终端输出", bg=PANEL, fg=CYAN,
                 font=("Microsoft YaHei UI", 14, "bold"), anchor="w").pack(side="left")
        if HUD_STYLE == "firefly":
            NeonButton(sec04, "✦ 换一句", command=self._next_quote,
                       accent=SEC_SUB, width=106, height=30).pack(side="right")
            # 流萤台词单独占一行，与终端日志完全隔开
            quote_wrap = tk.Frame(rbody, bg=LINE, padx=1, pady=1)
            quote_wrap.pack(fill="x", pady=(0, 6))
            self.quote_label = tk.Label(
                quote_wrap, text="", bg=BG_DEEP,
                fg=GOLD if DARK else blend(GOLD, TEXT, 0.58),
                font=("Microsoft YaHei UI", 12), anchor="w", justify="left",
                wraplength=420, padx=10, pady=7,
            )
            self.quote_label.pack(fill="x")
        else:
            self.quote_label = None
        log_wrap = tk.Frame(rbody, bg=LINE, padx=1, pady=1)
        log_wrap.pack(fill="both", expand=True)
        self.log = tk.Text(log_wrap, bg=BG_DEEP, fg=LOG_TEXT, font=FONT_MONO,
                           relief="flat", bd=0, wrap="word", state="disabled",
                           highlightthickness=0, padx=10, pady=8)
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("sys", foreground=SYS)
        self.log.tag_configure("ok", foreground=GREEN)
        self.log.tag_configure("err", foreground=PINK)
        self.log.tag_configure("warn", foreground=AMBER)
        self.log.tag_configure("dim", foreground=MUTED)
        self.log.tag_configure("info", foreground=LOG_TEXT)

        # 底部引擎状态栏
        footer = tk.Frame(outer, bg=BG)
        footer.pack(fill="x", padx=18, pady=(0, 10))
        self.engine_label = tk.Label(footer, text="", bg=BG, fg=MUTED, font=FONT_MONO, anchor="w")
        self.engine_label.pack(side="left")
        tk.Label(footer, text=f"仅供保存您有权保存的内容  ·  {TITLE_TEXT} v1.7",
                 bg=BG, fg=MUTED, font=FONT_MONO).pack(side="right")

        if start_anim:
            self._animate_lamp()
            self._schedule_timers()

    def _schedule_timers(self):
        """按分钟检查时段问候；流萤主题定时随机换一句台词。"""
        for attr in ("_greet_after", "_quote_after"):
            after_id = getattr(self, attr, None)
            if after_id:
                try:
                    self.root.after_cancel(after_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        self._greet_after = self.root.after(60000, self._refresh_greeting)
        if HUD_STYLE == "firefly":
            self._quote_after = self.root.after(60000, self._auto_quote)

    def _refresh_greeting(self):
        word, _mood = current_greeting()
        if THEME.startswith("firefly") and f"{word}，开拓者" != SUBTITLE_TEXT:
            set_theme(THEME)
            prefix = "  ✦  流萤 · " if HUD_STYLE == "firefly" else ("  //  " if DARK else "  ·  ")
            self.root.title(f"{TITLE_TEXT}  //  {SUBTITLE_TEXT}")
            self.sub_title_label.configure(text=prefix + SUBTITLE_TEXT)
            self.tagline_label.configure(text=TAGLINE)
            self._log(f"  ✦  时段问候已更新：{SUBTITLE_TEXT}", "sys")
        self._schedule_timers()

    def _auto_quote(self):
        self._next_quote()
        if HUD_STYLE == "firefly":
            self._quote_after = self.root.after(60000, self._auto_quote)

    def _show_quote(self):
        """把当前台词显示在专属行，不写入日志、不影响日志滚动位置。"""
        if self.quote_label is None:
            return
        if self._last_quote is None:
            self._last_quote = random.choice(FIREFLY_QUOTES)
        self.quote_label.configure(text=self._last_quote)

    def _next_quote(self, _event=None):
        """点击「换一句」或定时刷新：随机换一句覆写专属行，日志保持不变。"""
        if HUD_STYLE != "firefly" or self.quote_label is None:
            return
        choices = [q for q in FIREFLY_QUOTES if q != self._last_quote] or list(FIREFLY_QUOTES)
        self._last_quote = random.choice(choices)
        self.quote_label.configure(text=self._last_quote)

    def _animate_lamp(self):
        t = (time.monotonic() * 1.6) % 2
        color = AMBER if self.running else GREEN
        bright = 0.45 + 0.55 * abs(1 - t)
        base = BG if DARK else blend(BG, color, 0.22)
        self.lamp.delete("all")
        self.lamp.create_oval(3, 3, 15, 15, fill=blend(base, color, bright * 0.35),
                              outline=blend(base, color, 0.6), width=1)
        self.lamp.create_oval(6, 6, 12, 12, fill=blend(base, color, bright))
        self.bar.pulse()
        self._lamp_after = self.root.after(200, self._animate_lamp)

    def _animate_fireflies(self):
        """流萤主题：萤火虫光点缓慢浮动、明暗呼吸。"""
        try:
            t = time.monotonic()
            bg = self.bg_canvas
            for item, fx, fy, r, phase in getattr(self, "_ff_dots", []):
                dx = 6.0 * math.sin(t * 0.45 + phase)
                dy = 9.0 * math.cos(t * 0.32 + phase * 1.3)
                glow = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 1.1 + phase))
                bg.coords(item, fx + dx - r, fy + dy - r, fx + dx + r, fy + dy + r)
                bg.itemconfigure(item, fill=blend(BG, GOLD, glow))
            self._ff_after = self.root.after(280, self._animate_fireflies)
        except (tk.TclError, AttributeError):
            self._ff_after = None

    def _cancel_animations(self):
        for attr in ("_lamp_after", "_ff_after", "_greet_after", "_quote_after"):
            after_id = getattr(self, attr, None)
            if after_id:
                try:
                    self.root.after_cancel(after_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)

    def _on_theme_change(self, _event=None):
        name = THEME_BY_LABEL.get(self.theme_var.get())
        if not name or name == THEME:
            return
        set_theme(name)
        _save_theme(name)
        idle = not self.running
        if idle:
            self.log_lines.clear()
        self._rebuild_ui()
        if idle:
            self._print_banner(f"配色已切换：{PALETTES[name]['label']}")
        else:
            self._log(f"配色已切换：{PALETTES[name]['label']}", "sys")

    def _rebuild_ui(self):
        """切换配色时重建界面，保留输入内容、运行状态与日志。"""
        state = {
            attr: getattr(self, attr).var.get()
            for attr in ("url", "out_dir", "filename", "cookie_file", "raw_cookie", "referer", "ua")
        }
        state["browser"] = self.browser_var.get()
        state["mode"] = self.mode_var.get()
        state["bar_value"] = self.bar.value
        state["bar_label"] = self.bar.label
        state["detail_text"] = self.detail.cget("text")
        state["status_text"] = self.status_label.cget("text")
        state["engine_text"] = self.engine_label.cget("text")
        state["running"] = self.running

        self._cancel_animations()
        self._ff_dots = []
        if self.outer is not None:
            self.outer.destroy()
        self.root.title(f"{TITLE_TEXT}  //  {SUBTITLE_TEXT}")
        self.root.configure(bg=BG)
        self._apply_ttk_style()
        self._draw_bg()
        self._build_ui(start_anim=False)
        self._animate_lamp()
        self._schedule_timers()

        for attr, value in state.items():
            if attr in ("url", "out_dir", "filename", "cookie_file", "raw_cookie", "referer", "ua"):
                getattr(self, attr).set_value(value)
        self.browser_var.set(state["browser"])
        self.mode_var.set(state["mode"])
        self._sync_mode_hints()
        self.bar.set(state["bar_value"], state["bar_label"])
        self.detail.configure(text=state["detail_text"])
        self.status_label.configure(text=state["status_text"])
        self.engine_label.configure(text=state["engine_text"])
        self.start_btn.set_disabled(state["running"])
        self.stop_btn.set_disabled(not state["running"])

        # 按新主题重新着色状态文字
        if "失败" in state["detail_text"]:
            self.detail.configure(fg=PINK)
        elif "完成" in state["detail_text"]:
            self.detail.configure(fg=GREEN)
        elif state["running"]:
            self.detail.configure(fg=CYAN)
        else:
            self.detail.configure(fg=MUTED)
        if "失败" in state["status_text"]:
            self.status_label.configure(fg=PINK)
        elif state["running"]:
            self.status_label.configure(fg=AMBER)
        else:
            self.status_label.configure(fg=GREEN)

        for text, tag in list(self.log_lines):
            self._log(text, tag, record=False)

    def _sync_mode_hints(self):
        """按当前下载模式更新输入框的灰字提示，不覆盖已填内容。"""
        audio = self.mode_var.get() == MODE_AUDIO
        self.url.set_placeholder(
            "粘贴 mp3 / m4a 音乐直链，或视频网址（只取其中音轨）" if audio
            else "粘贴 mp4 / m3u8 直链或 B站、YouTube 等播放页地址"
        )
        self.filename.set_placeholder(
            "留空则自动从音乐标题推断" if audio else "留空则自动从标题推断"
        )

    def _on_mode_change(self, _event=None):
        self._sync_mode_hints()
        self._log(f"模式已切换：{self.mode_var.get()}", "sys")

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
        self._print_banner()
        if not ytdlp:
            self._log("未检测到 yt-dlp，播放页网址可能无法解析（建议 uv tool install yt-dlp）", "warn")
        if not ffmpeg:
            self._log("未检测到 ffmpeg，高清音视频合并与视频抽音轨将不可用", "warn")

    def _print_banner(self, note: str | None = None):
        for line in BANNER:
            self._log(line, "sys")
        self._log(f"  {TITLE_TEXT} ONLINE  //  MAX QUALITY LOCKED  //  v1.7", "ok")
        self._log("  在左侧输入视频或音乐网址，选好下载模式，点击「开始捕获」；右上角可随时切换配色", "dim")
        if note:
            self._log(note, "sys")
        self._show_quote()

    def _log(self, text: str, tag: str = "info", record: bool = True):
        if record:
            self.log_lines.append((text, tag))
            if len(self.log_lines) > 600:
                del self.log_lines[:len(self.log_lines) - 600]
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
                elif "完成" in line or "已保存" in line or "已保存音轨" in line or "逐字节" in line:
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
        self.root.after(80, self._poll_queue)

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
        if url == self.url.placeholder:
            url = ""
        if self.filename.get() == self.filename.placeholder:
            self.filename.var.set("")
        if not url or not out:
            messagebox.showwarning("缺少参数", "请填写网址和保存目录。", parent=self.root)
            return
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning("网址格式", "网址需要以 http:// 或 https:// 开头。", parent=self.root)
            return

        audio_only = self.mode_var.get() == MODE_AUDIO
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
        self.detail.configure(
            text="正在初始化任务，最佳音轨模式已锁定..." if audio_only
            else "正在初始化任务，最高画质模式已锁定...",
            fg=CYAN,
        )
        self.status_label.configure(text="捕获中 / CAPTURING", fg=AMBER)
        self.start_btn.set_disabled(True)
        self.stop_btn.set_disabled(False)
        self._log("=" * 58, "sys")
        self._log(f"TARGET  {url}", "sys")
        self._log(f"OUTPUT  {out}", "sys")
        self._log(f"COOKIE  {browser}  |  MODE  {'BEST AUDIO' if audio_only else 'MAX VIDEO'}", "sys")

        vd.subprocess.run = self._tracked_run
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = QueueWriter(self.q, "out")
        sys.stderr = QueueWriter(self.q, "err")

        def job():
            try:
                result = vd.download(
                    url, Path(out).expanduser(), filename=filename, cfg=cfg,
                    cookie_file=cookie_file, cookies_from_browser=browser,
                    audio_only=audio_only,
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
        self._cancel_animations()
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
