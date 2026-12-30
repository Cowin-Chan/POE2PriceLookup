
import json,urllib.request,urllib.parse,time
BASE="https://poe.ninja/poe2/api/economy/exchange/current/overview"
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
        for typ in ("Currency","Fragments","Runes","SoulCores","Essences","Omens","UncutGems",
                    "Breach","Delirium","Expedition","Ritual",
                    "UniqueWeapons","UniqueArmours","UniqueAccessories","UniqueFlasks","UniqueJewels"):
            try:
                t=self._fetch(typ)
            except Exception:
                continue
            if name.lower() in t: return {**t[name.lower()],"type":typ}
        return None
