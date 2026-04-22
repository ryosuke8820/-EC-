"""
main.py - EC運用自動化システム エントリーポイント

実行モード:
  --mode analyze   : 売上分析・KPI・異常検知・レポート生成（デフォルト）
  --mode generate  : 出品データ・説明文・広告文の一括生成
  --mode approve   : 承認済みアイテムをAPIに反映（ダミー）
  --mode all       : 全処理を実行

使い方:
  python scripts/main.py
  python scripts/main.py --mode generate
  python scripts/main.py --mode all --date 2024-01-15
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from normalize_data import load_all_data, build_unified_dataset
from calc_kpi import build_kpi_table
from detect_alerts import run_all_detections
from generate_report import run_all_outputs
from generate_listing import generate_all_listings, save_amazon_listings, save_shopify_products
from generate_description import generate_all_descriptions, save_descriptions
from generate_ads import generate_all_ads, save_ads
from review_manager import ReviewManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EC運用自動化システム")
    parser.add_argument(
        "--mode",
        choices=["analyze", "generate", "approve", "all"],
        default="analyze",
        help="実行モード（デフォルト: analyze）",
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="レポート日付 YYYY-MM-DD（省略時は本日）",
    )
    parser.add_argument(
        "--regen",
        action="store_true",
        help="rejected ステータスの商品のみ再生成",
    )
    return parser.parse_args()


# ──────────────────────────────────────────────
# モード別処理
# ──────────────────────────────────────────────

def run_analyze(datasets: dict, date: str | None) -> None:
    logger.info("--- 分析モード開始 ---")
    kpis = build_kpi_table(datasets["orders"], datasets["ads"])
    alerts = run_all_detections(kpis, datasets["stock"])
    run_all_outputs(kpis, alerts, datasets["stock"], report_date=date)


def run_generate(product_master, regen_only: bool = False) -> None:
    logger.info("--- 生成モード開始 ---")

    manager = ReviewManager()

    # regen_only: rejected商品だけ再生成
    if regen_only:
        regen_codes = set(manager.get_for_regeneration())
        if not regen_codes:
            logger.info("再生成対象なし")
            return
        product_master = product_master[product_master["product_code"].isin(regen_codes)]
        logger.info(f"再生成対象: {len(product_master)}件")

    # 出品データ生成
    amazon_listings, shopify_products = generate_all_listings(product_master)
    save_amazon_listings(amazon_listings)
    save_shopify_products(shopify_products)

    # 商品説明文生成
    descriptions = generate_all_descriptions(product_master)
    save_descriptions(descriptions)

    # 広告コピー生成
    ads_data = generate_all_ads(product_master)
    save_ads(ads_data)

    # レビューシートに新規エントリを追加
    manager.initialize(product_master)

    # rejected だったアイテムを draft に戻す
    if regen_only:
        for code in regen_codes:
            try:
                manager.update_status(code, "draft", "自動再生成済み")
            except KeyError:
                pass

    logger.info("生成完了: drafts/ と review/review_sheet.csv を確認してください")


def run_approve() -> None:
    logger.info("--- 承認フロー処理開始 ---")
    manager = ReviewManager()
    manager.print_summary()
    results = manager.process_approvals()
    logger.info(
        f"反映結果: Amazon {results['amazon']}件 / Shopify {results['shopify']}件 / "
        f"エラー {len(results['errors'])}件"
    )
    if results["errors"]:
        for err in results["errors"]:
            logger.error(f"  {err}")


def main() -> None:
    args = parse_args()

    logger.info("=" * 50)
    logger.info(f"EC運用自動化システム 起動 [mode={args.mode}]")
    logger.info("=" * 50)

    # 共通データ読み込み
    raw_data = load_all_data()
    datasets = build_unified_dataset(raw_data)
    product_master = datasets["product_master"]

    if args.mode == "analyze":
        run_analyze(datasets, args.date)

    elif args.mode == "generate":
        run_generate(product_master, regen_only=args.regen)

    elif args.mode == "approve":
        run_approve()

    elif args.mode == "all":
        run_generate(product_master, regen_only=args.regen)
        run_analyze(datasets, args.date)
        run_approve()

    logger.info("=" * 50)
    logger.info("処理完了")
    logger.info("=" * 50)


if __name__ == "__main__":
    main()
