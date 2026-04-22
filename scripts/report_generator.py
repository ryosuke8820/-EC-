"""
report_generator.py - レポート・CSV出力モジュール
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"


def _ensure_output_dir():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ──────────────────────────────────────────────
# 改善アクション提案ロジック
# ──────────────────────────────────────────────

def _suggest_product_description(row: pd.Series) -> str:
    suggestions = []
    if row.get("cvr", 0) < 1.0 and row.get("clicks", 0) > 0:
        suggestions.append(
            f"「{row['product_name']}」はクリック数に対して購入率が低い（CVR {row.get('cvr', 0):.1f}%）。"
            "商品タイトル・バレットポイントに主要キーワードを追加し、"
            "メイン画像を生活シーン画像に差し替えることで購買意欲を高められる可能性があります。"
        )
    if row.get("sales_change_rate", 0) <= -30:
        suggestions.append(
            f"「{row['product_name']}」は売上が急落（前日比 {row.get('sales_change_rate', 0):+.1f}%）。"
            "競合価格・レビュー状況・検索順位を緊急確認してください。"
            "説明文中の独自価値訴求を強化することも有効です。"
        )
    return "\n".join(suggestions) if suggestions else ""


def _suggest_ad_improvement(row: pd.Series) -> str:
    suggestions = []
    rate = row.get("ad_spend_rate", 0)
    roas = row.get("roas", 0)
    if rate >= 30:
        if roas < 2:
            suggestions.append(
                f"「{row['product_name']}」は広告費率 {rate:.1f}%・ROAS {roas:.2f}倍と収益性が低い。"
                "低パフォーマンスキーワードを停止し、入札額を20〜30%削減して費用対効果を改善してください。"
                "また、ネガティブキーワードの追加で無駄なクリックを排除しましょう。"
            )
        else:
            suggestions.append(
                f"「{row['product_name']}」は広告費率 {rate:.1f}%だが ROAS {roas:.2f}倍と効率は良好。"
                "予算を維持しつつ、上位表示キーワードへの入札比率を高めることで売上拡大が見込めます。"
            )
    return "\n".join(suggestions) if suggestions else ""


def _suggest_stock_adjustment(row: pd.Series, stock: pd.DataFrame) -> str:
    if stock.empty or "product_code" not in stock.columns:
        return ""
    match = stock[stock["product_code"] == row["product_code"]]
    if match.empty:
        return ""
    qty = int(match.iloc[0].get("stock_quantity", 0))
    daily = row.get("order_count", 1) or 1
    days = qty / daily
    if days <= 14:
        return (
            f"「{row['product_name']}」の在庫は約 {int(days)} 日分（残 {qty} 個）。"
            "欠品による機会損失を防ぐため、至急発注してください。"
            "リードタイムを考慮した安全在庫（販売速度×リードタイム×1.5）を設定することを推奨します。"
        )
    return ""


def _suggest_growth(top_products: pd.DataFrame) -> str:
    if top_products.empty:
        return "売上データが取得できませんでした。"
    lines = []
    for _, row in top_products.head(3).iterrows():
        roas = row.get("roas", 0)
        lines.append(
            f"- **{row['product_name']}**（売上 ¥{row['sales']:,.0f} / 粗利率 {row.get('gross_profit_rate', 0):.1f}%）: "
            f"{'広告予算を増額して上位露出を強化' if roas >= 3 else '広告効率を改善しながら'}"
            "、バリエーション展開や同梱セット販売で客単価アップを狙えます。"
        )
    return "\n".join(lines)


def build_improvement_section(kpis: pd.DataFrame, alerts: pd.DataFrame, stock: pd.DataFrame) -> str:
    sections = []

    # 商品説明改善案
    desc_suggestions = []
    for _, row in kpis.iterrows():
        s = _suggest_product_description(row)
        if s:
            desc_suggestions.append(s)

    sections.append("### 商品説明・ページ改善案")
    if desc_suggestions:
        sections.extend(desc_suggestions)
    else:
        sections.append("現時点でページ改善が急務な商品はありません。引き続きレビュー獲得施策を継続してください。")

    # 広告改善案
    ad_suggestions = []
    for _, row in kpis.iterrows():
        s = _suggest_ad_improvement(row)
        if s:
            ad_suggestions.append(s)

    sections.append("\n### 広告改善案")
    if ad_suggestions:
        sections.extend(ad_suggestions)
    else:
        sections.append("広告費率は全商品で許容範囲内です。引き続きキーワード追加テストで機会を広げましょう。")

    # 在庫調整案
    stock_suggestions = []
    for _, row in kpis.iterrows():
        s = _suggest_stock_adjustment(row, stock)
        if s:
            stock_suggestions.append(s)

    sections.append("\n### 在庫調整案")
    if stock_suggestions:
        sections.extend(stock_suggestions)
    else:
        sections.append("在庫は全商品で14日以上の余裕があります。需要予測に基づく次回発注タイミングを確認してください。")

    # 売れ筋商品の伸ばし方
    sections.append("\n### 売れ筋商品の伸ばし方")
    top = kpis.nlargest(5, "sales")
    sections.append(_suggest_growth(top))

    return "\n\n".join(sections)


# ──────────────────────────────────────────────
# レポート本体生成
# ──────────────────────────────────────────────

def generate_report(
    kpis: pd.DataFrame,
    alerts: pd.DataFrame,
    stock: pd.DataFrame,
    report_date: str | None = None,
) -> str:
    date_str = report_date or datetime.now().strftime("%Y-%m-%d")

    total_sales = kpis["sales"].sum()
    total_profit = kpis["gross_profit"].sum()
    total_ad = kpis.get("ad_spend", pd.Series([0])).sum() if "ad_spend" in kpis.columns else 0
    overall_profit_rate = (total_profit / total_sales * 100) if total_sales > 0 else 0

    lines = [
        f"# EC日次レポート　{date_str}",
        "",
        "## サマリー",
        "",
        f"| 指標 | 値 |",
        f"|------|-----|",
        f"| 総売上 | ¥{total_sales:,.0f} |",
        f"| 総粗利 | ¥{total_profit:,.0f}（粗利率 {overall_profit_rate:.1f}%）|",
        f"| 広告費合計 | ¥{total_ad:,.0f} |",
        f"| アラート件数 | {len(alerts)}件 |",
        "",
    ]

    # 要注意商品
    lines += ["## 要注意商品", ""]
    if alerts.empty:
        lines.append("本日のアラートはありません。")
    else:
        severity_label = {"high": "🔴 緊急", "medium": "🟡 注意", "low": "🟢 参考"}
        for _, row in alerts.iterrows():
            label = severity_label.get(row["severity"], row["severity"])
            lines.append(f"- {label} **{row['product_name']}** — {row['alert_type']}: {row['detail']}")
    lines.append("")

    # KPIランキング（売上上位5件）
    lines += ["## 売上ランキング TOP5", ""]
    top5 = kpis.nlargest(5, "sales")[
        ["product_name", "sales", "order_count", "gross_profit_rate", "roas"]
    ].reset_index(drop=True)
    lines.append("| 商品名 | 売上 | 注文数 | 粗利率 | ROAS |")
    lines.append("|--------|------|--------|--------|------|")
    for _, row in top5.iterrows():
        lines.append(
            f"| {row['product_name']} "
            f"| ¥{row['sales']:,.0f} "
            f"| {int(row['order_count'])} "
            f"| {row.get('gross_profit_rate', 0):.1f}% "
            f"| {row.get('roas', 0):.2f}x |"
        )
    lines.append("")

    # 改善アクション提案
    lines += ["## 改善アクション提案", ""]
    lines.append(build_improvement_section(kpis, alerts, stock))
    lines.append("")
    lines += [
        "---",
        f"*このレポートは {datetime.now().strftime('%Y-%m-%d %H:%M')} に自動生成されました。*",
    ]

    return "\n".join(lines)


# ──────────────────────────────────────────────
# ファイル出力
# ──────────────────────────────────────────────

def save_report(content: str, filename: str = "daily_report.md"):
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    path.write_text(content, encoding="utf-8")
    logger.info(f"レポート出力: {path}")


def save_kpi_csv(kpis: pd.DataFrame, filename: str = "kpi_summary.csv"):
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    kpis.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"KPI CSV出力: {path}")


def save_alert_csv(alerts: pd.DataFrame, filename: str = "alert_items.csv"):
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    alerts.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"アラート CSV出力: {path}")


def run_all_outputs(
    kpis: pd.DataFrame,
    alerts: pd.DataFrame,
    stock: pd.DataFrame,
    report_date: str | None = None,
):
    logger.info("レポート・CSV生成中...")
    report = generate_report(kpis, alerts, stock, report_date)
    save_report(report)
    save_kpi_csv(kpis)
    save_alert_csv(alerts)
    print(report)
