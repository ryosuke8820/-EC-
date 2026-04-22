"""
anomaly_detector.py - 異常検知モジュール
"""
import pandas as pd
import numpy as np
import logging
from dataclasses import dataclass, field
from typing import List

logger = logging.getLogger(__name__)

# アラート閾値
SALES_DROP_THRESHOLD = -30.0      # 前日比 -30% 以下
AD_SPEND_RATE_LIMIT = 30.0        # 広告費率 30% 以上
STOCK_DANGER_DAYS = 14            # 在庫枯渇見込み日数
CVR_LOW_THRESHOLD = 1.0           # CVR が 1% 未満かつ売上あり


@dataclass
class AlertItem:
    product_code: str
    product_name: str
    alert_type: str
    detail: str
    severity: str  # "high" / "medium" / "low"
    value: float = 0.0
    extra: dict = field(default_factory=dict)


def detect_sales_drop(kpis: pd.DataFrame) -> List[AlertItem]:
    alerts = []
    targets = kpis[
        (kpis["prev_sales"] > 0) & (kpis["sales_change_rate"] <= SALES_DROP_THRESHOLD)
    ]
    for _, row in targets.iterrows():
        alerts.append(AlertItem(
            product_code=row["product_code"],
            product_name=row.get("product_name", row["product_code"]),
            alert_type="売上急落",
            detail=f"前日比 {row['sales_change_rate']:+.1f}%（前日: ¥{row['prev_sales']:,.0f} → 本日: ¥{row['sales']:,.0f}）",
            severity="high",
            value=row["sales_change_rate"],
        ))
    return alerts


def detect_high_ad_spend(kpis: pd.DataFrame) -> List[AlertItem]:
    alerts = []
    targets = kpis[kpis["ad_spend_rate"] >= AD_SPEND_RATE_LIMIT]
    for _, row in targets.iterrows():
        alerts.append(AlertItem(
            product_code=row["product_code"],
            product_name=row.get("product_name", row["product_code"]),
            alert_type="広告費率超過",
            detail=f"広告費率 {row['ad_spend_rate']:.1f}%（ROAS: {row['roas']:.2f}倍）",
            severity="high" if row["ad_spend_rate"] >= 50 else "medium",
            value=row["ad_spend_rate"],
        ))
    return alerts


def detect_stock_shortage(kpis: pd.DataFrame, stock: pd.DataFrame) -> List[AlertItem]:
    alerts = []
    if stock.empty:
        return alerts

    merged = kpis.merge(stock, on="product_code", how="inner")

    daily_sales = np.where(
        merged["order_count"] > 0,
        merged["order_count"],
        merged.get("daily_sales_avg", merged["order_count"]),
    )
    days_remaining = np.where(
        daily_sales > 0,
        merged["stock_quantity"] / daily_sales,
        np.inf,
    )
    merged["days_remaining"] = days_remaining

    targets = merged[merged["days_remaining"] <= STOCK_DANGER_DAYS]
    for _, row in targets.iterrows():
        days = int(row["days_remaining"]) if not np.isinf(row["days_remaining"]) else 999
        alerts.append(AlertItem(
            product_code=row["product_code"],
            product_name=row.get("product_name", row["product_code"]),
            alert_type="在庫枯渇リスク",
            detail=f"残在庫 {int(row['stock_quantity'])}個 / 推定 {days}日分",
            severity="high" if days <= 7 else "medium",
            value=float(days),
            extra={"stock_quantity": int(row["stock_quantity"])},
        ))
    return alerts


def detect_low_cvr(kpis: pd.DataFrame) -> List[AlertItem]:
    alerts = []
    if "cvr" not in kpis.columns:
        return alerts

    targets = kpis[(kpis["sales"] > 0) & (kpis["cvr"] < CVR_LOW_THRESHOLD) & (kpis["clicks"] > 0)]
    for _, row in targets.iterrows():
        alerts.append(AlertItem(
            product_code=row["product_code"],
            product_name=row.get("product_name", row["product_code"]),
            alert_type="CVR低下",
            detail=f"CVR {row['cvr']:.2f}%（クリック数: {int(row['clicks'])}、注文数: {int(row['ad_orders'])}）",
            severity="medium",
            value=row["cvr"],
        ))
    return alerts


def run_all_detections(
    kpis: pd.DataFrame, stock: pd.DataFrame
) -> pd.DataFrame:
    logger.info("異常検知を実行中...")

    all_alerts: List[AlertItem] = []
    all_alerts.extend(detect_sales_drop(kpis))
    all_alerts.extend(detect_high_ad_spend(kpis))
    all_alerts.extend(detect_stock_shortage(kpis, stock))
    all_alerts.extend(detect_low_cvr(kpis))

    if not all_alerts:
        logger.info("アラートなし")
        return pd.DataFrame(columns=["product_code", "product_name", "alert_type", "detail", "severity", "value"])

    df = pd.DataFrame([
        {
            "product_code": a.product_code,
            "product_name": a.product_name,
            "alert_type": a.alert_type,
            "detail": a.detail,
            "severity": a.severity,
            "value": a.value,
        }
        for a in all_alerts
    ])
    severity_order = {"high": 0, "medium": 1, "low": 2}
    df["_order"] = df["severity"].map(severity_order)
    df = df.sort_values("_order").drop(columns="_order").reset_index(drop=True)

    logger.info(f"アラート検出: {len(df)}件")
    return df
