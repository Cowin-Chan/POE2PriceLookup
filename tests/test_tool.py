
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from poe2price.parser import parse
from poe2price.affixes import select,slot_of
from poe2price.engine import price_item
from poe2price.cache import Cache
from poe2price.learn import Learner
from poe2price.trade import Trade
from poe2price.translate import Translator
from poe2price.scanner import reconstruct_segments, scan_lines, extract_count
from samples import BOOTS_EN,GLOVES_ZH,CURRENCY,UNIQUE
import tempfile

def test_parse_en():
    it=parse(BOOTS_EN); assert it and it.name=="Doom Tread" and it.item_level==75
    assert slot_of(it)=="boots" and len(it.affixes)>=5
def test_parse_zh():
    it=parse(GLOVES_ZH); assert it and slot_of(it)=="gloves"
    slot,core,sec,junk=select(it)
    assert any("近戰" in a.text for a in core)
    assert any("擊殺" in a.text for a in junk)
def test_boots_core_junk():
    it=parse(BOOTS_EN); slot,core,sec,junk=select(it)
    assert any("Movement Speed" in a.text for a in core)
    assert any("Light Radius" in a.text for a in junk)
def test_currency_stack():
    it=parse(CURRENCY); assert it.is_currency and it.stack==3
class FakeNinja:
    def lookup(self,name):
        return {"name":"Divine Orb","primaryValue":365.0,"volume":1000,"type":"Currency"} if "Divine" in name else None
def test_ninja_path():
    r=price_item(parse(CURRENCY),ninja=FakeNinja())
    assert r["source"]=="poe.ninja" and r["total_value"]==1095.0
class FakeTrade:
    def __init__(self,totals): self.totals=totals; self.calls=[]
    def search(self,item,affixes,relax=0.85):
        self.calls.append((len(affixes),relax)); total=self.totals[len(self.calls)-1]
        return {"total":total,"listings":[{"amount":1,"currency":"chaos"}]*min(5,total),
                "used":[a.text for a in affixes],"unmatched":[]}
def test_loosen_when_few():
    ft=FakeTrade([3,40]); r=price_item(parse(BOOTS_EN),trade=ft)
    assert r["searches"]==2 and ft.calls[1][1]==0.70 and r["total"]==40
def test_tighten_when_many():
    ft=FakeTrade([5000,120]); r=price_item(parse(BOOTS_EN),trade=ft)
    assert r["searches"]==2 and ft.calls[1][0]>ft.calls[0][0]
def test_max_two_searches():
    ft=FakeTrade([1,1,1]); r=price_item(parse(BOOTS_EN),trade=ft); assert r["searches"]==2
def test_cache_ttl():
    with tempfile.TemporaryDirectory() as d:
        c=Cache(f"{d}/c.json",ttl=600); c.put(["x"],{"a":1}); assert c.get(["x"])=={"a":1}
        c2=Cache(f"{d}/c.json",ttl=-1); assert c2.get(["x"]) is None
def test_learner_records():
    with tempfile.TemporaryDirectory() as d:
        l=Learner(f"{d}/log.jsonl")
        for _ in range(3): l.record("boots",["#% increased Movement Speed"],50,[{"amount":1,"currency":"chaos"}])
        assert l.weights("boots")
def test_unique_parse():
    it=parse(UNIQUE); assert it.is_unique
def test_parser_skips_properties_and_tags():
    raw="""物品種類: 弓
稀有度: 稀有
風語
長弓
--------
品質: +20% (augmented)
物理傷害: 40-80
暴擊率: 7.5%
--------
物品等級: 78
--------
+20% 火焰抗性 (固定)
攻擊速度提高 15% (已破裂)
插槽中符文效果提高 10%
+15 力量 (符文)
已汙染
"""
    it=parse(raw); assert it and it.item_level==78
    texts=[a.text for a in it.affixes]
    assert not any("物理傷害" in t or "品質" in t or "暴擊率" in t for t in texts)
    by_text={a.text:a.kind for a in it.affixes}
    assert by_text["+20% 火焰抗性"]=="implicit"
    assert by_text["攻擊速度提高 15%"]=="fractured"
    assert by_text["插槽中符文效果提高 10%"]=="explicit"
    assert by_text["+15 力量"]=="rune"
    slot,core,sec,junk=select(it)
    selected=[a.text for a in core+sec]
    assert "攻擊速度提高 15%" in selected and "+15 力量" not in selected and "+20% 火焰抗性" not in selected
def test_stack_with_comma():
    raw="""物品種類: 可堆疊通貨
稀有度: 通貨
崇高石
--------
堆疊數量: 1,250/5,000
"""
    it=parse(raw); assert it and it.stack==1250
def test_utf8_cache_and_learner():
    with tempfile.TemporaryDirectory() as d:
        c=Cache(f"{d}/c.json",ttl=600); c.put(["繁中","神聖石"],{"名":"神聖石"})
        assert Cache(f"{d}/c.json",ttl=600).get(["繁中","神聖石"])=={"名":"神聖石"}
        l=Learner(f"{d}/log.jsonl")
        for _ in range(3): l.record("gloves",["全部近戰技能的等級 +#"],50,[{"amount":2,"currency":"divine"}])
        assert Learner(f"{d}/log.jsonl").weights("gloves")
