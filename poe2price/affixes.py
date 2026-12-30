
# Prior tiering ONLY (which affixes to search first). No prices hardcoded.
# Learned weights (learn.py) override ordering over time.
import re
JUNK=[r"light radius",r"光照",r"accuracy rating",r"命中值|命中率",r"stun threshold",r"暈眩門檻",
 r"flask charges",r"藥劑充能",r"life.*on kill|擊殺.*生命",r"mana.*on kill|擊殺.*魔力",
 r"reduced attribute requirements",r"降低.*需求"]
# (pattern, tier) tier 1=core 2=secondary ; slot-specific overrides first
SLOT_CORE={
 "boots":[r"movement speed|移動速度"],
 "gloves":[r"level of all melee skills|全部近戰技能",r"attack speed|攻擊速度"],
 "helmet":[r"level of all .* skills|全部.*技能.*等級",r"spirit|精魂"],
 "amulet":[r"level of all .* skills|全部.*技能.*等級",r"spirit|精魂"],
 "weapon":[r"physical damage|物理傷害",r"attack speed|攻擊速度",r"critical.*chance|暴擊率"],
 "shield":[r"block|格擋",r"maximum.*resistance|最大.*抗性"],
 "belt":[r"charm slot|護符欄位"],
 "ring":[r"adds .* damage|附加.*傷害",r"rarity|稀有度"],
}
GENERIC_CORE=[r"maximum life|最大生命",r"resistance|抗性",r"spirit|精魂",
 r"level of all .* skills|全部.*技能.*等級",r"movement speed|移動速度",
 r"attack speed|攻擊速度",r"cast speed|施法速度",r"critical.*damage|暴擊傷害",
 r"minion.*damage|召喚物.*傷害",r"energy shield|能量護盾"]
SECONDARY=[r"strength|力量",r"dexterity|敏捷",r"intelligence|智慧",r"maximum mana|最大魔力",
 r"armour|護甲",r"evasion|閃避",r"regeneration|回復|再生",r"rarity|稀有度"]

def slot_of(item):
    c=(item.item_class+" "+item.base).lower()
    for k,words in [("boots",["boots","鞋","靴"]),("gloves",["gloves","手套","腕"]),
      ("helmet",["helmet","頭盔","盔"]),("amulet",["amulet","項鍊"]),("ring",["ring","戒指"]),
      ("belt",["belt","腰帶"]),("shield",["shield","盾","focus","法器"]),
      ("weapon",["bow","sword","axe","mace","dagger","wand","staff","sceptre","crossbow","quarterstaff","弓","劍","斧","錘","匕首","法杖","權杖","十字弓","長杖"]),
      ("jewel",["jewel","珠寶"]),("body",["body armour","胸甲","法衣","外衣"])]:
        if any(w in c for w in words): return k
    return "other"

def tier(affix, slot, learned=None):
    t=affix.template.lower()
    if any(re.search(p,t) for p in JUNK): return 3
    if learned and affix.template in learned:
        w=learned[affix.template]
        return 1 if w>=1.5 else (2 if w>=0.7 else 3)
    for p in SLOT_CORE.get(slot,[]):
        if re.search(p,t): return 1
    for p in GENERIC_CORE:
        if re.search(p,t): return 1
    for p in SECONDARY:
        if re.search(p,t): return 2
    return 2

EXPLICIT_KINDS=("explicit","fractured","crafted","desecrated")

def select(item, learned=None, max_core=3):
    slot=slot_of(item)
    scored=[(tier(a,slot,learned),i,a) for i,a in enumerate(item.affixes) if a.kind in EXPLICIT_KINDS]
    core=[a for t,i,a in sorted(scored) if t==1][:max_core]
    secondary=[a for t,i,a in sorted(scored) if t==2]
    junk=[a for t,i,a in scored if t==3]
    if not core: core=secondary[:2]; secondary=secondary[2:]
    return slot,core,secondary,junk
