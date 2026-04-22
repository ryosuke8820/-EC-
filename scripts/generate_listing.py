"""
generate_listing.py - Amazon / Shopify 出品データ自動生成

テンプレートベース生成。将来的にはLLM API（Claude等）に差し替え可能な設計。
"""
import json
import re
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Any
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DRAFTS_DIR = BASE_DIR / "drafts"

BRAND_NAME = "NatureCraft"
BRAND_CODE = "NC"

AMAZON_CATEGORIES: dict[str, str] = {
    "スキンケア":       "Beauty > Skin Care > Moisturizers",
    "ヘアケア":         "Beauty > Hair Care > Shampoo & Conditioner",
    "オーラルケア":     "Health & Household > Oral Care > Toothbrushes",
    "アロマ・リラックス": "Home & Kitchen > Aromatherapy > Diffusers",
    "フード・ドリンク": "Grocery > Beverages > Tea",
    "寝具・インテリア": "Home & Kitchen > Bedding > Pillowcases",
}

SHOPIFY_PRODUCT_TYPES: dict[str, str] = {
    "スキンケア":       "Skin Care",
    "ヘアケア":         "Hair Care",
    "オーラルケア":     "Oral Care",
    "アロマ・リラックス": "Aromatherapy",
    "フード・ドリンク": "Food & Beverage",
    "寝具・インテリア": "Bedding",
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "スキンケア":       ["保湿クリーム", "スキンケア", "乾燥肌", "敏感肌", "保湿"],
    "ヘアケア":         ["シャンプー", "ヘアケア", "頭皮ケア", "オーガニック", "ノンシリコン"],
    "オーラルケア":     ["歯ブラシ", "オーラルケア", "竹製", "エコ", "歯磨き"],
    "アロマ・リラックス": ["アロマディフューザー", "リラックス", "超音波", "加湿器", "アロマ"],
    "フード・ドリンク": ["ハーブティー", "ノンカフェイン", "オーガニック", "ティーバッグ"],
    "寝具・インテリア": ["シルク", "ピローケース", "枕カバー", "シルク枕カバー", "美容"],
}


# ──────────────────────────────────────────────
# ユーティリティ
# ──────────────────────────────────────────────

def _safe(row: pd.Series, col: str, default: str = "") -> str:
    val = row.get(col, default)
    return str(val).strip() if pd.notna(val) else default


def _parse_features(features_str: str) -> list[str]:
    items = re.split(r"[・、,]", str(features_str))
    return [s.strip() for s in items if s.strip()]


def _sku_digits(product_code: str) -> str:
    return re.sub(r"[^0-9]", "", product_code)


# ──────────────────────────────────────────────
# Amazon 出品データ生成
# ──────────────────────────────────────────────

