"""
generate_ads.py - Amazon広告・Meta広告コピー自動生成
"""
import re
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DRAFTS_DIR = BASE_DIR / "drafts"

BRAND_NAME = "NatureCraft"

AMAZON_AD_CTAS = ["今すぐチェック", "詳細を見る", "カートに追加"]
META_CTAS = ["SHOP_NOW", "LEARN_MORE", "SIGN_UP"]

CATEGORY_HOOKS: dict[str, str] = {
    "スキンケア":       "乾燥肌に悩んでいませんか？",
    "ヘアケア":         "頭皮ケア、ちゃんとできていますか？",
    "オーラルケア":     "毎日の歯磨きを、もっとエコに。",
    "アロマ・リラックス": "帰宅後のリセット、できていますか？",
    "フード・ドリンク": "夜のカフェインが気になる方へ。",
    "寝具・インテリア": "眠っている間も、美容ケアを。",
}


def _safe(row: pd.Series, col: str, default: str = "") -> str:
    val = row.get(col, default)
    return str(val).strip() if pd.notna(val) else default


def _parse_list(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[・、,]", text) if s.strip()]


# ──────────────────────────────────────────────
# Amazon広告コピー
# ──────────────────────────────────────────────

def _amazon_headline(row: pd.Series) -> str:
    """スポンサープロダクト広告ヘッドライン（30文字以内）"""
    name = _safe(row, "product_name")
    features = _parse_list(_safe(row, "features"))
    feat = features[0][:10] if features else ""
    headline = f"{feat}の{name}"
    return headline[:30]


def _amazon_brand_headline(row: pd.Series) -> str:
    """スポンサーブランド広告テキスト（50文字以内）"""
    category = _safe(row, "category")
    hook = CATEGORY_HOOKS.get(category, f"{_safe(row, 'product_name')}で毎日のケアを。")
    return f"{hook} {BRAND_NAME}で解決。"[:50]


def _amazon_keywords(row: pd.Series) -> list[str]:
    """広告キーワードリスト"""
    features = _parse_list(_safe(row, "features"))
    name = _safe(row, "product_name")
    category = _safe(row, "category")
    return list({name, category} | {f.split("配合")[0] for f in features if len(f) > 2})[:10]


def generate_amazon_ad_copy(row: pd.Series) -> dict:
    return {
        "product_code":       _safe(row, "product_code"),
        "product_name":       _safe(row, "product_name"),
        "sponsored_product": {
            "headline":       _amazon_headline(row),
            "cta":            AMAZON_AD_CTAS[0],
        },
        "sponsored_brand": {
            "headline":       _amazon_brand_headline(row),
            "logo_required":  True,
            "cta":            AMAZON_AD_CTAS[1],
        },
        "keywords": {
            "exact":  _amazon_keywords(row),
            "broad":  [f"{k} おすすめ" for k in _amazon_keywords(row)[:5]],
            "phrase": [f"おすすめ {k}" for k in _amazon_keywords(row)[:5]],
        },
    }


# ──────────────────────────────────────────────
# Meta広告コピー（Facebook / Instagram）
# ──────────────────────────────────────────────

def _meta_primary_text(row: pd.Series) -> str:
    """プライマリテキスト（125文字推奨）"""
    name = _safe(row, "product_name")
    category = _safe(row, "category")
    hook = CATEGORY_HOOKS.get(category, "毎日のケアを、もっと丁寧に。")
    features = _parse_list(_safe(row, "features"))
    feat1 = features[0] if features else "こだわりの素材"

    text = f"{hook}\n\n{BRAND_NAME}の{name}は、{feat1}を採用した本格ケアアイテム。毎日続けやすい使い心地で、じっくりとケアを楽しめます。"
    return text[:300]


def _meta_headline(row: pd.Series) -> str:
    """Meta広告ヘッドライン（40文字以内）"""
    name = _safe(row, "product_name")
    return f"{BRAND_NAME} | {name}"[:40]


def _meta_description(row: pd.Series) -> str:
    """Meta広告説明文（30文字以内）"""
    features = _parse_list(_safe(row, "features"))
    return (features[0] if features else "自然派ケアアイテム")[:30]


def _meta_audience(row: pd.Series) -> dict:
    """ターゲットオーディエンス設定案"""
    target = _safe(row, "target")
    age_match = re.search(r"(\d+)〜(\d+)代", target)
    age_range = {"min": 20, "max": 50}
    if age_match:
        low = int(age_match.group(1))
        high = int(age_match.group(2)) + 9
        age_range = {"min": low, "max": high}
    gender = "female" if "女性" in target else "all"
    return {
        "age_range": age_range,
        "gender": gender,
        "interests": ["スキンケア", "オーガニック", "ナチュラルコスメ", "健康・美容"],
        "custom_audiences": ["サイト訪問者", "カート放棄ユーザー"],
    }


def _meta_creatives(row: pd.Series) -> list[dict]:
    """推奨クリエイティブパターン"""
    name = _safe(row, "product_name")
    return [
        {"type": "シングル画像", "caption": f"{name}の使用シーン写真（明るい自然光）"},
        {"type": "カルーセル",   "caption": f"1枚目: 商品写真 / 2枚目: 成分クローズアップ / 3枚目: お客様の声"},
        {"type": "リール動画",   "caption": f"15秒: 開封〜使用シーンの動画（BGMあり）"},
    ]


def generate_meta_ad_copy(row: pd.Series) -> dict:
    return {
        "product_code":   _safe(row, "product_code"),
        "product_name":   _safe(row, "product_name"),
        "copy": {
            "primary_text": _meta_primary_text(row),
            "headline":     _meta_headline(row),
            "description":  _meta_description(row),
            "cta":          META_CTAS[0],
        },
        "audience":        _meta_audience(row),
        "creatives":       _meta_creatives(row),
    }


# ──────────────────────────────────────────────
# 一括生成・保存
# ──────────────────────────────────────────────

def generate_all_ads(product_master: pd.DataFrame) -> list[dict]:
    logger.info(f"広告コピー生成中... {len(product_master)}商品")
    return [
        {
            "product_code": _safe(row, "product_code"),
            "product_name": _safe(row, "product_name"),
            "amazon":       generate_amazon_ad_copy(row),
            "meta":         generate_meta_ad_copy(row),
        }
        for _, row in product_master.iterrows()
    ]


def save_ads(ads_data: list[dict]) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFTS_DIR / "ads.md"

    lines = [
        "# 広告コピー集",
        "",
        f"> 生成日時: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "> このファイルは自動生成された下書きです。人が確認・修正してから使用してください。",
        "",
    ]

    for item in ads_data:
        az = item["amazon"]
        mt = item["meta"]
        kws = az.get("keywords", {})
        copy = mt.get("copy", {})
        audience = mt.get("audience", {})

        lines += [
            "---",
            "",
            f"## {item['product_code']}: {item['product_name']}",
            "",
            "### Amazon広告",
            "",
            f"**スポンサープロダクト ヘッドライン**: {az['sponsored_product']['headline']}",
            f"**スポンサーブランド ヘッドライン**: {az['sponsored_brand']['headline']}",
            "",
            "**推奨キーワード（完全一致）**:",
            "  " + "、".join(kws.get("exact", [])),
            "",
            "### Meta広告（Facebook / Instagram）",
            "",
            f"**プライマリテキスト**:",
            copy.get("primary_text", ""),
            "",
            f"**ヘッドライン**: {copy.get('headline', '')}",
            f"**説明文**: {copy.get('description', '')}",
            f"**CTA**: {copy.get('cta', '')}",
            "",
            "**ターゲット設定案**:",
            f"  年齢: {audience.get('age_range', {}).get('min', 20)}〜{audience.get('age_range', {}).get('max', 50)}歳",
            f"  性別: {audience.get('gender', 'all')}",
            "",
            "**推奨クリエイティブ**:",
        ]
        for cr in mt.get("creatives", []):
            lines.append(f"  - {cr['type']}: {cr['caption']}")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"広告コピー保存: {path}（{len(ads_data)}商品分）")
    return path
