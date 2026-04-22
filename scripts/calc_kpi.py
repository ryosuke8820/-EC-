"""
calc_kpi.py - 商品別KPI算出モジュール
"""
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


def _calc_base_kpis(orders: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        orders.groupby("product_code")
        .agg(
            product_name=("product_name", "first"),
            category=("category", "first") if "category" in orders.columns else ("product_name", "first"),
            sales=("sales_amount", "sum"),
            order_count=("quantity", "sum"),
            cost_price=("cost_price", "first"),
        )
        .reset_index()
    )
    if "category" not in orders.columns:
        grouped["category"] = ""

    grouped["gross_profit"] = grouped["sales"] - grouped["cost_price"].fillna(0) * grouped["order_count"]
    grouped["gross_profit_rate"] = np.where(
        grouped["sales"] > 0,
        (grouped["gross_profit"] / grouped["sales"] * 100).round(1),
        0.0,
    )
    return grouped


def _attach_ad_metrics(kpis: pd.DataFrame, ads: pd.DataFrame) -> pd.DataFrame:
    if ads.empty:
        kpis["ad_spend"] = 0.0
        kpis["clicks"] = 0
        kpis["ad_orders"] = 0
        kpis["ad_spend_rate"] = 0.0
        kpis["roas"] = 0.0
        return kpis

    ad_summary = (
        ads.groupby("product_code")
        .agg(ad_spend=("ad_spend", "sum"), clicks=("clicks", "sum"), ad_orders=("orders", "sum"))
        .reset_index()
    )
    kpis = kpis.merge(ad_summary, on="product_code", how="left")
    kpis["ad_spend"] = kpis["ad_spend"].fillna(0)
    kpis["clicks"] = kpis["clicks"].fillna(0).astype(int)
    kpis["ad_orders"] = kpis["ad_orders"].fillna(0).astype(int)

    kpis["ad_spend_rate"] = np.where(
        kpis["sales"] > 0,
        (kpis["ad_spend"] / kpis["sales"] * 100).round(1),
        0.0,
    )
    kpis["roas"] = np.where(
        kpis["ad_spend"] > 0,
        (kpis["sales"] / kpis["ad_spend"]).round(2),
        0.0,
    )
    return kpis


def _attach_cvr(kpis: pd.DataFrame) -> pd.DataFrame:
    kpis["cvr"] = np.where(
        kpis["clicks"] > 0,
        (kpis["ad_orders"] / kpis["clicks"] * 100).round(2),
        0.0,
    )
    return kpis


def _attach_prev_day_comparison(kpis: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    if "order_date" not in orders.columns:
        kpis["prev_sales"] = 0.0
        kpis["sales_change_rate"] = 0.0
        return kpis

    latest = orders["order_date"].max()
    prev_day = latest - pd.Timedelta(days=1)

    prev = (
        orders[orders["order_date"] == prev_day]
        .groupby("product_code")["sales_amount"]
        .sum()
        .reset_index()
        .rename(columns={"sales_amount": "prev_sales"})
    )
    kpis = kpis.merge(prev, on="product_code", how="left")
    kpis["prev_sales"] = kpis["prev_sales"].fillna(0)
    kpis["sales_change_rate"] = np.where(
        kpis["prev_sales"] > 0,
        ((kpis["sales"] - kpis["prev_sales"]) / kpis["prev_sales"] * 100).round(1),
        0.0,
    )
    return kpis


def build_kpi_table(orders: pd.DataFrame, ads: pd.DataFrame) -> pd.DataFrame:
    logger.info("KPIを計算中...")

    kpis = _calc_base_kpis(orders)
    kpis = _attach_ad_metrics(kpis, ads)
    kpis = _attach_cvr(kpis)
    kpis = _attach_prev_day_comparison(kpis, orders)

    col_order = [
        "product_code", "product_name", "category",
        "sales", "order_count", "gross_profit", "gross_profit_rate",
        "ad_spend", "ad_spend_rate", "roas",
        "clicks", "ad_orders", "cvr",
        "prev_sales", "sales_change_rate",
    ]
    return kpis[[c for c in col_order if c in kpis.columns]]
