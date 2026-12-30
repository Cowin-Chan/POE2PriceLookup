
import argparse,json,os,pathlib,sys,threading,time
from .parser import parse
from .engine import price_item
from .cache import Cache
from .ninja import Ninja
from .trade import Trade
from .learn import Learner
from .translate import Translator
from .scanner import OcrWorker, scan_lines
def _data_dir():
    if getattr(sys,"frozen",False):
        base=pathlib.Path(os.environ.get("APPDATA") or pathlib.Path.home())
        return base/"POE2PriceLookup"
    return pathlib.Path(__file__).resolve().parent.parent/"data"
DATA=_data_dir()
def _emit(text):
    if sys.stdout is not None:
        try: print(text,flush=True)
        except Exception: pass
    if getattr(sys,"frozen",False):
        try:
            DATA.mkdir(parents=True,exist_ok=True)
            with (DATA/"app.log").open("a",encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ")+text.replace("\n"," | ")+"\n")
        except Exception: pass
VK_FKEYS={f"F{i}":0x6F+i for i in range(2,11)}  # F2..F10
def format_scan(r):
    if not r.get("ok"):
        return f"=== OCR 獎勵掃描 ===\n失敗：{r.get('why')}"
    lines=["=== OCR 畫面上最值錢的（由貴到平） ==="]
    for i,g in enumerate(r.get("items",[])[:12],start=1):
        pfx=f"{g['count']}x " if g["count"]>1 else ""
        lines.append(f"  {i:2d}. {pfx}{g['zh']} ({g['en']})  ≈ {g['total_value']:g}")
    if r.get("unmatched"):
        lines.append("無行情/未認出: "+"、".join(r["unmatched"][:6]))
    return "\n".join(lines)
def _start_hotkey_thread(key_name,callback):
    if sys.platform!="win32": return False
    vk=VK_FKEYS.get(key_name.upper())
    if not vk: return False
    ok_evt=threading.Event(); res=[False]
    def loop():
        import ctypes
        from ctypes import wintypes
        user32=ctypes.windll.user32
        HOTKEY_ID=1; WM_HOTKEY=0x0312
        if not user32.RegisterHotKey(None,HOTKEY_ID,0,vk):
            ok_evt.set(); return
        res[0]=True; ok_evt.set()
        msg=wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg),None,0,0)!=0:
                if msg.message==WM_HOTKEY and msg.wParam==HOTKEY_ID:
                    callback()
        finally:
            user32.UnregisterHotKey(None,HOTKEY_ID)
    threading.Thread(target=loop,daemon=True).start()
    ok_evt.wait(2.0)
    return res[0]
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
    ap.add_argument("--scan-key",default="F6",help="global hotkey for OCR reward list scan (F2..F10, default F6)")
    ap.add_argument("--no-scan",action="store_true",help="disable global OCR hotkey in --watch mode")
    ap.add_argument("--scan-image",help="run OCR reward list scan on an image file and exit")
    args=ap.parse_args(argv)
    cache=Cache(DATA/"cache.json",ttl=600)
    translator=Translator()
    ninja=Ninja(args.league,cache)
    trade=None if args.no_trade else Trade(args.league,os.environ.get("POESESSID"),cache,translator=translator)
    learner=Learner(DATA/"search_log.jsonl")
    if args.scan_image:
        ocr=OcrWorker()
        try:
            raw=ocr.read(str(pathlib.Path(args.scan_image).resolve()))
            r=scan_lines(raw.get("lines",[]),translator,ninja) if raw.get("ok") else {"ok":False,"source":"scan","why":raw.get("why","ocr failed")}
            _emit(format_scan(r))
        finally:
            ocr.stop()
        return 0
    def handle(text):
        item=parse(text)
        if not item: return False
        _emit(format_result(item,price_item(item,trade,ninja,learner,translator=translator)))
        return True
    if args.file:
        handle(pathlib.Path(args.file).read_text(encoding="utf-8")); return 0
    # When double-clicked as a frozen .exe with no input flags, default to --watch mode
    watch_mode = args.watch or (getattr(sys,"frozen",False) and not args.file and not args.scan_image)
    if watch_mode:
        try:
            import tkinter
        except Exception:
            if sys.stderr is not None: print("tkinter unavailable; use --file",file=sys.stderr)
            return 2
        root=tkinter.Tk(); root.withdraw(); last=""
        overlay=None
        ocr=OcrWorker() if not args.no_scan else None
        def quit_app():
            if ocr: ocr.stop()
            try: root.quit()
            except Exception: pass
        if not args.no_overlay:
            from .overlay import PriceOverlay
            overlay=PriceOverlay(root,on_quit=quit_app)
        seq=[0]; scanning=[False]
        def trigger_scan():
            if not ocr or scanning[0]: return
            scanning[0]=True; seq[0]+=1; my_seq=seq[0]
            if overlay: overlay.show_loading("OCR 掃描畫面中…","辨識獎勵清單並排序")
            def work(sid=my_seq):
                try:
                    raw=ocr.read("CAPTURE")
                    r=scan_lines(raw.get("lines",[]),translator,ninja) if raw.get("ok") else {"ok":False,"source":"scan","why":raw.get("why","ocr failed")}
                    _emit(format_scan(r))
                    if overlay:
                        root.after(0,lambda: seq[0]==sid and overlay.show_scan_result(r))
                finally:
                    scanning[0]=False
            threading.Thread(target=work,daemon=True).start()
        hk_ok=False
        if ocr:
            hk_ok=_start_hotkey_thread(args.scan_key,lambda: root.after(0,trigger_scan))
            if not hk_ok:
                _emit(f"[注意] 熱鍵 {args.scan_key} 註冊失敗（可能被其他程式佔用），可用 --scan-key F7 換鍵")
        mode="overlay + console" if overlay else "console only"
        scan_msg=f" | {args.scan_key.upper()} 掃描獎勵清單" if hk_ok else ""
        _emit(f"Watching clipboard ({mode}{scan_msg})... Ctrl+C in game to price. Ctrl+C here to stop.")
        if overlay and getattr(sys,"frozen",False):
            key_hint=f"{args.scan_key.upper()} 掃描獎勵清單" if hk_ok else "OCR 熱鍵未啟用"
            root.after(200,lambda: overlay.show_notice("POE2 查價已啟動","Ctrl+C 查價",key_hint,ms=5000))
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
                        _emit(format_result(it,r))
                        if overlay:
                            root.after(0,lambda: seq[0]==sid and overlay.show_result(it,r))
                    threading.Thread(target=work,daemon=True).start()
            root.after(350,poll)
        root.after(100,poll)
        try:
            root.mainloop(); return 0
        except KeyboardInterrupt:
            return 0
        finally:
            if ocr: ocr.stop()
    handle(sys.stdin.read()); return 0
if __name__=="__main__": raise SystemExit(main())
