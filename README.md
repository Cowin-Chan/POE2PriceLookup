# POE2 Price Tool (v0.1)

國際服繁中介面，Ctrl+C 即查價。只讀剪貼簿，唔郁遊戲、唔讀記憶體、被限流就等、唔繞過驗證。

## 用法 (Windows)
```
py -m poe2price --watch        # 之後喺遊戲 Ctrl+C 件裝
py -m poe2price --file item.txt
type item.txt | py -m poe2price
```
交易網需要登入時，設定環境變數 `POESESSID`（自己瀏覽器 cookie，唔好分享）。

## 設計
- Parser：繁中 + 英文物品文字。
- 詞綴分級：按部位先驗揀 2–3 條核心詞綴，垃圾詞綴自動唔計。**冇寫死任何價錢。**
- 查價：通貨/傳奇用 poe.ninja 快取；黃裝用官方交易網，數值放寬 85%，
  掛單 <10 自動放寬到 70%，>200 自動加次要詞綴收緊，最多搜 2 次。
- 學習：每次搜尋記錄到 `data/search_log.jsonl`（詞綴、掛單數、最平價），
  累積樣本後自己量度邊條詞綴令掛單收窄/個價跳，更新分級權重。市場變，權重跟住變。
- 快取：10 分鐘（`data/cache.json`）。
- 輸出：最平 5 件、掛單總數、用咗邊幾條詞綴、未對照詞綴、信心高/中/低。

## 測試
```
py tests/test_tool.py
```

## 已知限制 (v0.1)
- 繁中詞綴→交易網 stat 對照靠 runtime 拎 `/data/stats` 英文模板配對；
  繁中詞綴未必配到，會喺結果標明「未對照到(未計)」並降信心。
  下一步：接 Exiled Exchange 2 (MIT) 繁中對照表。
- Overlay 懸浮卡未做，v0.1 係 console 輸出（--watch 模式）。
- 權重學習係粗略版（掛單收窄程度），要累積真實搜尋先準。
- poe.ninja primaryValue 單位跟 poe.ninja 定義，顯示時要留意。
