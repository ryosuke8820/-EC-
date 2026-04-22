"""
data_loader.py - CSVファイル読み込みモジュール
"""
import pandas as pd
from pathlib import Path
from typing import Dict
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
MASTER_DIR = BASE_DIR / "master"


def load_csv(path: Path, required: bool = True) -> pd.DataFrame:
    if not path.exists():
        if required:
            raise FileNotFoundError(f"必須ファイルが見つかりません: {path}")
        logger.warning(f"ファイルが見つかりません（スキップ）: {path}")
        return pd.DataFrame()
    return pd.read_csv(path)


def load_amazon_orders() -> pd.DataFrame:
    return load_csv(INPUT_DIR / "amazon_orders.csv")


def load_shopify_orders() -> pd.DataFrame:
    return load_csv(INPUT_DIR / "shopify_orders.csv")


def load_ads() -> pd.DataFrame:
    return load_csv(INPUT_DIR / "ads.csv", required=False)


def load_stock() -> pd.DataFrame:
    return load_csv(INPUT_DIR / "stock.csv", required=False)


def load_product_master() -> pd.DataFrame:
    return load_csv(MASTER_DIR / "product_master.csv")


def load_cost_master() -> pd.DataFrame:
    return load_csv(MASTER_DIR / "cost_master.csv")


def load_all() -> Dict[str, pd.DataFrame]:
    logger.info("全CSVファイルを読み込み中...")
    return {
        "amazon": load_amazon_orders(),
        "shopify": load_shopify_orders(),
        "ads": load_ads(),
        "stock": load_stock(),
        "product_master": load_product_master(),
        "cost_master": load_cost_master(),
    }
