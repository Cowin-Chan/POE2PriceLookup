# POE2 Price Lookup（流亡黯道 2 國際服繁中查價工具）

![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Runtime%20Deps-Zero%20(Stdlib)-2ea44f?style=flat-square)
![Server](https://img.shields.io/badge/Server-POE2%20International-c8a86b?style=flat-square)

一個**零第三方執行依賴、輕量（單檔 `.exe` 僅 ~11 MB）**嘅《流亡黯道 2》國際服查價小幫手，專為**繁體中文遊戲介面**設計。

- **只讀剪貼簿與本機 OCR**：唔讀遊戲記憶體、唔注入、唔模擬按鍵點擊。
- **尊重官方限流**：撞到 429 乖乖等 `Retry-After`；遇到驗證擋板直接停止，唔繞過。

---

## 核心功能

| 功能 | 觸發方式 | 說明 |
|---|---|---|
| **單件物品查價** | 遊戲內滑鼠指住物品按 `Ctrl+C` | 通貨／傳奇查 `poe.ninja`（自動算整疊總價）；黃裝自動揀核心詞綴、85% 放寬查官方交易網，掛單太少自動放寬到 70%、太多自動加次要詞綴收緊 |
| **獎勵清單排序** | 打開祭壇／試煉／遠征畫面按 `F6` | 用 Windows 內建繁中 OCR 掃描畫面，辨識所有有行情物品＋堆疊數量（容許 1–2 個錯字），**由最貴排到最平** |
| **唔搶焦點懸浮卡** | 自動彈喺滑鼠附近 | 零依賴 `tkinter` 暗色半透明置頂卡片（Windows `WS_EX_NOACTIVATE`），唔會彈走遊戲焦點，可一鍵打開官方交易網 |
| **繁中↔英文詞庫** | 內建 `poe2price/data/zh.json.gz` | 整理自 Exiled Exchange 2（MIT），涵蓋 4,000+ 名稱與 5,000+ 詞綴模板（附字元集合容錯），新賽季一行指令同步 |
| **權重自動學習** | 背景記錄 `search_log.jsonl` | **唔寫死任何價錢**，累積真實搜尋樣本後動態調整各部位詞綴優先權重 |

---

## 快速開始

> [!IMPORTANT]
> 遊戲顯示模式請設為 **視窗（Windowed）** 或 **無邊框視窗（Windowed Fullscreen）**，懸浮卡先可以顯示喺遊戲畫面上面。

### 方式一：直接用單一 `.exe`（最方便）
1. 自行打包（見下方「打包 `.exe`」）或由 Releases 下載 `POE2PriceLookup.exe`。
2. **雙擊開啟**——畫面會彈出 5 秒啟動提示，之後喺背景待命：
   - `Ctrl+C`：查單件裝備／通貨
   - `F6`：掃描當前畫面獎勵清單並排序
3. **關閉程式**：按任意懸浮卡右上角嘅 **「退出」** 即可。

### 方式二：從原始碼執行
無需 `pip install` 任何執行套件，裝好 Python 3.10+ 即可：

```powershell
py -m poe2price --watch
```

---

## 常用指令參數

| 指令 | 用途 |
|---|---|
| `py -m poe2price --watch` | 啟動監聽模式（懸浮卡 + Console + `F6` OCR 掃描） |
| `py -m poe2price --watch --scan-key F7` | 自訂 OCR 掃描熱鍵（支援 `F2`～`F10`） |
| `py -m poe2price --watch --no-overlay` | 關閉懸浮卡，淨喺 Console 輸出 |
| `py -m poe2price --watch --no-scan` | 停用 `F6` 全域 OCR 熱鍵 |
| `py -m poe2price --league "<聯盟名>" --watch` | 指定查詢聯盟（預設 `Conquerors of Wraeclast`） |
| `py -m poe2price --scan-image shot.png` | 對指定截圖離線跑 OCR 獎勵排序 |
| `py -m poe2price --file item.txt` | 查指定文字檔入面嘅裝備 |
| `type item.txt \| py -m poe2price` | 由標準輸入查單件裝備 |

> [!TIP]
> - **官方交易網需要登入時**：設定環境變數 `POESESSID`（自己瀏覽器 Cookie，切勿分享俾任何人）。
> - **遊戲內按 `F6` 冇反應**：如果遊戲係以「系統管理員身分」執行，請同樣以系統管理員身分開啟本工具或終端機。
> - **OCR 提示未裝繁中辨識**：到 Windows 設定 → 時間與語言 → 語言，加入「中文（繁體）」。

---

## 運作架構

```mermaid
flowchart LR
    A["Ctrl+C 複製物品"] --> B["parser.py<br/>解析部位／屬性／詞綴"]
    B --> C["translate.py<br/>Exiled Exchange 2 繁轉英"]
    C --> D{"物品類型"}
    D -- "通貨 / 傳奇" --> E["ninja.py<br/>poe.ninja 行情快取"]
    D -- "黃裝 / 藍裝" --> F["affixes.py + trade.py<br/>核心詞綴 85%→70% 官方交易網"]
    G["F6 掃描獎勵畫面"] --> H["ocr.ps1<br/>Windows WinRT 本機 OCR"]
    H --> I["scanner.py<br/>重建行列＋模糊比對＋排序"]
    I --> E
    E --> J["overlay.py<br/>不搶焦點懸浮卡 + 交易網連結"]
    F --> J
```

---

## 維護與開發

### 更新繁中詞庫（新賽季／遊戲改版）
```powershell
py scripts/sync_zh.py
```
會由 [Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2) 同步最新 `cmn-Hant` 名稱與詞綴對照到 `poe2price/data/zh.json.gz`。

### 打包成單一 Windows `.exe`
```powershell
py -m pip install pyinstaller
py scripts/build_exe.py
```
產出位於 `dist/POE2PriceLookup.exe`（約 11 MB，已內嵌詞庫與 `ocr.ps1`）。打包版嘅快取、學習紀錄與日誌會存喺 `%APPDATA%\POE2PriceLookup`。

### 執行測試
```powershell
py tests/test_tool.py
```

---

## 隱私與安全

- **本機處理**：`F6` 截圖只喺本機用 Windows 內建 OCR 辨識，讀完立即刪除暫存檔，唔會上傳任何圖片。
- **唔污染剪貼簿**：`--watch` 只係確認複製內容屬於 POE2 物品時，先會做重複複製標記，唔會改動你平時複製嘅其他文字。
- **零侵入**：唔讀遊戲記憶體、唔修改遊戲檔案、唔自動發密語或交易。

---

## 致謝

- 繁體中文物品名稱與官方 Trade stat ID 對照資料來源：[Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2)（MIT License, Copyright (c) 2020 Alexander Drozdov）。
- 行情資料來源：[poe.ninja](https://poe.ninja/) 與 Path of Exile 2 官方交易網。
- 本工具為玩家自製，與 Grinding Gear Games 無關。
