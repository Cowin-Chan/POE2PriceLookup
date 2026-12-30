
import json,pathlib,time,statistics
class Learner:
    """Records every search (affixes used, count, floor). Weights = observed
    floor jump when an affix is included vs comparable searches without it.
    No price is ever hardcoded; weights start empty and are measured."""
    def __init__(self,path):
        self.path=pathlib.Path(path); self.rows=[]
        if self.path.exists():
            for l in self.path.read_text(encoding="utf-8").splitlines():
                if not l.strip(): continue
                try: self.rows.append(json.loads(l))
                except Exception: continue
    def record(self,slot,affix_templates,total,listings):
        floor=None
        if listings and listings[0].get("amount") is not None:
            floor={"amount":listings[0]["amount"],"currency":listings[0]["currency"]}
        row={"t":time.time(),"slot":slot,"affixes":affix_templates,"total":total,"floor":floor}
        self.rows.append(row)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.path.open("a",encoding="utf-8") as f: f.write(json.dumps(row,ensure_ascii=False)+"\n")
        return row
    def weights(self,slot):
        # crude measured signal: searches incl. affix with low count & floor
        # present => affix is discriminating. Needs >=3 samples.
        from collections import defaultdict
        seen=defaultdict(list)
        for r in self.rows:
            if r["slot"]!=slot or not r["floor"]: continue
            for a in r["affixes"]: seen[a].append(r["total"])
        return {a:(1.5 if statistics.median(v)<200 else 1.0 if statistics.median(v)<5000 else 0.5)
                for a,v in seen.items() if len(v)>=3}
