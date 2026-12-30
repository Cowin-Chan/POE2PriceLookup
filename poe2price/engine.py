
from .affixes import select
from .trade import RateLimited,Blocked
def confidence(total,unmatched,searches):
    if total==0: return "低"
    if unmatched: return "中" if total>=10 else "低"
    if total>=50: return "高"
    if total>=10: return "中"
    return "低"
def price_item(item,trade=None,ninja=None,learner=None):
    if (item.is_currency or item.is_unique) and ninja:
        hit=ninja.lookup(item.name) or ninja.lookup(item.base)
        if hit:
            return {"source":"poe.ninja","name":hit["name"],"primaryValue":hit["primaryValue"],
                    "stack":item.stack,"total_value":(hit["primaryValue"] or 0)*item.stack,
                    "confidence":"高" if hit.get("volume") else "中"}
    slot,core,secondary,junk=select(item,learner.weights(slot_of(item)) if learner else None) \
        if False else select(item,None)
    if learner:
        slot,core,secondary,junk=select(item,learner.weights(slot))
    if trade is None:
        return {"source":"none","slot":slot,"core":[a.text for a in core],
                "secondary":[a.text for a in secondary],"junk":[a.text for a in junk],
                "confidence":"低","note":"no trade client"}
    searches=0; affixes=list(core); relax=0.85; result=None
    while searches<2:
        searches+=1
        try:
            result=trade.search(item,affixes,relax=relax)
        except RateLimited as e:
            return {"source":"trade","error":"rate_limited","wait_seconds":e.wait,
                    "slot":slot,"used":[a.text for a in affixes],"confidence":"低"}
        except Blocked as e:
            return {"source":"trade","error":"blocked","detail":str(e),
                    "slot":slot,"used":[a.text for a in affixes],"confidence":"低"}
        if learner:
            learner.record(slot,[a.template for a in affixes],result["total"],result["listings"])
        if result["total"]<10 and searches<2:
            relax=0.70; continue          # loosen values
        if result["total"]>200 and secondary and searches<2:
            affixes=affixes+[secondary[0]]; continue  # tighten with secondary
        break
    return {"source":"trade","slot":slot,"total":result["total"],
            "listings":result["listings"][:5],"used":result["used"],
            "unmatched":result["unmatched"],"junk_ignored":[a.text for a in junk],
            "searches":searches,"relax":relax,
            "confidence":confidence(result["total"],result["unmatched"],searches)}
from .affixes import slot_of
