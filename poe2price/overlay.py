"""Zero-dependency tkinter floating overlay card for POE2 price results.

Uses WS_EX_NOACTIVATE on Windows so popping up the card never steals focus from the game.
"""
import sys
import tkinter as tk
import webbrowser

BG = "#14161a"
BORDER = "#c8a86b"
FG = "#ece9e2"
MUTED = "#9ba1ad"
ACCENT = "#f0c869"
BTN_BG = "#232833"
BTN_HL = "#2f3747"
CONF_COLOR = {"高": "#65c466", "中": "#f0b44c", "低": "#e06c75"}


def _apply_no_activate(win: tk.Toplevel):
    """Prevent the overlay window from stealing focus on Windows."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_NOACTIVATE = 0x08000000
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
        )
    except Exception:
        pass


class PriceOverlay:
    def __init__(self, root: tk.Tk, auto_hide_ms: int = 12000, on_quit=None):
        self.root = root
        self.auto_hide_ms = auto_hide_ms
        self._on_quit = on_quit
        self._hide_job = None
        self._trade_url = ""

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-alpha", 0.94)
        except Exception:
            pass
        self.win.configure(bg=BORDER)

        self.card = tk.Frame(self.win, bg=BG, padx=14, pady=11)
        self.card.pack(fill="both", expand=True, padx=1, pady=1)

        # Header row: title + confidence badge + quit + close button
        head = tk.Frame(self.card, bg=BG)
        head.pack(fill="x")
        self.title_lbl = tk.Label(
            head, text="", bg=BG, fg=ACCENT, font=("Microsoft JhengHei UI", 11, "bold"),
            anchor="w", justify="left", wraplength=250
        )
        self.title_lbl.pack(side="left", fill="x", expand=True)

        self.conf_lbl = tk.Label(
            head, text="", bg=BG, fg=MUTED, font=("Microsoft JhengHei UI", 9, "bold"), padx=6
        )
        self.conf_lbl.pack(side="left")

        close_btn = tk.Label(
            head, text="✕", bg=BG, fg=MUTED, font=("Segoe UI", 10), cursor="hand2", padx=4
        )
        close_btn.pack(side="right")
        close_btn.bind("<Button-1>", lambda _e: self.hide())

        if on_quit:
            quit_btn = tk.Label(
                head, text="退出", bg=BG, fg="#888e99", font=("Microsoft JhengHei UI", 8), cursor="hand2", padx=4
            )
            quit_btn.pack(side="right")
            quit_btn.bind("<Button-1>", lambda _e: on_quit())
            quit_btn.bind("<Enter>", lambda _e: quit_btn.configure(fg=CONF_COLOR["低"]))
            quit_btn.bind("<Leave>", lambda _e: quit_btn.configure(fg="#888e99"))

        self.sub_lbl = tk.Label(
            self.card, text="", bg=BG, fg=MUTED, font=("Microsoft JhengHei UI", 9),
            anchor="w", justify="left", wraplength=320
        )
        self.sub_lbl.pack(fill="x", pady=(1, 6))

        self.big_lbl = tk.Label(
            self.card, text="", bg=BG, fg=FG, font=("Microsoft JhengHei UI", 14, "bold"),
            anchor="w", justify="left", wraplength=320
        )
        self.big_lbl.pack(fill="x", pady=(0, 6))

        self.body_lbl = tk.Label(
            self.card, text="", bg=BG, fg=FG, font=("Microsoft JhengHei UI", 9),
            anchor="w", justify="left", wraplength=320
        )
        self.body_lbl.pack(fill="x")

        self.note_lbl = tk.Label(
            self.card, text="", bg=BG, fg=MUTED, font=("Microsoft JhengHei UI", 8),
            anchor="w", justify="left", wraplength=320
        )
        self.note_lbl.pack(fill="x", pady=(4, 0))

        self.link_btn = tk.Label(
            self.card, text="打開官方交易網 ↗", bg=BTN_BG, fg=ACCENT,
            font=("Microsoft JhengHei UI", 9, "bold"), padx=10, pady=5, cursor="hand2"
        )
        self.link_btn.bind("<Button-1>", lambda _e: self._open_trade())
        self.link_btn.bind("<Enter>", lambda _e: self.link_btn.configure(bg=BTN_HL))
        self.link_btn.bind("<Leave>", lambda _e: self.link_btn.configure(bg=BTN_BG))

        _apply_no_activate(self.win)

    def _open_trade(self):
        if self._trade_url and self._trade_url.startswith("https://www.pathofexile.com/trade2/"):
            webbrowser.open(self._trade_url)

    def _position_and_show(self):
        self.win.update_idletasks()
        w = max(340, self.win.winfo_reqwidth())
        h = self.win.winfo_reqheight()
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        # Anchor near cursor (offset right/down), clamped inside screen bounds
        px = self.root.winfo_pointerx() + 24
        py = self.root.winfo_pointery() + 18
        if px + w > sw - 16:
            px = max(16, self.root.winfo_pointerx() - w - 24)
        if py + h > sh - 48:
            py = max(16, sh - h - 48)
        self.win.geometry(f"{w}x{h}+{px}+{py}")
        self.win.deiconify()
        _apply_no_activate(self.win)
        self.win.attributes("-topmost", True)

    def _schedule_hide(self, ms: int):
        if self._hide_job is not None:
            try:
                self.root.after_cancel(self._hide_job)
            except Exception:
                pass
        self._hide_job = self.root.after(ms, self.hide)

    def hide(self):
        self._hide_job = None
        self.win.withdraw()

    def show_notice(self, title: str, big: str, body: str = "", ms: int = 5000):
        self._trade_url = ""
        self.link_btn.pack_forget()
        self.title_lbl.configure(text=title)
        self.conf_lbl.configure(text="")
        self.sub_lbl.configure(text="")
        self.big_lbl.configure(text=big, fg=ACCENT)
        self.body_lbl.configure(text=body)
        self.note_lbl.configure(text="按卡片右上角「退出」可關閉程式")
        self._position_and_show()
        self._schedule_hide(ms)

    def show_loading(self, item_name: str, base_name: str = ""):
        self._trade_url = ""
        self.link_btn.pack_forget()
        self.title_lbl.configure(text=item_name or "POE2 查價")
        self.conf_lbl.configure(text="")
        self.sub_lbl.configure(text=base_name if base_name and base_name != item_name else "")
        self.big_lbl.configure(text="查價中…", fg=MUTED)
        self.body_lbl.configure(text="")
        self.note_lbl.configure(text="")
        self._position_and_show()
        self._schedule_hide(30000)

    def show_result(self, item, r: dict):
        self._trade_url = r.get("trade_url") or ""
        conf = r.get("confidence") or ""
        self.title_lbl.configure(text=item.name or item.base)
        self.conf_lbl.configure(text=f"信心:{conf}" if conf else "", fg=CONF_COLOR.get(conf, MUTED))
        sub_parts = []
        if item.base and item.base != item.name:
            sub_parts.append(item.base)
        if r.get("source") == "poe.ninja" and r.get("name") and r["name"] != item.name:
            sub_parts.append(r["name"])
        self.sub_lbl.configure(text=" · ".join(sub_parts))

        body_lines = []
        note_lines = []
        if r.get("error") == "rate_limited":
            self.big_lbl.configure(text=f"交易網限流，等 {r.get('wait_seconds', 60)} 秒", fg=CONF_COLOR["低"])
        elif r.get("error") == "blocked":
            self.big_lbl.configure(text="交易網需要驗證（未繞過）", fg=CONF_COLOR["低"])
            note_lines.append(str(r.get("detail") or "請在瀏覽器登入後再試"))
        elif r.get("source") == "poe.ninja":
            pv = r.get("primaryValue")
            tv = r.get("total_value")
            st = r.get("stack", 1)
            self.big_lbl.configure(text=f"{pv:g} (poe.ninja)" if isinstance(pv, (int, float)) else str(pv), fg=FG)
            if st > 1 and isinstance(tv, (int, float)):
                body_lines.append(f"整疊 {st} 個 ≈ {tv:g}")
        elif r.get("empty_filters"):
            self.big_lbl.configure(text="未對照到交易網詞綴", fg=CONF_COLOR["中"])
            note_lines.append("已略過空搜尋，避免回傳唔相關裝備")
        else:
            listings = r.get("listings") or []
            if listings:
                cheapest = "、".join(f"{x.get('amount')} {x.get('currency')}" for x in listings[:4])
                self.big_lbl.configure(text=f"最平 {listings[0].get('amount')} {listings[0].get('currency')}", fg=FG)
                body_lines.append(f"最低開價：{cheapest}")
            else:
                self.big_lbl.configure(text="交易網冇相似掛單", fg=MUTED)
            body_lines.append(f"掛單：{r.get('total', 0)} 筆（放寬 {int((r.get('relax', 0.85)) * 100)}%，搜 {r.get('searches', 1)} 次）")
            if r.get("used"):
                note_lines.append("已用詞綴：" + " / ".join(r["used"][:3]))

        if r.get("unmatched"):
            note_lines.append("未對照到：" + " / ".join(r["unmatched"][:2]))
        if r.get("junk_ignored"):
            note_lines.append(f"已略過 {len(r['junk_ignored'])} 條次要/垃圾詞綴")

        self.body_lbl.configure(text="\n".join(body_lines))
        self.note_lbl.configure(text="\n".join(note_lines))

        if self._trade_url:
            self.link_btn.pack(anchor="w", pady=(8, 0))
        else:
            self.link_btn.pack_forget()

        self._position_and_show()
        self._schedule_hide(self.auto_hide_ms)

    def show_scan_result(self, r: dict):
        self._trade_url = ""
        self.link_btn.pack_forget()
        self.title_lbl.configure(text="畫面上最值錢的（OCR 掃描）")
        self.conf_lbl.configure(text="")
        self.sub_lbl.configure(text="由貴到平排序（poe.ninja 行情）")
        if not r.get("ok"):
            why = r.get("why", "")
            msg = {
                "no chinese": "Windows 冇裝繁中文字辨識（請喺系統語言加入繁體中文）",
                "nothing": "畫面上冇讀到認得嘅有行情物品",
                "no_prices": "暫時拎唔到 poe.ninja 行情，稍後再試",
                "no_dict": "搵唔到繁中詞庫，請先跑 py scripts/sync_zh.py",
            }.get(why, f"掃描失敗：{why or '未知錯誤'}")
            self.big_lbl.configure(text=msg, fg=CONF_COLOR["中"])
            self.body_lbl.configure(text="")
            un = r.get("unmatched") or []
            self.note_lbl.configure(text=("未對照到：" + "、".join(un[:4])) if un else "")
            self._position_and_show()
            self._schedule_hide(7000)
            return

        items = r.get("items") or []
        top = items[0]
        prefix0 = f"{top['count']}x " if top["count"] > 1 else ""
        self.big_lbl.configure(text=f"#1 {prefix0}{top['zh']}  ≈ {top['total_value']:g}", fg=FG)
        rows = []
        for idx, g in enumerate(items[:10], start=1):
            pfx = f"{g['count']}x " if g["count"] > 1 else ""
            rows.append(f"{idx}. {pfx}{g['zh']}  —  {g['total_value']:g}")
        self.body_lbl.configure(text="\n".join(rows))
        notes = []
        if len(items) > 10:
            notes.append(f"共辨識到 {len(items)} 樣（顯示前 10 貴）")
        un = r.get("unmatched") or []
        if un:
            notes.append("無行情/未認出：" + "、".join(un[:4]))
        self.note_lbl.configure(text="\n".join(notes))
        self._position_and_show()
        self._schedule_hide(max(self.auto_hide_ms, 16000))
