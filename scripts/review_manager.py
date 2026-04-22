"""
review_manager.py - レビュー管理・承認フロー・API連携スタブ

承認フロー:
  draft    → 自動生成済み・レビュー待ち
  approved → 人が承認済み → API反映対象
  rejected → 差し戻し → 次回実行時に再生成
"""
import json
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
REVIEW_DIR = BASE_DIR / "review"
DRAFTS_DIR = BASE_DIR / "drafts"

REVIEW_CSV = REVIEW_DIR / "review_sheet.csv"

STATUS_DRAFT = "draft"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"

REVIEW_COLUMNS = ["product_code", "product_name", "status", "comment", "updated_at"]


class ReviewManager:
    """出品データのレビュー・承認フロー管理"""

    def __init__(self, review_path: Path = REVIEW_CSV):
        self.review_path = review_path
        self.review_path.parent.mkdir(parents=True, exist_ok=True)

    # ──────────────────────────────────────────────
    # CSV 読み書き
    # ──────────────────────────────────────────────

    def load(self) -> pd.DataFrame:
        if not self.review_path.exists():
            return pd.DataFrame(columns=REVIEW_COLUMNS)
        return pd.read_csv(self.review_path)

    def save(self, df: pd.DataFrame) -> None:
        df.to_csv(self.review_path, index=False, encoding="utf-8-sig")
        logger.info(f"レビューシート保存: {self.review_path}（{len(df)}件）")

    # ──────────────────────────────────────────────
    # 初期化・更新
    # ──────────────────────────────────────────────

    def initialize(self, product_master: pd.DataFrame) -> pd.DataFrame:
        """商品マスタからレビューシートを初期化（既存エントリは保持）"""
        existing = self.load()
        existing_codes = set(existing["product_code"].tolist()) if not existing.empty else set()

        new_rows = []
        for _, row in product_master.iterrows():
            code = str(row["product_code"]).upper().strip()
            if code not in existing_codes:
                new_rows.append({
                    "product_code": code,
                    "product_name": row.get("product_name", ""),
                    "status":       STATUS_DRAFT,
                    "comment":      "",
                    "updated_at":   datetime.now().strftime("%Y-%m-%d %H:%M"),
                })

        if new_rows:
            new_df = pd.DataFrame(new_rows)
            df = pd.concat([existing, new_df], ignore_index=True) if not existing.empty else new_df
            logger.info(f"新規レビューエントリ追加: {len(new_rows)}件")
        else:
            df = existing
            logger.info("新規エントリなし（全商品既存）")

        self.save(df)
        return df

    def update_status(self, product_code: str, status: str, comment: str = "") -> None:
        """指定商品のステータスを更新"""
        if status not in (STATUS_DRAFT, STATUS_APPROVED, STATUS_REJECTED):
            raise ValueError(f"無効なステータス: {status}")

        df = self.load()
        mask = df["product_code"] == product_code.upper()
        if not mask.any():
            raise KeyError(f"商品コードが見つかりません: {product_code}")

        df.loc[mask, "status"] = status
        df.loc[mask, "comment"] = comment
        df.loc[mask, "updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.save(df)
        logger.info(f"{product_code} → {status}（{comment}）")

    # ──────────────────────────────────────────────
    # ステータス別取得
    # ──────────────────────────────────────────────

    def get_by_status(self, status: str) -> pd.DataFrame:
        df = self.load()
        return df[df["status"] == status].reset_index(drop=True)

    def get_for_regeneration(self) -> list[str]:
        """再生成が必要な商品コード（rejected）を返す"""
        rejected = self.get_by_status(STATUS_REJECTED)
        codes = rejected["product_code"].tolist()
        if codes:
            logger.info(f"再生成対象: {codes}")
        return codes

    def get_approved_codes(self) -> list[str]:
        approved = self.get_by_status(STATUS_APPROVED)
        return approved["product_code"].tolist()

    def print_summary(self) -> None:
        df = self.load()
        if df.empty:
            print("レビューシートが空です")
            return
        counts = df["status"].value_counts()
        print("\n=== レビューシート サマリー ===")
        for status in [STATUS_APPROVED, STATUS_DRAFT, STATUS_REJECTED]:
            print(f"  {status:10}: {counts.get(status, 0)}件")
        print(f"  {'合計':10}: {len(df)}件\n")

    # ──────────────────────────────────────────────
    # API連携スタブ
    # ──────────────────────────────────────────────

    @staticmethod
    def post_to_amazon(listing: dict) -> bool:
        """
        Amazon SP-API 経由で出品データを送信（ダミー実装）

        実際の実装例:
            from sp_api.api import CatalogItems
            from sp_api.base import Marketplaces
            # ... SP-API クライアント初期化・リスティング登録
        """
        code = listing.get("product_code", "unknown")
        logger.info(f"[DUMMY] Amazon出品データ送信: {code}")
        logger.info(f"  タイトル: {listing.get('title', '')[:50]}...")
        return True

    @staticmethod
    def post_to_shopify(product: dict) -> bool:
        """
        Shopify Admin API 経由で商品登録（ダミー実装）

        実際の実装例:
            import shopify
            shopify.ShopifyResource.set_site(f"https://{API_KEY}:{PASSWORD}@{SHOP}.myshopify.com/admin/api/2024-01")
            new_product = shopify.Product()
            new_product.title = product["title"]
            new_product.save()
        """
        code = product.get("product_code", "unknown")
        logger.info(f"[DUMMY] Shopify商品登録: {code}")
        logger.info(f"  タイトル: {product.get('title', '')[:50]}...")
        return True

    # ──────────────────────────────────────────────
    # 承認済みアイテムを一括反映
    # ──────────────────────────────────────────────

    def process_approvals(self) -> dict:
        """
        approved ステータスの商品をAPIに送信し、結果を返す。
        drafts/ フォルダの JSON を参照してマッチングする。
        """
        approved_codes = set(self.get_approved_codes())
        if not approved_codes:
            logger.info("承認済みアイテムなし")
            return {"amazon": 0, "shopify": 0, "errors": []}

        results = {"amazon": 0, "shopify": 0, "errors": []}

        # Amazon listings
        amazon_path = DRAFTS_DIR / "amazon_listings.json"
        if amazon_path.exists():
            data = json.loads(amazon_path.read_text(encoding="utf-8"))
            for listing in data.get("listings", []):
                if listing.get("product_code") in approved_codes:
                    try:
                        self.post_to_amazon(listing)
                        results["amazon"] += 1
                    except Exception as e:
                        results["errors"].append(f"Amazon {listing['product_code']}: {e}")

        # Shopify products
        shopify_path = DRAFTS_DIR / "shopify_products.json"
        if shopify_path.exists():
            data = json.loads(shopify_path.read_text(encoding="utf-8"))
            for product in data.get("products", []):
                if product.get("product_code") in approved_codes:
                    try:
                        self.post_to_shopify(product)
                        results["shopify"] += 1
                    except Exception as e:
                        results["errors"].append(f"Shopify {product['product_code']}: {e}")

        logger.info(f"API反映完了: Amazon {results['amazon']}件 / Shopify {results['shopify']}件")
        return results
