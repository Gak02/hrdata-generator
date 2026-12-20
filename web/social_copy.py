"""Japanese practice prompts for X, from approved lesson identifiers only."""

# Order doubles as the rotation for previously unshared launch lessons.
ORIGINALS = {
    "sql-join": (
        "4月の名簿に給与表をJOINしたら、行数が急増。なぜ？\n"
        "社員IDだけだと他の月の給与も結び付きます。架空の2表で、結合条件に基準日を加えて行数を比べてみましょう。 #SQL"
    ),
    "excel-headcount": (
        "4月の名簿から、5月も引き続き必要な座席数を出せますか？\n"
        "兼務は主所属だけを数え、4月末の退職者を除きます。架空の名簿で手集計とSUMPRODUCTの結果を照合できます。 #Excel"
    ),
    "cohort-retention": (
        "年末に社員数が増えていても、年初のメンバーはどれだけ残っている？\n"
        "架空の名簿から年初と年末の両方にいる社員IDを取り出し、年初の人数で割って年間定着率を求めます。 #Python"
    ),
    "power-bi-hires": (
        "4月に入社した人は5月の名簿にも登場します。年間の入社人数をどう数える？\n"
        "全員が月初に入社する架空の会社で、入社日と基準日が一致する主所属の行だけをDAXで集計します。 #PowerBI"
    ),
    "data-cleaning": (
        "社員IDが同じ行を全部消すと、翌月の記録まで消えてしまいます。\n"
        "月次の架空データで、全列が一致する余分なコピーは何行？ pandasで重複を探し、正解表で確かめられます。 #Python"
    ),
    "women-in-management": (
        "女性管理職の人数を、誰の人数で割る？\n"
        "「管理職のうち女性が占める割合」なら、分母は管理職全員。架空の社員名簿で対象者に1か0を付け、AVERAGEで比率を求めます。 #Excel"
    ),
    "tableau-departments": (
        "4月に最も人数が多い部門と、3月から最も人数が増えた部門は同じ？\n"
        "架空の名簿を部門と月で区切り、COUNTDで社員を数えます。色の濃さと隣り合う月の人数差を見比べてみましょう。 #Tableau"
    ),
    "salary-by-grade": (
        "年収の中央値がわかっても、同じ等級の中でどれほど差がある？\n"
        "架空の給与データを1人1行に絞り、第1四分位数から第3四分位数までの幅を等級別に比べます。 #Python"
    ),
    "engagement-score": (
        "部門別のサーベイ平均点は、何人分の回答から出した数字？\n"
        "架空のデータでpandasのsizeとcountを比較。空欄を0点にせず、在籍人数と点数のある人数を並べてみましょう。 #Python"
    ),
    "department-transfers": (
        "組織再編の前後で部門の人数が同じなら、異動はゼロ？\n"
        "同じ人数が入れ替わると増減は見えません。架空の6月と7月の名簿を社員IDで並べ、両月の所属部門を比べます。 #Python"
    ),
    "sql-recruitment-funnel": (
        "内定を出した人のうち何％が入社した？\n"
        "架空の応募データで、日付の空文字をNULLIFでNULLに変えてからCOUNTで内定件数を集計。分母を応募件数にした場合とも比べられます。 #SQL"
    ),
    "performance-ratings": (
        "毎月の名簿に前回の評価が残っていたら、A評価を何度も数えてしまいます。\n"
        "実際に評価した回のうち、AかSは何％？ 架空の評価表で実施フラグを条件に加えてCOUNTIFSを試せます。 #Excel"
    ),
    "sql-lag-salary": (
        "11月から12月に年収が上がった社員は何％？\n"
        "架空の給与表を社員ごとに月順に並べ、LAGで前月の年収を取得。12月入社などで前月の記録がない人は分母から外します。 #SQL"
    ),
    "hiring-plan": (
        "採用人数と社員数の純増にはどれだけ差がある？\n"
        "架空の会社の入社と退職を月別にピボットテーブルで集計。期首人数に年間の入社数を足し、退職数を引いて年末の人数を検算します。 #Excel"
    ),
}

