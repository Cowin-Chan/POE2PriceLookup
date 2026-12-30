
import re
from dataclasses import dataclass, field

@dataclass
class Affix:
    text: str
    values: list
    template: str  # numbers -> #
    kind: str = "explicit"  # explicit/implicit/enchant/rune

@dataclass
class Item:
    item_class: str = ""
    rarity: str = ""
    name: str = ""
    base: str = ""
    item_level: int = 0
    stack: int = 1
    affixes: list = field(default_factory=list)
    raw: str = ""
    @property
    def is_currency(self):
        return self.rarity.lower() in ("currency","通貨") or "currency" in self.item_class.lower() or "通貨" in self.item_class
    @property
    def is_unique(self):
        return self.rarity.lower() in ("unique","傳奇")

SEP="--------"
def _template(line):
    return re.sub(r"-?\d+(?:\.\d+)?", "#", line).strip()
def _values(line):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line)]

def parse(text):
    if not text or ("Item Class" not in text and "物品種類" not in text):
        return None
    it=Item(raw=text)
    sections=[s.strip().splitlines() for s in text.strip().split(SEP)]
    head=sections[0]
    for line in head:
        if ":" in line or "：" in line:
            k,v=re.split(r"[:：]",line,1); k,v=k.strip(),v.strip()
            if k in ("Item Class","物品種類"): it.item_class=v
            elif k in ("Rarity","稀有度"): it.rarity=v
            elif k in ("Stack Size","堆疊數量"):
                m=re.search(r"(\d+)",v); it.stack=int(m.group(1)) if m else 1
        elif line.strip():
            if not it.name: it.name=line.strip()
            elif not it.base: it.base=line.strip()
    if not it.base: it.base=it.name
    for sec in sections[1:]:
        for line in sec:
            line=line.strip()
            if not line: continue
            m=re.match(r"(Item Level|物品等級)[:：]\s*(\d+)",line)
            if m: it.item_level=int(m.group(2)); continue
            m=re.match(r"(Stack Size|堆疊數量)[:：]\s*(\d+)",line)
            if m: it.stack=int(m.group(2)); continue
            if re.match(r"(Requirements|需求|Level|等級|Str|Dex|Int|力量|敏捷|智慧)[:：]",line): continue
            kind="explicit"
            low=line.lower()
            if "(implicit)" in low or "（固有）" in line or "(固有)" in line: kind="implicit"
            elif "(enchant)" in low or "附魔" in line: kind="enchant"
            elif "(rune)" in low or "符文" in line and kind=="explicit": kind="rune"
            clean=re.sub(r"\s*\((implicit|enchant|rune)\)\s*$","",line,flags=re.I)
            clean=re.sub(r"\s*[（(](固有|附魔|符文)[）)]\s*$","",clean)
            if _values(clean):
                it.affixes.append(Affix(clean,_values(clean),_template(clean),kind))
    return it
