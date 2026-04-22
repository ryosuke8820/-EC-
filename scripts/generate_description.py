"""
generate_description.py - 商品説明文自動生成

購買意欲を高めるストーリー型テキストを生成。
LLM API（Claude等）への差し替えを想定した設計。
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

GIFT_OCCASIONS: dict[str, str] = {
    "スキンケア":       "誕生日・母の日・バレンタイン・ホワイトデー",
    "ヘアケア":         "誕生日・母の日・就職祝い・プチギフト",
    "オーラルケア":     "引っ越し祝い・ギフトセット・日用品ギフト",
    "アロマ・リラックス": "新築祝い・誕生日・癒しギフト・記念日",
    "フード・ドリンク": "手土産・ホワイトデー・お中元・お歳暮",
    "寝具・インテリア": "誕生日・母の日・結婚祝い・自分へのご褒美",
}

CATEGORY_PROBLEMS: dict[str, str] = {
    "スキンケア":       "乾燥・ごわつき・毛穴の開き・季節の変わり目の肌荒れ",
    "ヘアケア":         "頭皮のベタつき・フケ・においが気になる・カラーによるダメージ",
    "オーラルケア":     "使い捨てプラスチックへの罪悪感・コストパフォーマンスへの不満",
    "アロマ・リラックス": "帰宅後のストレス・睡眠の質の低さ・在宅ワーク中の集中力低下",
    "フード・ドリンク": "カフェインの摂り過ぎ・リラックスできる飲み物が欲しい・就寝前の習慣",
    "寝具・インテリア": "朝起きると髪がパサつく・枕で肌が荒れる・質の高い睡眠を求めている",
}


def _safe(row: pd.Series, col: str, default: str = "") -> str:
    val = row.get(col, default)
    return str(val).strip() if pd.notna(val) else default


def _parse_list(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[・、,]", text) if s.strip()]


def _generate_main_description(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_list(_safe(row, "features"))
    target = _safe(row, "target")
    category = _safe(row, "category")
    problem = CATEGORY_PROBLEMS.get(category, "日常のお悩み")
    feat1 = features[0] if features else "こだわりの素材"
    feat_text = "・".join(features[:3])

    return f"""{problem}——多くの方が感じているこのお悩みに、{BRAND_NAME}は{feat1}という答えを出しました。

**{name}**は、{feat_text}を採用した、毎日のケアをもっと丁寧にしたい方のためのアイテムです。

使い続けることで感じるのは、大げさな変化ではなく、「なんとなく調子がいい」という穏やかな実感。
{target}の方々から、「続けやすい」「使い心地がいい」という声をいただいています。

成分の一つひとつにこだわり、本当に必要なものだけを配合しました。
毎日使うものだから、{BRAND_NAME}は妥協しません。"""


def _generate_gift_appeal(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    category = _safe(row, "category")
    occasions = GIFT_OCCASIONS.get(category, "誕生日・記念日・特別な贈り物")
    features = _parse_list(_safe(row, "features"))
    feat1 = features[0] if features else "上質な素材"

    return f"""「いつもありがとう」の気持ちを、{name}に込めて。

{occasions}——大切な人への贈り物に、{feat1}にこだわった上質なケアアイテムはいかがでしょうか。

{BRAND_NAME}の商品はシンプルで上品なパッケージ設計。
そのままギフトとして贈っていただける仕上がりです。

「毎日のケアを大切にしてほしい」「ゆっくり休んでほしい」——
そんな気持ちが伝わるギフトをお探しの方に、ぜひ手に取っていただきたい一品です。"""


def _generate_usage_scenes(row: pd.Series) -> str:
    usage = _safe(row, "usage_scene")
    scenes = _parse_list(usage)
    name = _safe(row, "product_name")
    features = _parse_list(_safe(row, "features"))
    feat1 = features[0] if features else ""

    scene_texts = []
    for i, scene in enumerate(scenes[:3], 1):
        if i == 1:
            scene_texts.append(f"**{scene}**\n朝の忙しい時間でも、{name}ならさっと使えます。{feat1}が肌（髪・体）を整え、一日のスタートを快適に。")
        elif i == 2:
            scene_texts.append(f"**{scene}**\n一日の疲れをねぎらうように、丁寧に使う時間を。{BRAND_NAME}の成分が、ゆったりとしたケアをサポートします。")
        else:
            scene_texts.append(f"**{scene}**\n{name}はコンパクトなサイズ感も魅力。旅行先や外出先でも、いつものケアが続けられます。")

    return "\n\n".join(scene_texts) if scene_texts else f"{usage}に最適な一品です。"


def _generate_differentiation(row: pd.Series) -> str:
    name = _safe(row, "product_name")
    features = _parse_list(_safe(row, "features"))
    category = _safe(row, "category")

    points = []
    for f in features[:4]:
        if "無香料" in f or "無着色" in f or "パラベンフリー" in f or "無添加" in f:
            points.append(f"**成分の透明性**: {f}を徹底。余分なものを加えない処方へのこだわり")
        elif "オーガニック" in f or "天然" in f or "竹" in f or "シルク" in f:
            points.append(f"**素材の本物感**: {f}の採用。自然由来の品質を日常に")
        elif "認証" in f or "品質" in f:
            points.append(f"**第三者認証・品質保証**: {f}。数字と実績で安心を提供")
        else:
            points.append(f"**{f}**: {BRAND_NAME}独自の配合・設計による差別化ポイント")

    points.append(f"**ブランドの誠実さ**: {BRAND_NAME}は全成分を公開し、製造背景の透明性にこだわっています")

    return "\n".join(f"- {p}" for p in points[:4])


def generate_product_description(row: pd.Series) -> dict:
    return {
        "product_code":     _safe(row, "product_code"),
        "product_name":     _safe(row, "product_name"),
        "main_description": _generate_main_description(row),
        "gift_appeal":      _generate_gift_appeal(row),
        "usage_scenes":     _generate_usage_scenes(row),
        "differentiation":  _generate_differentiation(row),
    }


def generate_all_descriptions(product_master: pd.DataFrame) -> list[dict]:
    logger.info(f"商品説明文生成中... {len(product_master)}商品")
    return [generate_product_description(row) for _, row in product_master.iterrows()]


def save_descriptions(descriptions: list[dict]) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAFTS_DIR / "descriptions.md"

    lines = [
        "# 商品説明集",
        "",
        f"> 生成日時: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "> このファイルは自動生成された下書きです。人が確認・修正してから使用してください。",
        "",
    ]

    for desc in descriptions:
        lines += [
            "---",
            "",
            f"## {desc['product_code']}: {desc['product_name']}",
            "",
            "### メイン説明文",
            "",
            desc["main_description"],
            "",
            "### ギフト訴求",
            "",
            desc["gift_appeal"],
            "",
            "### 使用シーン提案",
            "",
            desc["usage_scenes"],
            "",
            "### 差別化ポイント",
            "",
            desc["differentiation"],
            "",
        ]

    path.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"商品説明文保存: {path}（{len(descriptions)}件）")
    return path
