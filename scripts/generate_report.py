"""
generate_report.py - 日次ECレポート・CSV出力モジュール
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"


def _ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ──────────────────────────────────────────────
# レポート各セクション生成
# ──────────────────────────────────────────────

def _format_summary(kpis: pd.DataFrame) -> str:
    total_sales = kpis["sales"].sum()
    total_profit = kpis["gross_profit"].sum()
    total_ad = kpis["ad_spend"].sum() if "ad_spend" in kpis.columns else 0
    profit_rate = (total_profit / total_sales * 100) if total_sales > 0 else 0

    return (
        "## サマリー\n\n"
        "| 指標 | 値 |\n"
        "|------|-----|\n"
        f"| 総売上 | ¥{total_sales:,.0f} |\n"
        f"| 総粗利 | ¥{total_profit:,.0f}（粗利率 {profit_rate:.1f}%）|\n"
        f"| 広告費合計 | ¥{total_ad:,.0f} |\n"
        f"| 取扱商品数 | {len(kpis)}種 |\n"
    )


def _format_alert_section(alerts: pd.DataFrame) -> str:
    lines = ["## 要注意商品\n"]
    if alerts.empty:
        lines.append("本日のアラートはありません。引き続き各指標を継続モニタリングしてください。")
        return "\n".join(lines)

    severity_label = {"high": "🔴 緊急", "medium": "🟡 注意", "low": "🟢 参考"}
    for _, row in alerts.iterrows():
        label = severity_label.get(row["severity"], row["severity"])
        action = f"（推奨対応: {row['action']}）" if row.get("action") else ""
        lines.append(f"- {label} **{row['product_name']}** — {row['alert_type']}: {row['detail']}{action}")
    return "\n".join(lines)


def _format_ranking(kpis: pd.DataFrame) -> str:
    top5 = kpis.nlargest(5, "sales").reset_index(drop=True)
    lines = [
        "## 売上ランキング TOP5\n",
        "| # | 商品名 | 売上 | 注文数 | 粗利率 | ROAS |",
        "|---|--------|------|--------|--------|------|",
    ]
    for i, (_, row) in enumerate(top5.iterrows(), 1):
        lines.append(
            f"| {i} | {row['product_name']} "
            f"| ¥{row['sales']:,.0f} "
            f"| {int(row['order_count'])} "
            f"| {row.get('gross_profit_rate', 0):.1f}% "
            f"| {row.get('roas', 0):.2f}x |"
        )
    return "\n".join(lines)


# ──────────────────────────────────────────────
# 改善提案セクション生成
# ──────────────────────────────────────────────

def _suggest_product_improvements(kpis: pd.DataFrame) -> str:
    lines = ["### 商品ページ・説明文の改善案\n"]
    found = False

    for _, row in kpis.iterrows():
        cvr = row.get("cvr", 0)
        clicks = row.get("clicks", 0)
        change = row.get("sales_change_rate", 0)
        name = row["product_name"]

        if cvr < 1.0 and clicks > 50:
            lines.append(
                f"- **{name}**（CVR {cvr:.1f}%）: クリック数は十分だが購入に繋がっていない。"
                "メイン画像を生活シーン写真に差し替え、バレットポイントの先頭に最大の差別化ポイントを移動することを推奨。"
            )
            found = True
        if change <= -30:
            lines.append(
                f"- **{name}**（前日比 {change:+.1f}%）: 急落の原因を特定するため、"
                "検索順位・競合価格・レビュー件数の変化を即確認。説明文の鮮度も見直し検討。"
            )
            found = True

    if not found:
        lines.append("現時点で緊急の改善が必要な商品ページはありません。定期的なA/Bテストで継続改善しましょう。")
    return "\n".join(lines)


def _suggest_ad_improvements(kpis: pd.DataFrame) -> str:
    lines = ["### 広告改善案\n"]
    found = False

    for _, row in kpis.iterrows():
        rate = row.get("ad_spend_rate", 0)
        roas = row.get("roas", 0)
        name = row["product_name"]

        if rate >= 30 and roas < 2:
            lines.append(
                f"- **{name}**（広告費率 {rate:.1f}% / ROAS {roas:.2f}x）: 収益性が低い。"
                "低パフォーマンスキーワードを停止し、入札額を20〜30%削減。"
                "ネガティブキーワードを追加して無駄クリックを排除してください。"
            )
            found = True
        elif rate >= 30 and roas >= 2:
            lines.append(
                f"- **{name}**（広告費率 {rate:.1f}% / ROAS {roas:.2f}x）: ROASは健全。"
                "上位表示キーワードへの入札比率を高め、予算上限を引き上げて規模拡大を狙えます。"
            )
            found = True

    if not found:
        lines.append("広告費率は全商品で許容範囲内です。引き続きキーワード追加テストで機会を拡大しましょう。")
    return "\n".join(lines)


def _suggest_stock_strategy(kpis: pd.DataFrame, stock: pd.DataFrame) -> str:
    lines = ["### 在庫戦略\n"]
    found = False

    if stock.empty:
        lines.append("在庫データがありません。stock.csvを更新してください。")
        return "\n".join(lines)

    import numpy as np
    merged = kpis.merge(stock, on="product_code", how="inner")
    for _, row in merged.iterrows():
        qty = int(row.get("stock_quantity", 0))
        daily = row.get("order_count", 1) or 1
        days = qty / daily if daily > 0 else 999
        name = row["product_name"]

        if days <= 14:
            lines.append(
                f"- **{name}**（残 {qty}個 / 約{int(days)}日分）: 欠品リスク高。"
                "リードタイムを考慮して至急発注。安全在庫 = 日次販売数 × リードタイム日数 × 1.5 を目安に設定。"
            )
            found = True
        elif days >= 90:
            lines.append(
                f"- **{name}**（残 {qty}個 / 約{int(days)}日分）: 過剰在庫の可能性。"
                "セット販売・クーポン施策で回転率を上げ、キャッシュフロー改善を検討してください。"
            )
            found = True

    if not found:
        lines.append("在庫水準は全商品で適正範囲内です。季節需要・販促計画に合わせた次回発注タイミングを確認してください。")
    return "\n".join(lines)


def _suggest_growth(kpis: pd.DataFrame) -> str:
    lines = ["### 売れ筋商品の伸ばし方\n"]
    top3 = kpis.nlargest(3, "sales")

    for _, row in top3.iterrows():
        roas = row.get("roas", 0)
        gp_rate = row.get("gross_profit_rate", 0)
        name = row["product_name"]

        if roas >= 3 and gp_rate >= 50:
            strategy = "広告予算を増額して検索露出を最大化。バリエーション展開（サイズ・香り違い等）で客単価アップも狙えます。"
        elif gp_rate >= 60:
            strategy = "粗利率が高い優良商品。ギフトセット販売・定期購入プランの導入でLTVを向上させましょう。"
        else:
            strategy = "売上規模は大きいが収益改善余地あり。広告効率の最適化と原価交渉を並行して進めてください。"

        lines.append(
            f"- **{name}**（売上 ¥{row['sales']:,.0f} / 粗利率 {gp_rate:.1f}% / ROAS {roas:.2f}x）\n"
            f"  → {strategy}"
        )

    return "\n".join(lines)


def _build_improvement_section(kpis: pd.DataFrame, alerts: pd.DataFrame, stock: pd.DataFrame) -> str:
    parts = [
        "## 改善アクション提案\n",
        _suggest_product_improvements(kpis),
        "",
        _suggest_ad_improvements(kpis),
        "",
        _suggest_stock_strategy(kpis, stock),
        "",
        _suggest_growth(kpis),
    ]
    return "\n".join(parts)


# ──────────────────────────────────────────────
# レポート本体
# ──────────────────────────────────────────────

def build_report(
    kpis: pd.DataFrame,
    alerts: pd.DataFrame,
    stock: pd.DataFrame,
    report_date: str | None = None,
) -> str:
    date_str = report_date or datetime.now().strftime("%Y-%m-%d")

    sections = [
        f"# 日次ECレポート　{date_str}\n",
        _format_summary(kpis),
        "",
        _format_alert_section(alerts),
        "",
        _format_ranking(kpis),
        "",
        _build_improvement_section(kpis, alerts, stock),
        "",
        "---",
        f"*このレポートは {datetime.now().strftime('%Y-%m-%d %H:%M')} に自動生成されました。*",
    ]
    return "\n".join(sections)


def save_report(content: str, filename: str = "daily_report.md") -> None:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    path.write_text(content, encoding="utf-8")
    logger.info(f"レポート出力: {path}")


def save_kpi_csv(kpis: pd.DataFrame, filename: str = "kpi_summary.csv") -> None:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    kpis.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"KPI CSV出力: {path}")


def save_alert_csv(alerts: pd.DataFrame, filename: str = "alert_items.csv") -> None:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    alerts.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info(f"アラート CSV出力: {path}")


def run_all_outputs(
    kpis: pd.DataFrame,
    alerts: pd.DataFrame,
    stock: pd.DataFrame,
    report_date: str | None = None,
) -> None:
    logger.info("レポート・CSV生成中...")
    report = build_report(kpis, alerts, stock, report_date)
    save_report(report)
    save_kpi_csv(kpis)
    save_alert_csv(alerts)
    print(report)
