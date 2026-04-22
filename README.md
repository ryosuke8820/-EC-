# EC売上分析 自動化ツール

AmazonとShopifyの売上データを統合し、KPI計算・異常検知・改善提案レポートを自動生成します。

## ディレクトリ構成

```
/
├── input/                  # 日次で更新するデータ
│   ├── amazon_orders.csv
│   ├── shopify_orders.csv
│   ├── ads.csv
│   └── stock.csv
├── master/                 # マスターデータ（都度更新）
│   ├── product_master.csv
│   └── cost_master.csv
├── output/                 # 自動生成されるレポート
│   ├── daily_report.md
│   ├── kpi_summary.csv
│   └── alert_items.csv
├── scripts/                # Pythonスクリプト群
│   ├── main.py             # エントリーポイント
│   ├── data_loader.py      # CSV読み込み
│   ├── data_processor.py   # データ整形・統合
│   ├── kpi_calculator.py   # KPI算出
│   ├── anomaly_detector.py # 異常検知
│   └── report_generator.py # レポート生成・出力
├── requirements.txt
└── README.md
```

## セットアップ

```bash
pip install -r requirements.txt
```

## 実行方法

```bash
# 本日のレポートを生成
python scripts/main.py

# 日付を指定して生成
python scripts/main.py --date 2024-01-15
```

## 入力CSVフォーマット

### input/amazon_orders.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| order_id | str | 注文ID |
| order_date | YYYY-MM-DD | 注文日 |
| product_code | str | 商品コード（マスターと一致させる） |
| quantity | int | 注文数量 |
| unit_price | int | 単価（円） |
| sales_amount | int | 売上金額（円） |
| asin | str | Amazon ASIN（任意） |

### input/shopify_orders.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| order_id | str | 注文ID |
| order_date | YYYY-MM-DD | 注文日 |
| product_code | str | 商品コード |
| quantity | int | 注文数量 |
| unit_price | int | 単価（円） |
| sales_amount | int | 売上金額（円） |
| sku | str | Shopify SKU（任意） |

### input/ads.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| date | YYYY-MM-DD | 広告日付 |
| product_code | str | 商品コード |
| ad_spend | float | 広告費（円） |
| impressions | int | インプレッション数 |
| clicks | int | クリック数 |
| orders | int | 広告経由注文数 |

### input/stock.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| product_code | str | 商品コード |
| stock_quantity | int | 現在庫数 |
| daily_sales_avg | float | 過去30日平均日次販売数 |

### master/product_master.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| product_code | str | 商品コード（一意） |
| product_name | str | 商品名 |

### master/cost_master.csv

| カラム名 | 型 | 説明 |
|---|---|---|
| product_code | str | 商品コード |
| cost_price | int | 原価（円） |

## 出力ファイル

| ファイル | 内容 |
|---|---|
| output/daily_report.md | サマリー・要注意商品・改善提案を含むMarkdownレポート |
| output/kpi_summary.csv | 商品別KPI一覧（売上・粗利・ROAS等） |
| output/alert_items.csv | 異常検知されたアラート一覧 |

## 異常検知の閾値

| アラート種別 | 条件 |
|---|---|
| 売上急落 | 前日比 -30% 以上の減少 |
| 広告費率超過 | 広告費率 30% 以上 |
| 在庫枯渇リスク | 現在庫が14日分以下 |
| CVR低下 | CVR 1% 未満かつ売上あり |

閾値は `anomaly_detector.py` 冒頭の定数で変更可能です。

## 拡張ガイド

### 新モールの追加（例: 楽天）
1. `input/rakuten_orders.csv` を追加
2. `data_loader.py` に `load_rakuten_orders()` を追加
3. `data_processor.py` に `prepare_rakuten()` を追加
4. `build_unified_dataset()` の `merge_orders()` に含める

### 新KPIの追加
`kpi_calculator.py` の `build_kpi_table()` に計算ロジックを追記するだけです。

### アラート条件の追加
`anomaly_detector.py` に `detect_xxx()` 関数を追加し、
`run_all_detections()` で呼び出すリストに加えてください。

### 定期実行（cronの例）
```bash
# 毎朝9時に実行
0 9 * * * cd /path/to/project && python scripts/main.py >> logs/daily.log 2>&1
```
