
import json,urllib.request,urllib.error,urllib.parse,time,re
API="https://www.pathofexile.com/api/trade2"
class RateLimited(Exception):
    def __init__(self,wait): self.wait=wait
class Blocked(Exception): pass

class Trade:
    """Official Trade API. Stat IDs resolved at runtime from /data/stats by
    matching affix template text, so no stat IDs/prices are hardcoded."""
    def __init__(self,league="Conquerors of Wraeclast",session_id=None,cache=None):
        self.league=league; self.session_id=session_id; self.cache=cache
        self._stats=None; self._last=0
    def _req(self,url,payload=None):
        wait=1.0-(time.time()-self._last)
        if wait>0: time.sleep(wait)
        headers={"User-Agent":"Mozilla/5.0 poe2-price-tool/0.1 (personal)","Content-Type":"application/json"}
        if self.session_id: headers["Cookie"]=f"POESESSID={self.session_id}"
        data=json.dumps(payload).encode() if payload else None
        req=urllib.request.Request(url,data=data,headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=25) as r:
                self._last=time.time()
                body=r.read().decode()
                if "cloudflare" in body.lower() and "attention" in body.lower(): raise Blocked("Cloudflare verification")
                return json.loads(body)
        except urllib.error.HTTPError as e:
            self._last=time.time()
            if e.code==429:
                raise RateLimited(int(e.headers.get("Retry-After",60)))
            if e.code in (403,503): raise Blocked(f"HTTP {e.code} (verification/login?)")
            raise
    def stats(self):
        if self._stats is None:
            raw=self._req(f"{API}/data/stats")
            self._stats={}
            for group in raw.get("result",[]):
                for s in group.get("entries",[]):
                    txt=re.sub(r"-?\d+(?:\.\d+)?","#",s["text"]).strip().lower()
                    self._stats[txt]=s["id"]
        return self._stats
    def stat_id(self,affix):
        return self.stats().get(affix.template.strip().lower())
    def search(self,item,affixes,relax=0.85):
        filters=[]; used=[]; unmatched=[]
        for a in affixes:
            sid=self.stat_id(a)
            if not sid: unmatched.append(a.text); continue
            # Trade API evaluates range mods (e.g. Adds 10 to 20 Damage) by their average
            v=sum(a.values)/len(a.values) if a.values else 0
            # level-type affixes (+2 skills) must stay exact; others relax
            exact = v<=3 and ("level" in a.template.lower() or "等級" in a.template)
            filters.append({"id":sid,"value":{"min":v if exact else round(v*relax,2)},"disabled":False})
            used.append(a.text)
        unid = bool(re.search(r"(?m)^(Unidentified|未鑑定)\b", item.raw or ""))
        use_unique = item.is_unique and bool(item.name) and not unid
        if not use_unique and not filters:
            return {"total":0,"listings":[],"used":used,"unmatched":unmatched,"cached":False,"empty_filters":True}
        q_body={"status":{"option":"securable"},
                "stats":[{"type":"and","filters":filters}],
                "filters":{"type_filters":{"filters":{"category":{"option":_category(item)}}}}}
        if use_unique:
            q_body["name"]=item.name
            if item.base and item.base!=item.name: q_body["type"]=item.base
        query={"query":q_body,"sort":{"price":"asc"}}
        if self.cache:
            hit=self.cache.get(["trade",self.league,query])
            if hit: return {**hit,"used":used,"unmatched":unmatched,"cached":True}
        res=self._req(f"{API}/search/poe2/{urllib.parse.quote(self.league)}",query)
        ids=res.get("result",[])[:5]; total=res.get("total",0)
        listings=[]
        if ids:
            fetched=self._req(f"{API}/fetch/{','.join(ids)}?query={res.get('id','')}")
            for row in fetched.get("result",[]):
                p=(row.get("listing") or {}).get("price") or {}
                listings.append({"amount":p.get("amount"),"currency":p.get("currency")})
        out={"total":total,"listings":listings,"used":used,"unmatched":unmatched,"cached":False}
        if self.cache: self.cache.put(["trade",self.league,query],{"total":total,"listings":listings})
        return out
def _category(item):
    from .affixes import slot_of
    return {"boots":"armour.boots","gloves":"armour.gloves","helmet":"armour.helmet",
      "body":"armour.chest","shield":"armour.shield","amulet":"accessory.amulet",
      "ring":"accessory.ring","belt":"accessory.belt","jewel":"jewel"}.get(slot_of(item),"weapon")
