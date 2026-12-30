
import json,urllib.request,urllib.parse,time
from concurrent.futures import ThreadPoolExecutor
BASE="https://poe.ninja/poe2/api/economy/exchange/current/overview"
EXCHANGE_TYPES=("Currency","Fragments","Runes","SoulCores","Essences","Omens","UncutGems",
                "Breach","Delirium","Expedition","Ritual")
UNIQUE_TYPES=("UniqueWeapons","UniqueArmours","UniqueAccessories","UniqueFlasks","UniqueJewels")
class Ninja:
    def __init__(self,league="Conquerors of Wraeclast",cache=None):
        self.league=league; self.cache=cache; self.tables={}
    def _fetch(self,typ):
        if typ in self.tables: return self.tables[typ]
        if self.cache:
            hit=self.cache.get(["ninja",self.league,typ])
            if hit: self.tables[typ]=hit; return hit
        url=BASE+"?"+urllib.parse.urlencode({"league":self.league,"type":typ})
        req=urllib.request.Request(url,headers={"User-Agent":"poe2-price-tool/0.1 (personal)"})
        with urllib.request.urlopen(req,timeout=20) as r: raw=json.load(r)
        items={i["id"]:i["name"] for i in raw.get("core",{}).get("items",[])}
        table={}
        for line in raw.get("lines",[]):
            name=items.get(line.get("id"))
            if name: table[name.lower()]={"name":name,"primaryValue":line.get("primaryValue"),
                                          "volume":line.get("volumePrimaryValue")}
        self.tables[typ]=table
        if self.cache: self.cache.put(["ninja",self.league,typ],table)
        return table
    def lookup(self,name):
        for typ in EXCHANGE_TYPES + UNIQUE_TYPES:
            try:
                t=self._fetch(typ)
            except Exception:
                continue
            if name.lower() in t: return {**t[name.lower()],"type":typ}
        return None
    def all_prices(self):
        """Return merged {lower_en_name: price_dict} across POE2 exchange categories."""
        merged={}
        def one(typ):
            try: return typ, self._fetch(typ)
            except Exception: return typ, {}
        with ThreadPoolExecutor(max_workers=5) as pool:
            for typ, t in pool.map(one, EXCHANGE_TYPES):
                for k, v in t.items():
                    if k not in merged:
                        merged[k]={**v,"type":typ}
        return merged
