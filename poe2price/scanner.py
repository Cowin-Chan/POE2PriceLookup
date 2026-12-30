"""Screen OCR reward-list scanner for POE2 International Server.

Reconstructs OCR word boxes into rows/columns, matches Traditional Chinese item names
(with 1-2 character OCR typo tolerance), extracts stack counts, and ranks items from
most expensive to cheapest using poe.ninja rates.
"""
import json
import os
import pathlib
import re
import subprocess
import threading

from .translate import norm_zh

OCR_SCRIPT = pathlib.Path(__file__).resolve().parent / "ocr.ps1"
HAN_RE = re.compile(r"[\u4e00-\u9fff]")
BEFORE_CNT = re.compile(r"(\d{1,5})(?:[xX×*✕]|個|顆|張)?$")
AFTER_CNT = re.compile(r"^[(（]?[xX×*✕](\d{1,5})")
PREFIX_OK = re.compile(r"^\W*(獲得|獎勵|掉落|取得)\W*\d*\W*[xX×]?\W*$")
UNMATCHED_STACK = re.compile(r"^[\dlI|]{1,4}[xX×]\S")
FUZZY_SEG = re.compile(r"^(\W*[\dlI|]{0,5}\W*[xX×*✕]?\W*)([\u4e00-\u9fff]{2,})(.*)$")


def extract_count(before: str, after: str) -> int:
    m = BEFORE_CNT.search(before or "") or AFTER_CNT.search(after or "")
    return max(1, int(m.group(1))) if m else 1


def reconstruct_segments(lines) -> list[str]:
    """Group OCR word boxes [text, x, y, w, h] into horizontal rows and split columns."""
    words = []
    for line in lines or []:
        ws = line.get("w") or []
        if ws and not isinstance(ws[0], list):
            ws = [ws]
        for w in ws:
            if len(w) >= 5 and w[4] > 0:
                words.append(w)
    words.sort(key=lambda w: w[2] + w[4] / 2)

    rows = []
    for w in words:
        cy = w[2] + w[4] / 2
        row = next((r for r in rows[-12:] if abs(r[0] - cy) < 0.45 * min(r[1], w[4])), None)
        if row:
            row[2].append(w)
        else:
            rows.append([cy, w[4], [w]])

    segments = []
    for row in rows:
        cur = []
        for w in sorted(row[2], key=lambda item: item[1]):
            if cur and w[1] - (cur[-1][1] + cur[-1][3]) > 1.8 * max(w[4], cur[-1][4]):
                segments.append("".join(x[0] for x in cur))
                cur = []
            cur.append(w)
        if cur:
            segments.append("".join(x[0] for x in cur))
    return segments


def near_match(z: str, table: dict) -> str | None:
    """Fuzzy match an OCR-misread Chinese name (1-2 wrong chars or 1 missing char)."""
    n = len(z)
    if n < 3:
        return None
    short = [
        k for k in table
        if len(k) == n + 1 and any(k[:i] + k[i + 1:] == z for i in range(n + 1))
    ]
    if len(short) == 1:
        return short[0]
    cands = sorted(
        (sum(a != b for a, b in zip(z, k)), k)
        for k in table
        if len(k) == n
    )
    max_diff = 1 if n < 5 else 2
    if not cands or cands[0][0] > max_diff:
        return None
    if len(cands) > 1 and cands[1][0] == cands[0][0]:
        return None
    return cands[0][1]


def build_priced_table(translator, prices: dict) -> dict:
    """Map normalized Traditional Chinese names -> (zh_name, en_name, price_entry)."""
    translator._ensure_loaded()
    table = {}
    for zh_key, entries in translator.names.items():
        if len(zh_key) < 2:
            continue
        for ref, ns, _cat, _ubase in entries:
            if ns not in ("ITEM", "UNIQUE", "GEM"):
                continue
            p = prices.get(ref.lower())
            if p and p.get("primaryValue") is not None:
                table[zh_key] = (zh_key, ref, p)
                break
    return table


