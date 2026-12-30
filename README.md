# POE2 Price Tool (v0.3)

國際服繁中介面，Ctrl+C 即查價 + `F6` 畫面 OCR 獎勵清單排序。只讀剪貼簿／本機 OCR，唔郁遊戲、唔讀記憶體、被限流就等、唔繞過驗證。

## 用法 (Windows)
```
py -m poe2price --watch                   # Ctrl+C 查單件裝 + F6 掃描獎勵清單（懸浮卡 + console）
py -m poe2price --watch --scan-key F7     # 自訂 OCR 掃描熱鍵（支援 F2..F10）
py -m poe2price --watch --no-overlay      # 淨 console 輸出
py -m poe2price --watch --no-scan         # 停用 F6 掃描熱鍵
py -m poe2price --scan-image shot.png     # 對指定截圖跑 OCR 排序
py -m poe2price --file item.txt
type item.txt | py -m poe2price
```
交易網需要登入時，設定環境變數 `POESESSID`（自己瀏覽器 cookie，唔好分享）。
> **F6 掃描提示**：使用 Windows 內建繁中文字辨識（`Windows.Media.Ocr.OcrEngine`），截圖辨識完即刪除，唔上傳。若遊戲以系統管理員權限執行，終端機亦需以系統管理員身分執行先收到 `F6`。

## 更新繁中詞庫（新賽季／改版時）
```
py scripts/sync_zh.py
```
詞庫整理自 [Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2)（MIT 授權），會寫入 `poe2price/data/zh.json.gz`。

## 打包成單一 Windows `.exe`
```
py -m pip install pyinstaller
py scripts/build_exe.py
```
會產出 `dist/POE2PriceLookup.exe`（約 11 MB，已內嵌繁中詞庫同 `ocr.ps1`）。雙擊即自動啟動懸浮查價＋`F6` 掃描；快取同日誌會存喺 `%APPDATA%\POE2PriceLookup`。按懸浮卡右上角「退出」即可關閉程式。

## 設計
- Parser：繁中 + 英文物品文字（自動過濾基礎屬性、狀態旗標，支援 `(固定)`/`(已破裂)`/`(符文)` 等標籤）。
- 繁中對照（`translate.py`）：內建 Exiled Exchange 2（MIT）繁中↔英文名稱與官方 Trade stat ID 對照表，並附單數值字元集合容錯（`LOOSE`），繁中通貨／傳奇／黃裝可直接查國際服。
- 懸浮卡（`overlay.py`）：零依賴 `tkinter` 無邊框半透明置頂卡片，Windows 上套用 `WS_EX_NOACTIVATE` 唔會搶遊戲焦點，可點擊直接打開官方交易網連結，亦支援 `F6` OCR 獎勵排行榜顯示。
- 畫面 OCR 掃描（`ocr.ps1` + `scanner.py`）：按 `F6` 擷取滑鼠所在螢幕，用 Windows 內建 WinRT 繁中 OCR 重建行列、容許 1–2 字錯字模糊比對、擷取堆疊數量（如 `3x`），再依 `poe.ninja` 行情由最貴排到最平。
- 詞綴分級：按部位先驗揀 2–3 條核心詞綴，垃圾詞綴自動唔計。**冇寫死任何價錢。**
- 查價：通貨/傳奇用 poe.ninja 快取；黃裝用官方交易網，數值放寬 85%，
  掛單 <10 自動放寬到 70%，>200 自動加次要詞綴收緊，最多搜 2 次。
- 學習：每次搜尋記錄到 `data/search_log.jsonl`（詞綴、掛單數、最平價），
  累積樣本後自己量度邊條詞綴令掛單收窄/個價跳，更新分級權重。市場變，權重跟住變。
- 快取：10 分鐘（`data/cache.json`）。
- 輸出：最平 5 件、掛單總數、用咗邊幾條詞綴、未對照詞綴、交易網連結、信心高/中/低。

## 測試
```
py tests/test_tool.py
```

## 授權與致謝
- 繁中物品名稱與詞綴對照資料來源：[Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2)（MIT License, Copyright (c) 2020 Alexander Drozdov）。
