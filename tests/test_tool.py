
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from poe2price.parser import parse
from poe2price.affixes import select,slot_of
from poe2price.engine import price_item
from poe2price.cache import Cache
from poe2price.learn import Learner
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
if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f(); print("PASS",f.__name__)
    print(f"{len(fns)} tests passed")
