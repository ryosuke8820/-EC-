"""
main.py - EC売上分析自動化ツール エントリーポイント

使い方:
    python scripts/main.py
    python scripts/main.py --date 2024-01-15
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_loader import load_all
from data_processor import build_unified_dataset
from kpi_calculator import build_kpi_table
from anomaly_detector import run_all_detections
from report_generator import run_all_outputs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EC売上分析自動化ツール")
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="レポート日付 (YYYY-MM-DD)。省略時は本日。",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    logger.info("=== EC売上分析 開始 ===")

    # ① データ読み込み
    raw_data = load_all()

    # ② データ整形・統合
    datasets = build_unified_dataset(raw_data)

    # ③ KPI計算
    kpis = build_kpi_table(datasets["orders"], datasets["ads"])

    # ④ 異常検知
    alerts = run_all_detections(kpis, datasets["stock"])

    # ⑤⑥ レポート・CSV出力
    run_all_outputs(kpis, alerts, datasets["stock"], report_date=args.date)

    logger.info("=== EC売上分析 完了 ===")
    logger.info(f"出力先: output/daily_report.md / kpi_summary.csv / alert_items.csv")


if __name__ == "__main__":
    main()
