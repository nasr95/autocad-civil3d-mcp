"""How well a plugin tool answers a search, between 0 and 1.

The server's own tools score 1, 1/2, 1/3 ... by BM25 place, so a plugin tool whose name says what was asked for lands
among the first and one that only shares a common word stays behind them. Its synonyms add to this in
``discovery/transform.py``, as for every tool.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

#: The Civil 3D and Architecture tools do what no other tool does; the rest overlap with the server's own.
PACK_WEIGHT = {"civil3d": 1.0, "aca": 0.8, "acad_plugin": 0.85, "civil3d_cad": 0.45}

_STOP = frozenset(
    "a an and are as at by do for from how i in into is it its me my of on or our please that the then this to use "
    "want we what with autocad civil 3d cad drawing tool tools c3d aca acad all".split()
)
#: Words of a request that the tools name differently.
_ALSO = {
    "bring": "draw_order", "front": "draw_order", "terrain": "surface", "ground": "surface", "road": "corridor",
    "sewer": "pipes", "drainage": "pipes", "manhole": "structure", "blocks": "dismiss", "stuck": "dismiss",
    "close": "dismiss", "draw": "create", "make": "create", "place": "create", "print": "plot", "remove": "delete",
    "erase": "delete", "volume": "earthwork", "cut": "earthwork", "fill": "earthwork", "plots": "subdivision",
    "colour": "color", "slope": "grading", "water": "pressure", "main": "pressure",
}  # fmt: skip

#: Arabic request words -> the words the tools use (without the article, see ``english``).
_ARABIC = {
    "سطح": "surface", "منسوب": "elevation level", "مناسيب": "elevations levels", "كنتور": "contours",
    "محور": "alignment", "طريق": "road", "قطاع": "section profile", "طولي": "profile", "عرضي": "section",
    "قطاعات": "sections", "كوريدور": "corridor", "شبكة": "network pipes", "مواسير": "pipes", "صرف": "pipes",
    "مياه": "pressure", "منهل": "structure", "نقطة": "point", "نقاط": "points", "مساحية": "points",
    "تقسيم": "subdivision split", "اراضي": "subdivision parcels", "بلوك": "block", "قطع": "parcels",
    "توقيع": "stakeout", "احداثيات": "coordinates stakeout", "ميول": "slope grading", "ميل": "slope grading",
    "حفر": "earthwork", "ردم": "earthwork", "كميات": "earthwork takeoff", "حصر": "takeoff",
    "تشطيبات": "material", "مواد": "material", "ارتداد": "setbacks", "ارتدادات": "setbacks", "جدول": "table",
    "حائط": "wall", "باب": "door", "شباك": "window", "سقف": "roof", "سلم": "stair", "رامب": "ramp",
    "استيراد": "import", "تصدير": "export", "طباعة": "plot", "مجسم": "solid", "معايير": "standards",
    "خط": "line", "خطوط": "lines", "دائرة": "circle", "مستطيل": "rectangle", "مضلع": "polyline", "نص": "text",
    "طبقة": "layer", "طبقات": "layers", "ابعاد": "dimension", "تهشير": "hatch", "هاتش": "hatch", "مساحة": "area",
    "لوحة": "layout", "لوحات": "layouts", "حجم": "volume", "محاور": "alignments", "اسطح": "surfaces",
    "بلندر": "blender", "مخطط": "plan", "نقل": "import", "انقل": "import", "رندر": "render", "ريندر": "render", "كاميرا": "camera", "مشهد": "scene",
    "خامة": "material", "خامات": "material", "شمس": "sun light", "اضاءة": "light",
    "ارسم": "create", "اعمل": "create", "انشاء": "create", "احذف": "delete", "تحقق": "check", "راجع": "check",
}  # fmt: skip


def english(query: str) -> str:
    """The query with every known Arabic word replaced by the tools' own words."""
    out = []
    for word in re.findall(r"[^\W_]+", query):
        plain = re.sub("[أإآ]", "ا", word).removeprefix("وال").removeprefix("ال")
        out.append(
            _ARABIC.get(plain) or _ARABIC.get(plain.removeprefix("لل").removeprefix("و")) or word
        )
    return " ".join(out)


def _stem(word: str) -> str:
    for ending in ("ing", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) > 2:
            return word[: -len(ending)]
    return word


def _words(text: str) -> list[str]:
    return [
        _stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP and len(w) > 1
    ]


#: Words of a tool name written short.
_SPELLED = {"qc": "quality check", "qty": "quantity", "dim": "dimension"}

# tool name -> (words of the name, words of the description and parameters); word -> how telling it is.
_TOOLS: dict[str, tuple[frozenset[str], frozenset[str]]] = {}
_WEIGHT: dict[str, float] = {}


def learn(tools: Iterable[tuple[str, str]]) -> None:
    """The plugin's tools as ``(name, text)``: a word few of them use tells more than one most of them use."""
    for name, text in tools:
        words = name.split("_")
        words += [w for short in name.split("_") for w in _SPELLED.get(short, "").split()]
        _TOOLS[name] = frozenset(_words(" ".join(words))), frozenset(_words(text))
    count = Counter(word for in_name, in_text in _TOOLS.values() for word in in_name | in_text)
    _WEIGHT.clear()
    _WEIGHT.update({word: math.log(1 + len(_TOOLS) / n) for word, n in count.items()})


def score(name: str, pack: str, query: str) -> float:
    query = query if query.isascii() else english(query)
    asked = list(dict.fromkeys(_words(query)))
    if not asked or name not in _TOOLS:
        return 0.0
    in_name, in_text = _TOOLS[name]
    also = {
        _stem(w): _words(_ALSO[w].replace("_", " "))
        for w in re.findall(r"[a-z]+", query.lower())
        if w in _ALSO
    }
    # A word no tool uses counts as a rare one: the request asks for something these tools don't say.
    weight = {word: _WEIGHT.get(word, 3.0) for word in asked}
    total = sum(weight.values())
    named = {word for word in asked if word in in_name}
    renamed = {
        word
        for word in asked
        if word not in named and any(o in in_name for o in also.get(word, ()))
    }
    recall = sum(weight[w] * (1.0 if w in named else 0.7) for w in named | renamed) / total
    if not recall and sum(word in in_text for word in asked) < 2:
        return 0.0
    precision = min(1.0, (len(named) + len(renamed)) / max(1, len(in_name)))
    described = sum(weight[word] for word in asked if word in in_text) / total
    return PACK_WEIGHT.get(pack, 0.5) * (0.45 * recall + 0.15 * precision + 0.4 * described)
