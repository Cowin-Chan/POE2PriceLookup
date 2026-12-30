
import json,time,pathlib,hashlib
class Cache:
    def __init__(self,path,ttl=600):
        self.path=pathlib.Path(path); self.ttl=ttl
        self.data={}
        if self.path.exists():
            try: self.data=json.loads(self.path.read_text(encoding="utf-8"))
            except Exception: self.data={}
    def key(self,obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    def get(self,obj):
        e=self.data.get(self.key(obj))
        if e and time.time()-e["t"]<self.ttl: return e["v"]
        return None
    def put(self,obj,v):
        self.data[self.key(obj)]={"t":time.time(),"v":v}
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.path.write_text(json.dumps(self.data,ensure_ascii=False),encoding="utf-8")
