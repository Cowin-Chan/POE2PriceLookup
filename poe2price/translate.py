"""Traditional Chinese <-> English item & stat translator backed by Exiled Exchange 2 (MIT)."""
import gzip
import json
import pathlib
import re
import unicodedata

DEFAULT_DICT = pathlib.Path(__file__).resolve().parent / "data" / "zh.json.gz"
NUM_RE = re.compile(r"[+-]?\d[\d,]*(?:\.\d+)?")
HAS_ZH = re.compile(r"[\u4e00-\u9fff]")
PREFIX_RE = re.compile(r"^(精良的|卓越)\s*")


def norm_zh(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text or ""))


def norm_mod(text: str) -> str:
    t = norm_zh(text)
    t = re.sub(r"(\d)\([\d.,+\-–—~]+\)", r"\1", t)
    return NUM_RE.sub("#", t)


def loose_key(template: str) -> str:
    """Character-bag key tolerating minor POE2 wording differences (e.g. 提高/增加, 全部/所有, 點/的/值)."""
    s = template.replace("全部", "全").replace("所有", "全").replace("提高", "增加").replace("–", "-")
    s = re.sub(r"[+#點的值]", "", s)
    return "".join(sorted(s))


class Translator:
    def __init__(self, path=DEFAULT_DICT):
        self.path = pathlib.Path(path) if path else None
        self.names: dict[str, list] = {}
        self.stats: dict[str, list] = {}
        self._loose: dict[str, list] = {}
        self._loaded = False

    def _ensure_loaded(self):
        if self._loaded:
            return
        self._loaded = True
        if not self.path or not self.path.exists():
            return
        try:
            with gzip.open(self.path, "rt", encoding="utf-8") as f:
                data = json.load(f)
            self.names = data.get("names") or {}
            self.stats = data.get("stats") or {}
        except Exception:
            self.names = {}
            self.stats = {}
            return
        # Build unambiguous loose index for single-value templates
        tmp: dict[str, list] = {}
        for k, entries in self.stats.items():
            if k.count("#") == 1:
                lk = loose_key(k)
                bucket = tmp.setdefault(lk, [])
                for e in entries:
                    if e not in bucket:
                        bucket.append(e)
        self._loose = {
            lk: entries
            for lk, entries in tmp.items()
            if len({tuple(e[1]) for e in entries if e[1]}) <= 1
        }

    @property
    def available(self) -> bool:
        self._ensure_loaded()
        return bool(self.names or self.stats)

    @staticmethod
    def has_zh(text: str) -> bool:
        return bool(text and HAS_ZH.search(text))

    def translate_name(self, name: str, namespaces=None):
        """Return English refName for a Traditional Chinese item/currency/unique name, or None."""
        if not name or not HAS_ZH.search(name):
            return None
        self._ensure_loaded()
        clean = PREFIX_RE.sub("", name.strip())
        key = norm_zh(clean)
        entries = self.names.get(key)
        if not entries:
            # Strip trailing parenthetical e.g. 未切割技能寶石 (等級 20)
            alt = re.sub(r"[（(].*?[）)]$", "", clean).strip()
            entries = self.names.get(norm_zh(alt))
        if not entries:
            return None
        if namespaces:
            ns_set = set(namespaces)
            filtered = [e for e in entries if e[1] in ns_set]
            if filtered:
                return filtered[0][0]
            return None
        return entries[0][0]

    def match_stat(self, affix):
        """Match a Traditional Chinese Affix to (stat_id, en_ref, negate) or None."""
        text = getattr(affix, "text", str(affix))
        if not text or not HAS_ZH.search(text):
            return None
        self._ensure_loaded()
        key = norm_mod(text)
        entries = self.stats.get(key)
        if not entries and key.count("#") == 1:
            entries = self._loose.get(loose_key(key))
        if not entries:
            return None
        kind = getattr(affix, "kind", "explicit")
        for ref, exp_ids, imp_ids, fra_ids, neg in entries:
            if kind == "implicit":
                ids = imp_ids or exp_ids
            elif kind == "fractured":
                ids = fra_ids or exp_ids
            else:
                ids = exp_ids or fra_ids or imp_ids
            if ids:
                return ids[0], ref, bool(neg)
        return None
