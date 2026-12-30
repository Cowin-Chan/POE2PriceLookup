
import argparse,json,os,pathlib,sys,threading,time
from .parser import parse
from .engine import price_item
from .cache import Cache
from .ninja import Ninja
from .trade import Trade
from .learn import Learner
from .translate import Translator
DATA=pathlib.Path(__file__).resolve().parent.parent/"data"
def format_result(item,r):
    lines=[f"=== {item.name} ({item.base}) ==="]
    if r.get("error")=="rate_limited": lines.append(f"交易網限流，等 {r['wait_seconds']} 秒再試")
    elif r.get("error")=="blocked": lines.append(f"交易網驗證擋住：{r.get('detail')}（唔繞過，請喺瀏覽器登入後再試）")
    elif r["source"]=="poe.ninja":
        lines.append(f"poe.ninja: {r['primaryValue']} (primary) x{r['stack']} = {r['total_value']}")
    elif r.get("empty_filters"):
        lines.append("冇詞綴對照到交易網 stat（未送出搜尋，避免查出唔相關物品）")
        if r.get("unmatched"): lines.append("未對照到(未計): "+"; ".join(r["unmatched"]))
        if r.get("junk_ignored"): lines.append("垃圾詞綴(唔計): "+"; ".join(r["junk_ignored"]))
    else:
        lines.append(f"掛單總數: {r.get('total')}  搜尋次數: {r.get('searches')}  放寬: {r.get('relax')}")
        for l in r.get("listings",[]): lines.append(f"  最平: {l['amount']} {l['currency']}")
        lines.append("用咗詞綴: "+"; ".join(r.get("used",[])))
        if r.get("unmatched"): lines.append("未對照到(未計): "+"; ".join(r["unmatched"]))
        if r.get("junk_ignored"): lines.append("垃圾詞綴(唔計): "+"; ".join(r["junk_ignored"]))
        if r.get("trade_url"): lines.append("交易網: "+r["trade_url"])
    lines.append(f"信心: {r.get('confidence')}")
    return "\n".join(lines)
def main(argv=None):
    ap=argparse.ArgumentParser(description="POE2 price checker (read-only clipboard)")
    ap.add_argument("--league",default="Conquerors of Wraeclast")
    ap.add_argument("--file",help="price item text from file instead of clipboard")
    ap.add_argument("--watch",action="store_true",help="watch clipboard (Ctrl+C in game)")
    ap.add_argument("--no-trade",action="store_true")
    ap.add_argument("--no-overlay",action="store_true",help="disable tkinter floating overlay in --watch mode")
    args=ap.parse_args(argv)
    cache=Cache(DATA/"cache.json",ttl=600)
    translator=Translator()
    ninja=Ninja(args.league,cache)
    trade=None if args.no_trade else Trade(args.league,os.environ.get("POESESSID"),cache,translator=translator)
    learner=Learner(DATA/"search_log.jsonl")
    def handle(text):
        item=parse(text)
        if not item: return False
        print(format_result(item,price_item(item,trade,ninja,learner,translator=translator)),flush=True)
        return True
    if args.file:
        handle(pathlib.Path(args.file).read_text(encoding="utf-8")); return 0
    if args.watch:
        try:
            import tkinter
        except Exception:
            print("tkinter unavailable; use --file",file=sys.stderr); return 2
        root=tkinter.Tk(); root.withdraw(); last=""
        overlay=None
        if not args.no_overlay:
            from .overlay import PriceOverlay
            overlay=PriceOverlay(root)
        mode="overlay + console" if overlay else "console only"
        print(f"Watching clipboard ({mode})... Ctrl+C in game to price. Ctrl+C here to stop.",flush=True)
        seq=[0]
        def poll():
            nonlocal last
            try: cur=root.clipboard_get()
            except Exception: cur=""
            if cur and cur!=last:
                last=cur
                item=parse(cur)
                if item:
                    # append newline ONLY for POE2 items so same item can be re-copied (EE2 trick)
                    try:
                        root.clipboard_clear(); root.clipboard_append(cur+"\n"); last=cur+"\n"
                    except Exception: pass
                    seq[0]+=1; my_seq=seq[0]
                    if overlay: overlay.show_loading(item.name,item.base)
                    def work(it=item,sid=my_seq):
                        r=price_item(it,trade,ninja,learner,translator=translator)
                        print(format_result(it,r),flush=True)
                        if overlay:
                            root.after(0,lambda: seq[0]==sid and overlay.show_result(it,r))
                    threading.Thread(target=work,daemon=True).start()
            root.after(350,poll)
        root.after(100,poll)
        try:
            root.mainloop(); return 0
        except KeyboardInterrupt:
            return 0
    handle(sys.stdin.read()); return 0
if __name__=="__main__": raise SystemExit(main())
