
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
TAG_MAP={
    "implicit":"implicit","固定":"implicit","固定詞綴":"implicit","固有":"implicit",
    "enchant":"enchant","附魔":"enchant","汙染附魔":"enchant","污染附魔":"enchant",
    "rune":"rune","符文":"rune",
    "crafted":"crafted","工藝":"crafted","已工藝":"crafted",
    "fractured":"fractured","破裂":"fractured","已破裂":"fractured",
    "desecrated":"desecrated","褻瀆":"desecrated","已褻瀆":"desecrated",
}
FLAGS={
    "corrupted","twice corrupted","mirrored","unidentified","fractured item","sanctified","foil unique",
    "已汙染","已污染","雙重已汙染","已複製","未鑑定","破裂之物","已聖化","聖化的","貼模傳奇",
}
def _template(line):
    return re.sub(r"-?\d+(?:\.\d+)?", "#", line).strip()
def _values(line):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line)]

def parse(text):
    if not text or ("Item Class" not in text and "物品種類" not in text):
        return None
    text=text.replace("\r","")
    it=Item(raw=text)
    sections=[s.strip().splitlines() for s in text.strip().split(SEP)]
    head=sections[0]
    for line in head:
        if "無法使用" in line or "You cannot use this item" in line:
            continue
        if ":" in line or "：" in line:
            k,v=re.split(r"[:：]",line,1); k,v=k.strip(),v.strip()
            if k in ("Item Class","物品種類"): it.item_class=v
            elif k in ("Rarity","稀有度"): it.rarity=v
            elif k in ("Stack Size","堆疊數量"):
                m=re.search(r"([\d,]+)",v); it.stack=int(m.group(1).replace(",","")) if m else 1
        elif line.strip():
            if not it.name: it.name=line.strip()
            elif not it.base: it.base=line.strip()
    if not it.base: it.base=it.name
    for sec in sections[1:]:
        for line in sec:
            line=line.strip()
            if not line: continue
            if line.startswith("{") or (line.startswith("(") and line.endswith(")")): continue
            if line.lower() in FLAGS or re.sub(r"\s+","",line) in FLAGS: continue
            m=re.match(r"^(Item Level|物品等級)\s*[:：]\s*(\d+)",line)
            if m: it.item_level=int(m.group(2)); continue
            m=re.match(r"^(Stack Size|堆疊數量)\s*[:：]\s*([\d,]+)",line)
            if m: it.stack=int(m.group(2).replace(",","")); continue
            # Skip item property / requirement / note lines (e.g. Armour: 120, 物理傷害: 40-80, 品質: +20%)
            if re.match(r"^[^:：]{1,24}[:：]",line): continue
            line=re.sub(r"\s*[—–-]+\s*(無法變動的值|Unscalable Value)$","",line,flags=re.I)
            line=re.sub(r"\s*[（(](augmented|已增幅|已強化)[）)]$","",line,flags=re.I)
            kind="explicit"
            tm=re.search(r"\s*[（(]([^（）()]+)[）)]$",line)
            clean=line
            if tm:
                tag_key=re.sub(r"\s+","",tm.group(1)).lower()
                if tag_key in TAG_MAP:
                    kind=TAG_MAP[tag_key]
                    clean=line[:tm.start()].strip()
            if _values(clean):
                it.affixes.append(Affix(clean,_values(clean),_template(clean),kind))
    return it