_TOPICS = {
    "tenure-bands": (
        "2025年末に勤続1年未満の社員は何人？\n"
        "架空の名簿で入社年を取り出し、勤続1年未満、1〜4年、5年以上に分類。基準日を年末に固定すると後から同じ集計を再現できます。 #Excel"
    ),
    "age-profile": (
        "2025年末に40歳以上の社員は何人？\n"
        "架空の名簿で2025から生まれた年を引き、年齢を2組に分けます。年末なら全員が誕生日を迎えていますが、年の途中は月日も確認しましょう。 #Excel"
    ),
    "contract-renewals": (
        "2026年の契約更新に向けて、何人分の確認が必要？\n"
        "架空の年末名簿から契約終了日の空欄を除き、終了予定の年ごとに集計します。更新で日付は変わるので、退職予定とは区別しましょう。 #Excel"
    ),
    "employment-mix": (
        "給与欄を数えると、派遣社員が全員消えたのはなぜ？\n"
        "この架空の名簿では派遣社員の給与は空欄です。ピボットテーブルの行に雇用形態、値に社員IDの個数を置いて確認できます。 #Excel"
    ),
    "graduate-hiring": (
        "新卒と中途、2025年に入社したのはそれぞれ何人？\n"
        "架空の月次名簿では入社日が毎月載ります。全員が月初入社の例で、入社日と基準日が一致する主所属の行に絞りましょう。 #Excel"
    ),
    "salary-budget": (
        "月次名簿の年収を12か月分足すと、どこで重複する？\n"
        "架空の年末名簿に絞って記録のある年収を合計。COUNT(*)とCOUNT(salary)の差から年収が不明な人数もわかります。 #SQL"
    ),
    "bonus-budget": (
        "年に2回賞与を受け取った社員は、支給人数に何人と数える？\n"
        "架空の給与表から賞与がプラスの行を選び、社員IDは重複を除いて数え、金額は全回分を足してみましょう。 #SQL"
    ),
    "exit-reasons": (
        "退職理由別の人数を足したら、退職者の総数を超えたのはなぜ？\n"
        "架空の退職記録で、自己都合の内訳にキャリアチェンジが含まれる点に注目。CASEで条件ごとに数えます。 #SQL"
    ),
    "hiring-channels": (
        "2024年に応募して2025年に入社した人を、どの年の採用実績に含める？\n"
        "架空の採用データを入社日で絞り、社員紹介と人材紹介会社を経由した入社人数をそれぞれ集計します。 #SQL"
    ),
    "distinct-employees": (
        "1年間ずっと在籍した社員は、月次名簿では12行。研修の案内は何人に送る？\n"
        "架空の名簿を主所属に絞り、COUNT(*)で延べ人数、COUNT(DISTINCT emp_id)で実人数を比べます。 #SQL"
    ),
    "annual-turnover": (
        "年の途中で入社し、同じ年に退職した人も離職率に含める？\n"
        "今回は年間の退職者全員を期首人数で割る定義です。架空の名簿で社員IDの重複を除いて計算しましょう。 #SQL"
    ),
    "grade-promotions": (
        "給与額を見ずに、昇格した人をどう数える？\n"
        "架空の月次名簿を社員IDで自己結合。11月と12月の両方に等級がある人に絞り、等級が上がった人数を数えます。 #SQL"
    ),
}

# Expand only the canonical comparison bands, without loading the generator.
_ONES = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_GROUPS = {
    "employment": "正社員と契約社員",
    "hiring": "新卒入社者と中途入社者",
    "grade": "等級Lv1〜2とLv3〜6",
    "department": "エンジニアリング部門と営業・マーケティング部門",
    "rating": "評価S・Aの人とB・Cの人",
    "age-fifty": "50歳未満と50歳以上",
    **{
        f"tenure-{word}": f"勤続{n}年未満と{n}年以上"
        for n, word in enumerate([*_ONES, "ten"], 1)
    },
    **{
        f"age-{tens}{unit}": f"{base + n}歳未満と{base + n}歳以上"
        for tens, base in (("thirty", 30), ("forty", 40))
        for n, unit in enumerate(["", *("-" + word for word in _ONES)])
    },
}
_PROMPTS = {
    "pay": "平均年収はそれぞれいくら？\n架空の年末名簿で年収の空欄を除き、平均と一緒に対象人数も確認します。",
    "engagement": "エンゲージメントの平均は何点？\n架空の年末名簿で、スコアが空欄の人を除いて平均と有効件数を出します。",
    "ratings": "高評価の人はそれぞれ何％？\n架空の年末名簿で評価のある人を分母にし、SかAの人の割合を求めます。",
    "management": "管理職の割合はそれぞれ何％？\n架空の年末名簿で等級がある人を分母にし、Lv3〜6の割合を計算します。",
    "headcount": "年末時点でそれぞれ何人？\n架空の12月の名簿から主所属だけを残し、月末の退職者を除いて数えます。",
}
_EXCLUDED_AXES = {
    "pay": {"grade"},
    "engagement": {"department"},
    "ratings": {"rating"},
    "management": {"grade"},
    "headcount": {"employment", "age", "tenure", "department"},
}
_TAGS = {"excel": "#Excel", "sql": "#SQL"}


def copy_for(slug: str) -> str | None:
    """Return a reviewed prompt without a URL, or skip unsupported topics."""
    body = ORIGINALS.get(slug) or _TOPICS.get(slug)
    if body:
        return body
    metric, _, suffix = slug.partition("-by-")
    group, _, tool = suffix.rpartition("-")
    if (
        metric not in _PROMPTS
        or group not in _GROUPS
        or tool not in _TAGS
        or group.partition("-")[0] in _EXCLUDED_AXES[metric]
    ):
        return None
    return f"{_GROUPS[group]}、{_PROMPTS[metric]} {_TAGS[tool]}"