def _amazon_title(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_features(_safe(row, "features"))
    feat1 = features[0] if features else ""
    feat2 = features[1] if len(features) > 1 else ""
    cat_kw = CATEGORY_KEYWORDS.get(_safe(row, "category"), [""])[0]

    parts = [f"【{BRAND_NAME}】{name}"]
    if feat1:
        parts.append(feat1)
    if feat2:
        parts.append(feat2)
    if cat_kw and cat_kw not in name:
        parts.append(cat_kw)

    title = " | ".join(parts)
    return title[:200]


def _amazon_bullets(row: pd.Series) -> list[str]:
    features = _parse_features(_safe(row, "features"))
    target = _safe(row, "target")
    usage = _safe(row, "usage_scene")
    name = _safe(row, "product_name")

    f1 = features[0] if features else "高品質素材"
    f_rest = "・".join(features[1:3]) if len(features) > 1 else "安心設計"

    bullets = [
        f"【主要成分・素材の特長】{f1}を採用。{name}ならではの使い心地を実現しました。",
        f"【品質・安全性へのこだわり】{f_rest}。余分な添加物を排除したシンプル処方で、肌にも環境にも配慮しています。",
        f"【使い方・使用シーン】{usage}に最適。忙しい日常の中でも、手軽に本格ケアが続けられます。",
        f"【こんな方におすすめ】{target}の方へ。毎日のルーティンをワンランクアップしたい方にぴったりです。",
        f"【{BRAND_NAME}の品質保証】全製品は厳格な品質管理のもとで製造しています。ご購入後のサポートもお気軽にどうぞ。",
    ]
    return bullets


def _amazon_description(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_features(_safe(row, "features"))
    target = _safe(row, "target")
    usage = _safe(row, "usage_scene")
    feat_text = "、".join(features[:3]) if features else "こだわりの素材"

    return (
        f"{name}は、{feat_text}を採用した{BRAND_NAME}の自信作です。\n\n"
        f"日々のケアに本物の素材を使いたい。そんな方の声に応えて生まれました。\n\n"
        f"【特徴】\n"
        + "\n".join(f"・{f}" for f in features)
        + f"\n\n【対象のお客様】\n{target}\n\n"
        f"【おすすめの使用シーン】\n{usage}\n\n"
        f"{BRAND_NAME}は「自然の力と職人の技で、日々のケアをもっと豊かに」をコンセプトに、"
        f"素材と製法にこだわったアイテムをお届けしています。"
    )


def _amazon_keywords(row: pd.Series) -> str:
    category = _safe(row, "category")
    base_kws = CATEGORY_KEYWORDS.get(category, [])
    features = _parse_features(_safe(row, "features"))
    target_words = re.split(r"[・、]", _safe(row, "target"))

    all_kws = base_kws + [f.split("配合")[0] for f in features if "配合" in f or "製" in f] + target_words
    seen: set[str] = set()
    unique = []
    for kw in all_kws:
        kw = kw.strip()
        if kw and kw not in seen and len(kw) > 1:
            seen.add(kw)
            unique.append(kw)

    return " ".join(unique)[:250]


def _amazon_attributes(row: pd.Series) -> dict[str, Any]:
    return {
        "brand":        BRAND_NAME,
        "item_volume":  _safe(row, "volume"),
        "scent":        "無香料" if "無香料" in _safe(row, "features") else "",
        "target_gender": "Female" if "女性" in _safe(row, "target") else "Unisex",
        "item_form":    "Cream" if "クリーム" in _safe(row, "product_name") else "Other",
    }


def _image_naming(row: pd.Series) -> dict[str, str]:
    code = _sku_digits(_safe(row, "product_code"))
    prefix = f"{BRAND_CODE}{code}"
    return {
        "main":         f"{prefix}_MAIN_01.jpg",
        "sub_ingredient": f"{prefix}_SUB_01.jpg",
        "scene":        f"{prefix}_SCENE_01.jpg",
        "infographic":  f"{prefix}_INFOG_01.jpg",
        "naming_rule":  f"{prefix}_{{TYPE}}_{{NUMBER}}.jpg  例: MAIN/SUB/SCENE/INFOG",
    }


def generate_amazon_listing(row: pd.Series) -> dict:
    return {
        "product_code":    _safe(row, "product_code"),
        "title":           _amazon_title(row),
        "bullets":         _amazon_bullets(row),
        "description":     _amazon_description(row),
        "search_keywords": _amazon_keywords(row),
        "category":        AMAZON_CATEGORIES.get(_safe(row, "category"), "Other"),
        "attributes":      _amazon_attributes(row),
        "image_naming":    _image_naming(row),
    }


# ──────────────────────────────────────────────
# Shopify 商品データ生成
# ──────────────────────────────────────────────

def _shopify_title(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_features(_safe(row, "features"))
    feat1 = features[0] if features else ""
    return f"{name}｜{feat1}｜{BRAND_NAME}" if feat1 else f"{name}｜{BRAND_NAME}"


def _shopify_body_html(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_features(_safe(row, "features"))
    target = _safe(row, "target")
    usage = _safe(row, "usage_scene")
    category = _safe(row, "category")

    feat_li = "\n".join(f"  <li>{f}</li>" for f in features)
    usage_scenes = re.split(r"[・、]", usage)
    scene_li = "\n".join(f"  <li>{s.strip()}</li>" for s in usage_scenes if s.strip())

    return f"""<h2>「{name}」について</h2>
<p>
毎日使うものだから、本当に良いものを選んでほしい。<br>
{BRAND_NAME}の<strong>{name}</strong>は、<strong>{features[0] if features else "こだわりの素材"}</strong>を採用した、
日々のケアをもっと丁寧にしたい方のためのアイテムです。
</p>

<h3>特徴・成分</h3>
<ul>
{feat_li}
</ul>

<h3>おすすめの使用シーン</h3>
<ul>
{scene_li}
</ul>

<h3>こんな方におすすめ</h3>
<p>{target}</p>

<h3>ブランドについて</h3>
<p>
<strong>{BRAND_NAME}</strong>は「自然の力と職人の技で、日々のケアをもっと豊かに」をコンセプトに、
成分と製法にこだわったアイテムをお届けしています。<br>
すべての製品に満足保証を設けており、安心してお試しいただけます。
</p>"""


def _shopify_tags(row: pd.Series) -> list[str]:
    category = _safe(row, "category")
    features = _parse_features(_safe(row, "features"))
    target_words = re.split(r"[・、]", _safe(row, "target"))
    base = CATEGORY_KEYWORDS.get(category, []) + [category, BRAND_NAME]
    all_tags = base + features[:3] + [t.strip() for t in target_words if t.strip()]
    seen: set[str] = set()
    return [t for t in all_tags if t and not (t in seen or seen.add(t))]  # type: ignore


def generate_shopify_product(row: pd.Series) -> dict:
    price = str(int(float(_safe(row, "price") or 0)))
    code = _safe(row, "product_code")
    return {
        "product_code": code,
        "title":        _shopify_title(row),
        "body_html":    _shopify_body_html(row),
        "vendor":       BRAND_NAME,
        "product_type": SHOPIFY_PRODUCT_TYPES.get(_safe(row, "category"), "Other"),
        "tags":         _shopify_tags(row),
        "variants": [{"price": price, "sku": code, "inventory_management": "shopify"}],
        "metafields": {
            "seo_title":       _shopify_title(row)[:60],
            "seo_description": f"{_safe(row, 'product_name')}。{_parse_features(_safe(row, 'features'))[0] if _parse_features(_safe(row, 'features')) else ''}。{BRAND_NAME}公式。"[:160],
        },
        "image_naming": _image_naming(row),
    }


# ──────────────────────────────────────────────
# 一括生成・保存
# ──────────────────────────────────────────────

def generate_all_listings(product_master: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    logger.info(f"出品データ生成中... {len(product_master)}商品")
    amazon_listings = [generate_amazon_listing(row) for _, row in product_master.iterrows()]
    shopify_products = [generate_shopify_product(row) for _, row in product_master.iterrows()]
    return amazon_listings, shopify_products


def save_amazon_listings(listings: list[dict]) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFTS_DIR / "amazon_listings.json"
    payload = {"generated_at": datetime.now().isoformat(), "listings": listings}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"Amazon出品データ保存: {path}（{len(listings)}件）")
    return path


def save_shopify_products(products: list[dict]) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFTS_DIR / "shopify_products.json"
    payload = {"generated_at": datetime.now().isoformat(), "products": products}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"Shopify商品データ保存: {path}（{len(products)}件）")
    return path
