"""Sync Traditional Chinese <-> English lookup dictionary from Exiled Exchange 2 (MIT).

Source: https://github.com/Kvan7/Exiled-Exchange-2
License: MIT (Copyright (c) 2020 Alexander Drozdov)

Usage:
    py scripts/sync_zh.py
"""
import gzip
import json
import pathlib
import re
import unicodedata
import urllib.request

BASE_URL = "https://raw.githubusercontent.com/Kvan7/Exiled-Exchange-2/master/renderer/public/data/cmn-Hant"
OUT_PATH = pathlib.Path(__file__).resolve().parent.parent / "poe2price" / "data" / "zh.json.gz"
NUM_RE = re.compile(r"[+-]?\d[\d,]*(?:\.\d+)?")


def norm_zh(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text or ""))


def norm_mod(text: str) -> str:
    t = norm_zh(text)
    t = re.sub(r"(\d)\([\d.,+\-–—~]+\)", r"\1", t)
    return NUM_RE.sub("#", t)


def fetch_ndjson(filename: str):
    url = f"{BASE_URL}/{filename}"
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-price-tool/0.2"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8").strip()
            if line:
                yield json.loads(line)


def build_dictionary():
    names: dict[str, list] = {}
    for row in fetch_ndjson("items.ndjson"):
        zh = norm_zh(row.get("name", ""))
        ref = (row.get("refName") or "").strip()
        ns = (row.get("namespace") or "").strip()
        if not zh or not ref or not ns:
            continue
        cat = (row.get("craftable") or {}).get("category") or ""
        ubase = (row.get("unique") or {}).get("base") or ""
        entry = [ref, ns, cat, ubase]
        bucket = names.setdefault(zh, [])
        if entry not in bucket:
            bucket.append(entry)

    stats: dict[str, list] = {}
    for row in fetch_ndjson("stats.ndjson"):
        ref = (row.get("ref") or "").strip()
        ids = (row.get("trade") or {}).get("ids") or {}
        exp_ids = ids.get("explicit") or []
        imp_ids = ids.get("implicit") or []
        fra_ids = ids.get("fractured") or []
        enc_ids = ids.get("enchant") or []
        if not (exp_ids or imp_ids or fra_ids or enc_ids):
            continue
        for m in row.get("matchers") or []:
            s = m.get("string") or ""
            if not s:
                continue
            key = norm_mod(s)
            if not key:
                continue
            neg = 1 if m.get("negate") else 0
            entry = [ref, exp_ids, imp_ids, fra_ids, neg]
            bucket = stats.setdefault(key, [])
            if entry not in bucket:
                bucket.append(entry)

    return {"names": names, "stats": stats}


def main():
    print("Downloading cmn-Hant data from Exiled Exchange 2 (MIT)...")
    data = build_dictionary()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT_PATH, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Saved {OUT_PATH} ({size_kb:.1f} KB): {len(data['names'])} names, {len(data['stats'])} stat templates")


if __name__ == "__main__":
    main()