def scan_lines(lines, translator, ninja) -> dict:
    """Match OCR lines against priced POE2 items and sort most expensive first."""
    prices = ninja.all_prices() if ninja else {}
    if not prices:
        return {"ok": False, "source": "scan", "why": "no_prices", "items": [], "unmatched": []}
    table = build_priced_table(translator, prices)
    if not table:
        return {"ok": False, "source": "scan", "why": "no_dict", "items": [], "unmatched": []}

    segments = reconstruct_segments(lines)
    found = {}
    unmatched = []

    for seg in segments:
        t = norm_zh(seg)
        if len(HAN_RE.findall(t)) < 2:
            if UNMATCHED_STACK.match(t):
                unmatched.append(t[:24])
            continue

        hit = max((k for k in table if k in t), key=len, default=None)
        before = after = ""
        if hit:
            before, after = t.split(hit, 1)
            ok_leftover = (
                len(HAN_RE.findall(before + after)) == 0
                or (bool(PREFIX_OK.match(before)) and not HAN_RE.search(after))
            )
            if not ok_leftover:
                hit = None

        if not hit:
            m = FUZZY_SEG.match(t)
            if m:
                hit = near_match(m.group(2), table)
                before, after = m.group(1), m.group(3)
            if not hit:
                if UNMATCHED_STACK.match(t):
                    unmatched.append(t[:24])
                continue

        cnt = extract_count(before, after)
        zh_name, en_name, p = table[hit]
        unit_val = float(p.get("primaryValue") or 0)
        key = (zh_name, cnt)
        found[key] = {
            "zh": zh_name,
            "en": en_name,
            "count": cnt,
            "unit_value": unit_val,
            "total_value": round(unit_val * cnt, 2),
            "volume": p.get("volume") or 0,
            "type": p.get("type", ""),
        }

    if not found:
        return {
            "ok": False,
            "source": "scan",
            "why": "nothing",
            "items": [],
            "unmatched": unmatched[:8],
            "segments": len(segments),
        }

    ranked = sorted(found.values(), key=lambda x: -x["total_value"])
    return {
        "ok": True,
        "source": "scan",
        "items": ranked[:20],
        "unmatched": unmatched[:8],
        "segments": len(segments),
    }


class OcrWorker:
    """Persistent PowerShell WinRT OCR worker (Windows 10/11)."""

    def __init__(self, script_path=OCR_SCRIPT):
        self.script_path = pathlib.Path(script_path)
        self._proc = None
        self._lock = threading.Lock()
        self.ready = False
        self.why = ""
        self.lang = ""

    def _start(self) -> bool:
        if self._proc and self._proc.poll() is None:
            return self.ready
        ps = os.path.join(
            os.environ.get("SystemRoot", r"C:\Windows"),
            "System32", "WindowsPowerShell", "v1.0", "powershell.exe",
        )
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._proc = subprocess.Popen(
            [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.script_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            creationflags=creation,
        )
        line = self._proc.stdout.readline()
        if not line:
            self.ready = False
            self.why = "ocr worker failed to start"
            return False
        info = json.loads(line)
        self.ready = bool(info.get("ready"))
        self.lang = info.get("lang", "")
        self.why = info.get("why", "")
        return self.ready

    def read(self, target: str = "CAPTURE") -> dict:
        with self._lock:
            if not self._start():
                return {"ok": False, "why": self.why or "no reader"}
            try:
                self._proc.stdin.write(target + "\n")
                self._proc.stdin.flush()
                line = self._proc.stdout.readline()
                if not line:
                    self.stop()
                    return {"ok": False, "why": "stopped"}
                return json.loads(line)
            except Exception as e:
                self.stop()
                return {"ok": False, "why": str(e)[:120]}

    def stop(self):
        if self._proc:
            try:
                self._proc.kill()
            except Exception:
                pass
            self._proc = None
            self.ready = False
