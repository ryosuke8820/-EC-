# EC運用自動化システム

商品マスタから Amazon / Shopify 向け出品データ・商品説明・広告文を自動生成し、
「下書き保存 → 人が修正 → 承認後にAPI反映」まで一貫して行うシステムです。

---

## ディレクトリ構成

```
/
├── input/
│   ├── product_master.csv    # 商品マスタ（メイン入力）
│   ├── amazon_orders.csv     # Amazon注文データ
│   ├── shopify_orders.csv    # Shopify注文データ
│   ├── ads.csv               # 広告データ
│   └── stock.csv             # 在庫データ
├── master/
│   ├── cost_master.csv       # 原価マスタ
│   ├── rules_amazon.md       # Amazon出品ルール
│   ├── rules_shopify.md      # Shopify出品ルール
│   └── brand_rules.md        # ブランドガイドライン
├── drafts/                   # 自動生成された下書き（要人確認）
│   ├── amazon_listings.json  # Amazon出品データ
│   ├── shopify_products.json # Shopify商品データ
│   ├── descriptions.md       # 商品説明文集
│   └── ads.md                # 広告コピー集
├── review/
│   └── review_sheet.csv      # レビュー・承認管理シート
├── output/                   # 分析レポート
│   ├── daily_report.md
│   ├── kpi_summary.csv
│   └── alert_items.csv
├── scripts/
│   ├── main.py               # エントリーポイント
│   ├── normalize_data.py     # データ読み込み・正規化・統合
│   ├── calc_kpi.py           # KPI算出
│   ├── detect_alerts.py      # 異常検知
│   ├── generate_report.py    # レポート生成・CSV出力
│   ├── generate_listing.py   # Amazon/Shopify出品データ生成
│   ├── generate_description.py # 商品説明文生成
│   ├── generate_ads.py       # 広告コピー生成
│   └── review_manager.py     # レビュー管理・承認フロー・APIスタブ
├── requirements.txt
└── README.md
```

---

## セットアップ

```bash
pip install -r requirements.txt
```

---

## 実行方法

### モード一覧

| コマンド | 処理内容 |
|---|---|
| `python scripts/main.py` | 売上分析・KPI・異常検知・レポート生成（デフォルト） |
| `python scripts/main.py --mode analyze` | 分析のみ |
| `python scripts/main.py --mode generate` | 出品データ・説明文・広告文の一括生成 |
| `python scripts/main.py --mode approve` | 承認済みアイテムをAPIに反映 |
| `python scripts/main.py --mode all` | 全処理を一括実行 |

### オプション

```bash
# レポート日付を指定
python scripts/main.py --date 2024-01-15

# rejected 商品のみ再生成
python scripts/main.py --mode generate --regen

# 全処理を特定日付で実行
python scripts/main.py --mode all --date 2024-01-15
```

---

## 承認フロー（重要）

```
① generate モードで下書き生成
       ↓
② drafts/ の内容を人が確認・修正
       ↓
③ review/review_sheet.csv の status を変更
   - approved: API反映対象に
   - rejected: 次回 generate 時に再生成
       ↓
④ approve モードで承認済みアイテムをAPIに反映
```

### review_sheet.csv の操作例

CSVを直接編集するか、ReviewManager クラスを使用：

```python
from scripts.review_manager import ReviewManager

mgr = ReviewManager()
mgr.update_status("SKU-001", "approved")                    # 承認
mgr.update_status("SKU-002", "rejected", "タイトルが長すぎる")  # 差し戻し
mgr.print_summary()                                          # 状況確認
```

---

## 入力CSVフォーマット

### input/product_master.csv（主要入力）

| カラム | 型 | 説明 |
|---|---|---|
| product_code | str | 商品コード（一意） |
| product_name | str | 商品名 |
| category | str | カテゴリ |
| volume | str | 容量・サイズ |
| price | int | 販売価格（円） |
| cost_price | int | 原価（円） |
| features | str | 特徴（・区切り） |
| target | str | ターゲット（・区切り） |
| usage_scene | str | 使用シーン（・区切り） |
| prohibited_expressions | str | 禁止表現 |

