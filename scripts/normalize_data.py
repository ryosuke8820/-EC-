"""
normalize_data.py - データ読み込み・正規化・統合モジュール
"""
import pandas as pd
from pathlib import Path
from typing import Dict
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
MASTER_DIR = BASE_DIR / "master"


def _load_csv(path: Path, required: bool = True) -> pd.DataFrame:
    if not path.exists():
        if required:
            raise FileNotFoundError(f"必須ファイルが見つかりません: {path}")
        logger.warning(f"ファイルが見つかりません（スキップ）: {path}")
        return pd.DataFrame()
    df = pd.read_csv(path)
    logger.info(f"読み込み完了: {path.name}（{len(df)}件）")
    return df


def load_all_data() -> Dict[str, pd.DataFrame]:
    return {
        "product_master": _load_csv(INPUT_DIR / "product_master.csv"),
        "cost_master":    _load_csv(MASTER_DIR / "cost_master.csv", required=False),
        "amazon_orders":  _load_csv(INPUT_DIR / "amazon_orders.csv"),
        "shopify_orders": _load_csv(INPUT_DIR / "shopify_orders.csv"),
        "ads":            _load_csv(INPUT_DIR / "ads.csv", required=False),
        "stock":          _load_csv(INPUT_DIR / "stock.csv", required=False),
    }


def normalize_product_code(df: pd.DataFrame, col: str = "product_code") -> pd.DataFrame:
    if col in df.columns:
        df = df.copy()
        df[col] = df[col].astype(str).str.upper().str.strip()
    return df


def normalize_dates(df: pd.DataFrame, col: str = "order_date") -> pd.DataFrame:
    if col in df.columns:
        df = df.copy()
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.normalize()
    return df


def _prepare_channel_orders(df: pd.DataFrame, channel: str) -> pd.DataFrame:
    df = df.copy()
    df = normalize_product_code(df)
    df = normalize_dates(df)
    df["channel"] = channel
    return df


def _merge_masters(
    orders: pd.DataFrame,
    product_master: pd.DataFrame,
    cost_master: pd.DataFrame,
) -> pd.DataFrame:
    pm = normalize_product_code(product_master.copy())

    # product_masterから注文データに存在しない列だけ追加
    merge_cols = ["product_code"]
    for col in ["product_name", "category", "cost_price"]:
        if col in pm.columns and col not in orders.columns:
            merge_cols.append(col)

    if len(merge_cols) > 1:
        orders = orders.merge(pm[merge_cols], on="product_code", how="left")

    # cost_masterが存在する場合はcost_priceを上書き
    if not cost_master.empty and "cost_price" in cost_master.columns:
        cm = normalize_product_code(cost_master[["product_code", "cost_price"]].copy())
        orders = orders.drop(columns=["cost_price"], errors="ignore")
        orders = orders.merge(cm, on="product_code", how="left")

    return orders


def build_unified_dataset(data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    logger.info("データ統合・正規化を開始...")

    amazon = _prepare_channel_orders(data["amazon_orders"], "Amazon")
    shopify = _prepare_channel_orders(data["shopify_orders"], "Shopify")
    orders = pd.concat([amazon, shopify], ignore_index=True)
    logger.info(f"注文統合: Amazon {len(amazon)}件 + Shopify {len(shopify)}件 = {len(orders)}件")

    orders = _merge_masters(orders, data["product_master"], data.get("cost_master", pd.DataFrame()))

    ads = pd.DataFrame()
    raw_ads = data.get("ads", pd.DataFrame())
    if not raw_ads.empty:
        ads = normalize_product_code(raw_ads.copy())
        ads = normalize_dates(ads, col="date")
        ads.rename(columns={"date": "order_date"}, inplace=True)

    stock = pd.DataFrame()
    raw_stock = data.get("stock", pd.DataFrame())
    if not raw_stock.empty:
        stock = normalize_product_code(raw_stock.copy())

    return {
        "orders": orders,
        "ads": ads,
        "stock": stock,
        "product_master": normalize_product_code(data["product_master"].copy()),
    }
