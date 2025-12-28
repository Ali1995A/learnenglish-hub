import csv
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

ENGLEARNER_RAW_JSON = ROOT / "englearner_cn_index_links.json"
EXISTING_LINKS_JSON = ROOT / "data" / "links.json"

OUT_LINKS_7CAT_JSON = ROOT / "data" / "links_7cat.json"
OUT_LINKS_7CAT_CSV = ROOT / "data" / "links_7cat.csv"


GROUPS = [
    "通用资料",
    "幼儿英语",
    "中小学英语",
    "大学英语",
    "考雅考G",
    "英语游戏",
    "出国助手",
]


def _clamp_str(value: object) -> str:
    return str(value or "").strip()


def _uniq(seq: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in seq:
        x = _clamp_str(x)
        if not x or x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def _stable_id(name: str, url: str, prefix: str) -> str:
    base = f"{name}\n{url}".encode("utf-8", "ignore")
    digest = hashlib.sha1(base).hexdigest()[:10]
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if slug:
        slug = slug[:32].strip("-")
        return f"{prefix}-{slug}-{digest}"
    return f"{prefix}-{digest}"


def _is_quark_pan(url: str) -> bool:
    try:
        return "pan.quark.cn" in url
    except Exception:
        return False


def classify_englearner(item: dict) -> str:
    src_cat = _clamp_str(item.get("category"))
    name = _clamp_str(item.get("name"))

    if src_cat == "英语游戏":
        return "英语游戏"
    if src_cat == "出国助手":
        return "出国助手"

    lower = name.lower()
    if "kid" in lower and "box" in lower:
        return "幼儿英语"
    if any(k in name for k in ["学前", "启蒙", "幼儿"]):
        return "幼儿英语"

    if any(
        k in name
        for k in [
            "新概念",
            "中学",
            "小学",
            "初中",
            "高中",
            "课本",
            "教材",
            "KET",
            "PET",
            "FCE",
            "1-12年级",
            "1–12年级",
            "1至12年级",
            "1—12年级",
        ]
    ):
        return "中小学英语"

    if any(k in name for k in ["四六级", "四级", "六级", "考研", "TEM", "英专", "专八", "EAP", "学术英语"]):
        return "大学英语"
    if lower.startswith("eap"):
        return "大学英语"

    exam_markers = [
        "雅思",
        "IELTS",
        "托福",
        "TOEFL",
        "GRE",
        "GMAT",
        "SAT",
        "PTE",
        "TOEIC",
        "CATTI",
        "BEC",
    ]
    if any(m.lower() in lower for m in exam_markers):
        return "考雅考G"

    if src_cat in ["教辅资料", "考雅专区"]:
        if any(k in name for k in ["资料", "备考", "真题", "模考", "考试", "合集"]):
            return "考雅考G"
        return "通用资料"

    return "通用资料"


def classify_existing(category: str) -> str:
    category = _clamp_str(category)
    if category == "备考":
        return "考雅考G"
    return "通用资料"


def load_englearner_resources() -> list[dict]:
    raw = json.loads(ENGLEARNER_RAW_JSON.read_text(encoding="utf-8"))
    resources = raw.get("resources", [])
    if not isinstance(resources, list):
        raise ValueError("englearner_cn_index_links.json: resources must be an array")
    return resources


def load_existing_links() -> list[dict]:
    items = json.loads(EXISTING_LINKS_JSON.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("data/links.json must be an array")
    return items


def main() -> None:
    existing = load_existing_links()
    englearner = load_englearner_resources()

    merged: list[dict] = []

    # 1) Keep existing items first (higher priority on duplicates)
    for x in existing:
        name = _clamp_str(x.get("name"))
        url = _clamp_str(x.get("url"))
        if not name or not url:
            continue
        group = classify_existing(_clamp_str(x.get("category")))
        merged.append(
            {
                "id": _clamp_str(x.get("id")) or _stable_id(name, url, "local"),
                "name": name,
                "url": url,
                "category": group,
                "description": _clamp_str(x.get("description")),
                "tags": _uniq([*(x.get("tags") or []), "来源:本地"]),
            }
        )

    seen_urls = {x["url"] for x in merged}

    # 2) Add EngLearner items
    for r in englearner:
        name = _clamp_str(r.get("name"))
        url = _clamp_str(r.get("url"))
        if not name or not url:
            continue
        if url in seen_urls:
            continue
        group = classify_englearner(r)
        src_cat = _clamp_str(r.get("category"))
        tags = ["来源:EngLearner"]
        if src_cat:
            tags.append(f"原分类:{src_cat}")
        if _is_quark_pan(url):
            tags.append("网盘")

        merged.append(
            {
                "id": _stable_id(name, url, "el"),
                "name": name,
                "url": url,
                "category": group,
                "description": _clamp_str(r.get("description")),
                "tags": _uniq(tags),
            }
        )
        seen_urls.add(url)

    # 3) Sort for stability: category then name
    merged.sort(key=lambda x: (GROUPS.index(x["category"]) if x["category"] in GROUPS else 999, x["name"]))

    OUT_LINKS_7CAT_JSON.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    with OUT_LINKS_7CAT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "url", "category", "description", "tags"])
        for x in merged:
            w.writerow(
                [
                    x.get("id", ""),
                    x.get("name", ""),
                    x.get("url", ""),
                    x.get("category", ""),
                    x.get("description", ""),
                    "|".join(x.get("tags", []) or []),
                ]
            )

    counts: dict[str, int] = {}
    for x in merged:
        counts[x["category"]] = counts.get(x["category"], 0) + 1

    print(f"Wrote: {OUT_LINKS_7CAT_JSON} ({len(merged)} items)")
    print(f"Wrote: {OUT_LINKS_7CAT_CSV}")
    print("Counts:")
    for k in GROUPS:
        print(f"  {k}: {counts.get(k, 0)}")


if __name__ == "__main__":
    main()