### input/amazon_orders.csv

| カラム | 型 | 説明 |
|---|---|---|
| order_id | str | 注文ID |
| order_date | YYYY-MM-DD | 注文日 |
| product_code | str | 商品コード |
| quantity | int | 注文数量 |
| unit_price | int | 単価（円） |
| sales_amount | int | 売上金額（円） |

### input/ads.csv

| カラム | 型 | 説明 |
|---|---|---|
| date | YYYY-MM-DD | 広告日付 |
| product_code | str | 商品コード |
| ad_spend | float | 広告費（円） |
| impressions | int | インプレッション |
| clicks | int | クリック数 |
| orders | int | 広告経由注文数 |

### input/stock.csv

| カラム | 型 | 説明 |
|---|---|---|
| product_code | str | 商品コード |
| stock_quantity | int | 現在庫数 |
| daily_sales_avg | float | 過去30日平均日次販売数 |

---

## 自動生成される出力

### drafts/amazon_listings.json（出品データ）

```json
{
  "generated_at": "2024-01-15T10:00:00",
  "listings": [{
    "product_code": "SKU-001",
    "title": "【NatureCraft】商品名 | 主要特徴 | キーワード",
    "bullets": ["【特徴1】...", "【特徴2】...", ...],
    "description": "商品説明文...",
    "search_keywords": "キーワード スペース区切り",
    "category": "Beauty > Skin Care > Moisturizers",
    "attributes": {"brand": "NatureCraft", ...},
    "image_naming": {"main": "NC001_MAIN_01.jpg", ...}
  }]
}
```

### drafts/descriptions.md（商品説明文）

各商品について以下を生成：
- メイン説明文（問題提起 → 解決策 → 特徴）
- ギフト訴求文
- 使用シーン提案（3シーン）
- 差別化ポイント

### drafts/ads.md（広告コピー）

各商品について以下を生成：
- Amazon：スポンサープロダクト / スポンサーブランド ヘッドライン + キーワード
- Meta：プライマリテキスト / ヘッドライン / 説明文 + ターゲット設定案

---

## 異常検知の閾値

| アラート種別 | 条件 | 変更箇所 |
|---|---|---|
| 売上急落 | 前日比 -30% 以下 | `detect_alerts.py: SALES_DROP_THRESHOLD` |
| 広告費率超過 | 広告費率 30% 以上 | `detect_alerts.py: AD_RATE_LIMIT` |
| 在庫枯渇リスク | 推定残日数 14日以下 | `detect_alerts.py: STOCK_DANGER_DAYS` |
| CVR低下 | CVR 1% 未満かつ売上あり | `detect_alerts.py: CVR_LOW_THRESHOLD` |

---

## 拡張ガイド

### 新モール（楽天など）の追加

1. `input/rakuten_orders.csv` を作成
2. `normalize_data.py` の `load_all_data()` に読み込みを追加
3. `build_unified_dataset()` で `_prepare_channel_orders(df, "Rakuten")` を追加して統合

### LLM API（Claude等）への差し替え

各生成関数はテンプレートベースで実装されており、以下のように差し替え可能です：

```python
# generate_listing.py の _amazon_title() をLLMに差し替える例
import anthropic

def _amazon_title(row: pd.Series) -> str:
    client = anthropic.Anthropic()
    prompt = f"商品名: {row['product_name']}\n特徴: {row['features']}\n上記のAmazon商品タイトルを200文字以内で生成してください。"
    message = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}]
    )
    return message.content[0].text
```

### API本番連携

`review_manager.py` の `post_to_amazon()` / `post_to_shopify()` にライブラリを導入：

```bash
# Amazon SP-API
pip install python-amazon-sp-api

# Shopify
pip install ShopifyAPI
```

### 定期実行（cron）

```bash
# 毎朝9時に分析・レポート生成
0 9 * * * cd /path/to/project && python scripts/main.py --mode analyze >> logs/daily.log 2>&1
```
