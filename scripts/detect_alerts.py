"""
detect_alerts.py - 異常検知モジュール
"""
import pandas as pd
import numpy as np
import logging
from dataclasses import dataclass, field
from typing import List

logger = logging.getLogger(__name__)

SALES_DROP_THRESHOLD = -30.0   # 前日比 -30% 以下
AD_RATE_LIMIT = 30.0           # 広告費率 30% 以上
STOCK_DANGER_DAYS = 14         # 在庫枯渇見込み日数
CVR_LOW_THRESHOLD = 1.0        # CVR 1% 未満


@dataclass
class AlertItem:
    product_code: str
    product_name: str
    alert_type: str
    detail: str
    severity: str           # "high" / "medium" / "low"
    value: float = 0.0
    action: str = ""


def _detect_sales_drop(kpis: pd.DataFrame) -> List[AlertItem]:
    targets = kpis[(kpis["prev_sales"] > 0) & (kpis["sales_change_rate"] <= SALES_DROP_THRESHOLD)]
    return [
        AlertItem(
            product_code=r["product_code"],
            product_name=r.get("product_name", r["product_code"]),
            alert_type="売上急落",
            detail=f"前日比 {r['sales_change_rate']:+.1f}%（前日 ¥{r['prev_sales']:,.0f} → 本日 ¥{r['sales']:,.0f}）",
            severity="high",
            value=r["sales_change_rate"],
            action="競合価格・検索順位・レビュー状況を緊急確認",
        )
        for _, r in targets.iterrows()
    ]


def _detect_high_ad_rate(kpis: pd.DataFrame) -> List[AlertItem]:
    targets = kpis[kpis["ad_spend_rate"] >= AD_RATE_LIMIT]
    return [
        AlertItem(
            product_code=r["product_code"],
            product_name=r.get("product_name", r["product_code"]),
            alert_type="広告費率超過",
            detail=f"広告費率 {r['ad_spend_rate']:.1f}%（ROAS {r['roas']:.2f}x）",
            severity="high" if r["ad_spend_rate"] >= 50 else "medium",
            value=r["ad_spend_rate"],
            action="低パフォーマンスキーワード停止・入札額20〜30%削減を検討",
        )
        for _, r in targets.iterrows()
    ]


def _detect_stock_danger(kpis: pd.DataFrame, stock: pd.DataFrame) -> List[AlertItem]:
    if stock.empty:
        return []

    merged = kpis.merge(stock, on="product_code", how="inner")
    daily = np.where(merged["order_count"] > 0, merged["order_count"], merged.get("daily_sales_avg", 1))
    merged["days_remaining"] = np.where(daily > 0, merged["stock_quantity"] / daily, np.inf)

    alerts = []
    for _, r in merged[merged["days_remaining"] <= STOCK_DANGER_DAYS].iterrows():
        days = int(r["days_remaining"]) if not np.isinf(r["days_remaining"]) else 999
        alerts.append(AlertItem(
            product_code=r["product_code"],
            product_name=r.get("product_name", r["product_code"]),
            alert_type="在庫枯渇リスク",
            detail=f"残在庫 {int(r['stock_quantity'])}個 / 推定 {days}日分",
            severity="high" if days <= 7 else "medium",
            value=float(days),
            action="至急発注。安全在庫 = 販売速度 × リードタイム × 1.5 を設定推奨",
        ))
    return alerts


def _detect_low_cvr(kpis: pd.DataFrame) -> List[AlertItem]:
    if "cvr" not in kpis.columns or "clicks" not in kpis.columns:
        return []
    targets = kpis[(kpis["sales"] > 0) & (kpis["cvr"] < CVR_LOW_THRESHOLD) & (kpis["clicks"] > 0)]
    return [
        AlertItem(
            product_code=r["product_code"],
            product_name=r.get("product_name", r["product_code"]),
            alert_type="CVR低下",
            detail=f"CVR {r['cvr']:.2f}%（クリック {int(r['clicks'])}回 / 広告注文 {int(r['ad_orders'])}件）",
            severity="medium",
            value=r["cvr"],
            action="メイン画像・タイトル・バレットポイントの見直しを優先",
        )
        for _, r in targets.iterrows()
    ]


def run_all_detections(kpis: pd.DataFrame, stock: pd.DataFrame) -> pd.DataFrame:
    logger.info("異常検知を実行中...")

    all_alerts: List[AlertItem] = []
    all_alerts.extend(_detect_sales_drop(kpis))
    all_alerts.extend(_detect_high_ad_rate(kpis))
    all_alerts.extend(_detect_stock_danger(kpis, stock))
    all_alerts.extend(_detect_low_cvr(kpis))

    if not all_alerts:
        logger.info("アラートなし")
        return pd.DataFrame(columns=["product_code", "product_name", "alert_type", "detail", "severity", "value", "action"])

    df = pd.DataFrame([vars(a) for a in all_alerts])
    order = {"high": 0, "medium": 1, "low": 2}
    df["_order"] = df["severity"].map(order)
    df = df.sort_values("_order").drop(columns="_order").reset_index(drop=True)
    logger.info(f"アラート検出: {len(df)}件")
    return df
