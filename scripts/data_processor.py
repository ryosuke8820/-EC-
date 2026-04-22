"""
data_processor.py - データ整形・統合モジュール
"""
import pandas as pd
from typing import Dict
import logging

logger = logging.getLogger(__name__)

DATE_COL = "order_date"
PRODUCT_COL = "product_code"


def normalize_dates(df: pd.DataFrame, col: str = DATE_COL) -> pd.DataFrame:
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.normalize()
    return df


def normalize_product_code(df: pd.DataFrame, col: str = PRODUCT_COL) -> pd.DataFrame:
    if col in df.columns:
        df[col] = df[col].astype(str).str.upper().str.strip()
    return df


def prepare_amazon(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = normalize_dates(df)
    df = normalize_product_code(df)
    df["channel"] = "Amazon"
    required = [PRODUCT_COL, DATE_COL, "quantity", "sales_amount"]
    return df[required + ["channel"] + [c for c in df.columns if c not in required + ["channel"]]]


def prepare_shopify(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = normalize_dates(df)
    df = normalize_product_code(df)
    df["channel"] = "Shopify"
    required = [PRODUCT_COL, DATE_COL, "quantity", "sales_amount"]
    return df[required + ["channel"] + [c for c in df.columns if c not in required + ["channel"]]]


def merge_orders(amazon: pd.DataFrame, shopify: pd.DataFrame) -> pd.DataFrame:
    combined = pd.concat([amazon, shopify], ignore_index=True)
    logger.info(f"注文統合: Amazon {len(amazon)}件 + Shopify {len(shopify)}件 = {len(combined)}件")
    return combined


def prepare_ads(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = normalize_dates(df, col="date")
    df = normalize_product_code(df)
    df.rename(columns={"date": DATE_COL}, inplace=True)
    return df


def prepare_stock(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    return normalize_product_code(df)


def attach_masters(
    orders: pd.DataFrame,
    product_master: pd.DataFrame,
    cost_master: pd.DataFrame,
) -> pd.DataFrame:
    for master in [product_master, cost_master]:
        master = normalize_product_code(master)

    orders = orders.merge(
        normalize_product_code(product_master.copy()),
        on=PRODUCT_COL,
        how="left",
    )
    orders = orders.merge(
        normalize_product_code(cost_master.copy()),
        on=PRODUCT_COL,
        how="left",
    )
    return orders


def build_unified_dataset(data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    logger.info("データ整形・統合を開始...")

    amazon = prepare_amazon(data["amazon"])
    shopify = prepare_shopify(data["shopify"])
    orders = merge_orders(amazon, shopify)
    orders = attach_masters(orders, data["product_master"], data["cost_master"])

    ads = prepare_ads(data["ads"]) if not data["ads"].empty else pd.DataFrame()
    stock = prepare_stock(data["stock"]) if not data["stock"].empty else pd.DataFrame()

    return {"orders": orders, "ads": ads, "stock": stock}
