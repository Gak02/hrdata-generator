# 人事データ生成ツール

[ブラウザで使う](https://gak02.github.io/hrdata-generator/) ・ [公開版のビルド手順](web/README.md)

[English](README.md)

架空の会社の人事データを生成し、Excel・Tableau・Power BI・Pythonでの人員分析や、SQLのテーブル結合、データクレンジングを練習できます。氏名や所属、入退社の履歴はすべて架空です。実際の社員情報を用意する必要はありません。

## ローカルで起動する

Python 3.11を使用します。macOS・Linuxではプロジェクトのディレクトリで次のコマンドを実行します。

```sh
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run main.py
```

同じ環境で `python -m pytest` を実行すると、テストをまとめて実行できます。

## 分析を試す

初期画面には、今月までの12カ月分を期首300人、乱数シード42で生成した日本語のサンプルが表示されます。英語にも切り替えられます。分析目的を選び、条件を調整して生成してください。次の生成が成功するまでは前回の結果を確認できます。

| 分析目的 | 練習問題の例 |
| --- | --- |
| 人員の増減（`workforce`） | 4月の集中採用で在籍人数はどう変わったか |
| 離職と勤続年数（`attrition`） | 退職者のうち、勤続3年未満の人は何割か |
| 等級別の給与（`pay`） | 年収の中央値は等級ごとにどれくらい違うか |
| エンゲージメント（`engagement`） | 平均スコアが低い部門はどこか |
| 人事評価と昇格（`performance`） | 年次評価後の昇格と年収の変化にどんな関係があるか |
| 多様性と管理職（`diversity`） | 役職によって女性の構成比はどう変わるか |
| 急成長スタートアップ（`growth`） | 最終月の名簿のうち、期間中に入社した人は何人か |
| 組織再編（`reorg`） | 再編前後で主所属の部門が変わった人は誰か |

画面では期首人数を50〜10,000人、期間を1〜60カ月、組織を2〜6階層に設定できます。採用や兼務を増やすと行数が増え、生成や保存に必要な時間とメモリも増えます。

### 在籍人数を正しく集計する

- `base_date` は各月の初日です。初月の名簿には期首時点の在籍者が載ります。2カ月目以降の入社者は入社月の初日から、退職者は退職月まで名簿に載ります。単一ファイルの退職日が `2999-12-31` の場合、その行の時点で退職の記録はありません。
- **月末人数 ＝ 前月末人数 ＋ 当月入社者数 − 当月退職者数**。初月は設定した期首人数を使います。人数や年収を集計する際は `is_primary_position` が真の行だけを使い、兼務の重複を避けます。月末人数を求める場合は当月退職者も除きます。部門が空欄の役員は集計に含めます。
- 年間離職率は基準値です。勤続期間やエンゲージメント、契約満了に応じて退職確率が変わります。これは練習用の仮定で、実際の職場の因果関係を示すものではありません。
- `salary` は年収です。JPY・USD・GBP・EURごとに金額の範囲を設定し、為替換算は行いません。評価は生成開始から12カ月ごとに実施します。派遣社員の年収や評価は仕様上空欄です。

## 出力形式を選ぶ

単一ファイルはCSV（UTF-8、BOM付き）、Excel、JSONに対応します。10万行を超えるJSONはgzipで圧縮します。テーブル結合の練習には、8つのCSVとデータ辞書（`DATA_DICTIONARY.md`）、生成条件（`config.json`）が入ったZIPを使えます。

| CSV | データの単位と結合方法 |
| --- | --- |
| `Monthly_Snapshot` | 分析の起点。社員ID（`emp_id`）、基準日（`base_date`）、主所属フラグ（`is_primary_position`）の組み合わせごとに1行 |
| `Employee_Master`、`Organization` | 社員情報は `emp_id`、組織情報は `org_id` で結合 |
| `Compensation`、`Performance`、`Engagement` | 主所属の行に **`emp_id` と `base_date` の両方**で結合。評価実施月は `reviewed` で判別 |
| `Resignation` | 退職者のみを収録。在籍者を残すため、`emp_id` を使って月次名簿に左結合 |
| `Recruitment` | 架空の応募者（`applicant_id`）ごとに1行。入社者のみ `emp_id` を持つ。期間前の入社者も含むため `hire_date` で期間を絞る |

### データクレンジングを練習する

クリーンモードでは元のデータをそのまま使えます。練習用に氏名の欠損、行の重複、雇用形態の前後に空白を加えた表記揺れ、年収を10倍にした外れ値を追加できます。複合モードでは、元の行数に対して指定した割合を4種類に振り分けます。

意図的な誤りが含まれるのは練習用の単一ファイルです。グラフ、分析問題と解答、8テーブルのZIPは元のデータを使います。答え合わせ用のCSVでは、変更後の行番号（`row_number`）と元の行番号（`source_row_number`）を、ヘッダーを除いて1から数えます。

## Pythonから同じ条件で生成する

開始月と乱数シードを固定し、同じコードと依存パッケージのバージョンで実行すると、結果を再現できます。

```python
from pathlib import Path

from hr_generator.analytics import monthly_metrics
from hr_generator.exports import build_zip
from hr_generator.generator import generate_dataset
from hr_generator.presets import preset_config

cfg = preset_config("workforce", language="Japanese", start_month="2026-01", random_seed=42)
df = generate_dataset(cfg)
print(monthly_metrics(df, cfg)[["opening", "hires", "exits", "closing"]])
Path("workforce.zip").write_bytes(build_zip(df, cfg))
```