def test_trade_empty_filters_and_range_avg():
    class MockTrade(Trade):
        def __init__(self): super().__init__(); self.sent=[]
        def stats(self): return {"adds # to # fire damage":"explicit.stat_fire"}
        def _req(self,url,payload=None):
            self.sent.append((url,payload))
            return {"id":"q1","total":5,"result":[]}
    mt=MockTrade()
    # Unmatched Chinese item must NOT send an empty-filter query
    r=price_item(parse(GLOVES_ZH),trade=mt)
    assert r["empty_filters"] is True and r["searches"]==1 and len(mt.sent)==0
    # Range mod uses average (10+20)/2 * 0.85 = 12.75 instead of max 20 * 0.85 = 17
    ring=parse("""Item Class: Rings
Rarity: Rare
Test Ring
Iron Ring
--------
Adds 10 to 20 Fire Damage
""")
    mt.search(ring,ring.affixes,relax=0.85)
    assert len(mt.sent)==1
    f0=mt.sent[0][1]["query"]["stats"][0]["filters"][0]
    assert f0["value"]["min"]==12.75
    # Unique fallback includes name and type even with empty stat filters
    mt.sent.clear()
    u=parse(UNIQUE)
    mt.search(u,u.affixes,relax=0.85)
    assert len(mt.sent)==1
    qb=mt.sent[0][1]["query"]
    assert qb["name"]=="Mist Whisper" and qb["type"]=="Makeshift Crossbow"
def test_zh_translator_and_trade_wiring():
    tr=Translator()
    assert tr.available
    assert tr.translate_name("神聖石")=="Divine Orb"
    assert tr.translate_name("崇高石")=="Exalted Orb"
    # Chinese currency -> translated to Divine Orb -> hits FakeNinja
    zh_div=parse("""物品種類: 可堆疊通貨
稀有度: 通貨
神聖石
--------
堆疊數量: 2/10
""")
    r=price_item(zh_div,ninja=FakeNinja(),translator=tr)
    assert r["source"]=="poe.ninja" and r["name"]=="Divine Orb" and r["total_value"]==730.0
    # Chinese rare gloves -> matched via Exiled Exchange 2 stat IDs (no /data/stats needed)
    class MockZhTrade(Trade):
        def __init__(self): super().__init__(translator=tr); self.sent=[]
        def stats(self): raise AssertionError("Should resolve Chinese mods from translator without /data/stats")
        def _req(self,url,payload=None):
            self.sent.append((url,payload))
            return {"id":"zhq1","total":25,"result":[]}
    mt=MockZhTrade()
    r2=price_item(parse(GLOVES_ZH),trade=mt,translator=tr)
    assert r2["source"]=="trade" and r2["total"]==25 and len(r2["used"])>=2
    assert r2["trade_url"].endswith("/zhq1")
def test_overlay_smoke():
    import tkinter as tk
    from poe2price.overlay import PriceOverlay
    root=tk.Tk(); root.withdraw()
    try:
        ov=PriceOverlay(root,auto_hide_ms=5000)
        ov.show_loading("神聖石")
        ov.show_result(parse(CURRENCY),{"source":"poe.ninja","name":"Divine Orb","primaryValue":365.0,"stack":3,"total_value":1095.0,"confidence":"高"})
        ov.show_result(parse(BOOTS_EN),{"source":"trade","total":12,"listings":[{"amount":2,"currency":"divine"}],"used":["30% increased Movement Speed"],"unmatched":[],"junk_ignored":[],"searches":1,"relax":0.85,"trade_url":"https://www.pathofexile.com/trade2/search/poe2/Test/abc","confidence":"中"})
        ov.show_scan_result({"ok":True,"source":"scan","items":[{"zh":"神聖石","en":"Divine Orb","count":2,"unit_value":365,"total_value":730}],"unmatched":[]})
        ov.show_scan_result({"ok":False,"source":"scan","why":"nothing","items":[],"unmatched":[]})
        ov.hide()
    finally:
        root.destroy()
def test_ocr_scanner_ranking_and_fuzzy():
    assert extract_count("3x","") == 3
    assert extract_count("","×5") == 5
    # Simulated OCR word boxes: two columns on row 1, plus a 1-char OCR typo on row 2
    lines=[
        {"w":[["2x",10,10,20,20],["神聖",32,10,40,20],["石",74,10,20,20],["10x",300,10,30,20],["崇高石",334,10,60,20]]},
        {"w":[["3x",10,50,20,20],["混沌",32,50,40,20],["右",74,50,20,20]]},  # typo: 混沌右 -> 混沌石
    ]
    segs=reconstruct_segments(lines)
    assert "2x神聖石" in segs and "10x崇高石" in segs
    class FakeBulkNinja:
        def all_prices(self):
            return {
                "divine orb":{"name":"Divine Orb","primaryValue":350.0,"volume":1000,"type":"Currency"},
                "exalted orb":{"name":"Exalted Orb","primaryValue":1.0,"volume":5000,"type":"Currency"},
                "chaos orb":{"name":"Chaos Orb","primaryValue":12.0,"volume":2000,"type":"Currency"},
            }
    r=scan_lines(lines,Translator(),FakeBulkNinja())
    assert r["ok"] is True and len(r["items"])==3
    assert r["items"][0]["zh"]=="神聖石" and r["items"][0]["total_value"]==700.0
    assert r["items"][1]["zh"]=="混沌石" and r["items"][1]["count"]==3 and r["items"][1]["total_value"]==36.0
    assert r["items"][2]["zh"]=="崇高石" and r["items"][2]["count"]==10 and r["items"][2]["total_value"]==10.0
if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f(); print("PASS",f.__name__)
    print(f"{len(fns)} tests passed")
