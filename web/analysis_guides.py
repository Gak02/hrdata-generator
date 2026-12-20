"""Worked HR analytics exercises for the January–December 2025 samples."""

from hr_generator.analytics import closing_snapshot
from hr_generator.results import Result
from web.guide_types import Article, Guide


def _script(result: Result, analysis: str, *, closing=False) -> str:
    filename = f"hr_{result.config.scenario}_{result.config.start_month}_clean.csv"
    source = (
        "import pandas as pd\n\n"
        f'df = pd.read_csv("{filename}")\n'
        'df = df[df["is_primary_position"]]\n'
    )
    if closing:
        source += (
            'df = df[(df["base_date"] == "2025-12-01") &\n'
            '        (df["resign_date"] == "2999-12-31")]\n'
        )
    return source + analysis


def _python_step(ja: bool) -> str:
    return (
        "CSVを保存したフォルダーで、pandasを入れたPythonを起動します。is_primary_position が True の主所属だけを使います。"
        if ja
        else "Run Python with pandas in the folder containing the CSV. Keep primary assignments where is_primary_position is True."
    )


def _excel_step(ja: bool) -> str:
    return (
        "ExcelでXLSXを開き、データ内のセルを選択します。［挿入］→［テーブル］で先頭行を見出しにし、テーブル名を Staff に変更します。"
        if ja
        else "Open the XLSX in Excel and select a cell in the data. Choose Insert → Table, keep the headers and name the table Staff."
    )


def _retention(result: Result, ja: bool) -> Article:
    primary = result.clean[result.clean.is_primary_position]
    opening = primary.loc[primary.base_date.eq("2025-01-01"), "emp_id"]
    closing = closing_snapshot(result.clean, "2025-12-01")
    start = len(opening)
    retained = int(closing.emp_id.isin(opening).sum())
    rate = f"{retained / start:.1%}"
    return Article(
        tool="Python",
        title=(
            "従業員の定着率をPythonで計算する｜期首の社員を1年間追う"
            if ja
            else "Calculate employee retention in Python with a fixed cohort"
        ),
        description=(
            "人事CSVの社員IDを集合にして、期首の社員が12月末に何人残ったかを集計します。採用が多い年の定着率と人員増減の違いも確認できます。"
            if ja
            else "Track a January cohort through December in a synthetic employee CSV. Use Python sets to separate retention from hiring and headcount growth."
        ),
        intro=(
            "年末の社員数が期首以上でも、同じ人が残ったとは限りません。1月1日にいた人だけを追い、年の途中で入社した人を分子から外してみましょう。"
            if ja
            else "A growing company can lose many of the people it started with. Fix the group on January 1, then ask how many of those same people made it through the year."
        ),
        steps=(
            _python_step(ja),
            (
                "base_date が 2025-01-01 の emp_id を集合にします。1月末の退職者も期首には在籍していたため含めます。"
                if ja
                else "Collect the emp_id values on 2025-01-01 in a set. People leaving at the end of January belong to this starting group."
            ),
            (
                "12月の行から resign_date が 2999-12-31 の人を選びます。この値は、その月の末に退職していないことを示します。"
                if ja
                else "Select the December rows with resign_date equal to 2999-12-31. This marker means the employee is still present after that month's departures."
            ),
            (
                "両方の集合にいる人数を期首人数で割ります。定着率とあわせて、期首の社員のうち退職した人数も出します。"
                if ja
                else "Divide the size of the intersection by the starting count. Subtract that intersection from the starting group to count departures."
            ),
        ),
        question=(
            "期首の社員のうち、年末も在籍している人数と年間定着率は？"
            if ja
            else "How many employees from the opening cohort stayed through year-end, and what was the retention rate?"
        ),
        answer=(
            f"期首{start}人のうち{retained}人が残り、定着率は{rate}です。年末の全社員{len(closing)}人には期中採用者も含まれるため、期首の社員が{start-retained}人退職したことは総人数だけではわかりません。"
            if ja
            else f"{retained} of {start} stayed, a retention rate of {rate}. The closing headcount of {len(closing)} includes new hires and hides {start-retained} departures from the opening cohort."
        ),
        pitfall=(
            "12月の行には12月末退職者も載ります。最終月に行があるかどうかだけで判定すると、定着率を高く見積もります。"
            if ja
            else "The December file still lists people who leave on December 31. Counting everyone with a December row overstates retention."
        ),
        code_label="Python · pandas",
        code=_script(
            result,
            'start = set(df.loc[df["base_date"] == "2025-01-01", "emp_id"])\n'
            'end = set(df.loc[(df["base_date"] == "2025-12-01") &\n'
            '                 (df["resign_date"] == "2999-12-31"), "emp_id"])\n'
            "stayed = len(start & end)\n"
            'print(len(start), stayed, f"{stayed / len(start):.1%}")\n'
            "print(len(end), len(start - end))",
        ),
    )


def _salary(result: Result, ja: bool) -> Article:
    roster = closing_snapshot(result.clean, "2025-12-01")
    pay = roster[roster.job_grade.isin(["Lv1", "Lv2"])].dropna(subset=["salary"])
    groups = pay.groupby("job_grade").salary
    digits = 0 if ja else 2
    lines = []
    for grade, values in groups:
        q1, median, q3 = values.quantile([0.25, 0.5, 0.75])
        lines.append(
            f"{grade}（{len(values)}人）は中央値{median:,.0f}円、中央50%は{q1:,.0f}〜{q3:,.0f}円です。"
            if ja
            else f"{grade} ({len(values)} salaries) has a median of ${median:,.2f}, with the middle half from ${q1:,.2f} to ${q3:,.2f}."
        )
    return Article(
        tool="Python",
        title=(
            "等級別の年収分布をpandasで比較する｜中央値と四分位数"
            if ja
            else "Compare salary distributions by job grade with pandas"
        ),
        description=(
            "架空の給与データでLv1とLv2の年収を比較。1人1行に絞り、年収の中央値と中央50%の範囲をPythonで求めます。"
            if ja
            else "Use synthetic salary data to calculate the median and the middle 50% of annual pay in two job grades. Work from one record per person."
        ),
        intro=(
            "ある等級の「典型的な年収」を伝えるとき、中央値に幅を添えると、同じ等級内のばらつきまで伝わります。今回は人数が多い2つの等級に絞ります。"
            if ja
            else "A median gives you one typical salary. Adding the middle half of the distribution shows how much pay varies within a grade. Use the two most common grades for a first comparison."
        ),
        steps=(
            _python_step(ja),
            (
                "12月の行で resign_date が 2999-12-31 の人を選びます。これで12月末退職者を除いた年末時点の一覧になります。"
                if ja
                else "Take December rows with resign_date equal to 2999-12-31 to get the roster after December exits."
            ),
            (
                "job_grade が Lv1 または Lv2 の人を選び、salary が空欄の行を除きます。空欄を0円に置き換えると分布が下に偏ります。"
                if ja
                else "Select Lv1 and Lv2 in job_grade and drop empty salary cells. Filling them with zero would shift the distribution downward."
            ),
            (
                "等級ごとに人数と25・50・75パーセンタイルを出します。真ん中の値が中央値で、両端が中央50%の範囲を示します。"
                if ja
                else "Count salaries by grade and compute the 25th, 50th and 75th percentiles. The second is the median. The other two bound the middle half."
            ),
        ),
        question=(
            "Lv1とLv2で、12月末の年収の中央値と中央50%の範囲はいくらですか？"
            if ja
            else "What are the December median and middle 50% of annual pay for Lv1 and Lv2?"
        ),
        answer=("" if ja else " ").join(lines),
        pitfall=(
            "salary は各月に適用される年収額です。12か月分を合計すると同じ年収を何度も足してしまいます。この架空の分布を相場の推定には使えません。"
            if ja
            else "Each salary is an annual rate effective that month. Summing all months counts annual pay repeatedly. These simulated amounts cannot establish market rates."
        ),
        code_label="Python · pandas",
        code=_script(
            result,
            'pay = df[df["job_grade"].isin(["Lv1", "Lv2"])].dropna(subset=["salary"])\n'
            'for grade, rows in pay.groupby("job_grade"):\n'
            '    q1, median, q3 = rows["salary"].quantile([0.25, 0.5, 0.75])\n'
            f'    print(grade, len(rows), f"{{median:,.{digits}f}}", '
            f'f"{{q1:,.{digits}f}}", f"{{q3:,.{digits}f}}")',
            closing=True,
        ),
    )


def _engagement(result: Result, ja: bool) -> Article:
    roster = closing_snapshot(result.clean, "2025-12-01")
    dept = "エンジニアリング" if ja else "Engineering"
    scores = roster.loc[roster.org_lv2.eq(dept), "engagement_score"]
    mean = scores.mean()
    company = roster.engagement_score.mean()
    return Article(
        tool="Python",
        title=(
            "エンゲージメントスコアの部門別集計｜欠損値と全社平均の扱い方"
            if ja
            else "Analyze employee engagement by department in Python"
        ),
        description=(
            "人事サーベイの練習用CSVを使い、部門別の在籍人数・有効件数・平均スコアを集計。欠損値や部門規模が平均に与える影響を確認します。"
            if ja
            else "Use a synthetic survey CSV to compare headcount, valid scores and engagement by department. Calculate a company mean that accounts for department size."
        ),
        intro=(
            "ある部門のスコアが低いと報告する前に、誰のスコアが集計に入っているかを確認しましょう。このデータでは派遣社員のスコアが空欄です。平均点の横に集計対象の人数を添えます。"
            if ja
            else "Before reporting a low score, check whose records contribute to it. Temporary workers have blank scores in this sample. Put the number of observed scores beside each mean."
        ),
        steps=(
            _python_step(ja),
            (
                "12月の主所属で resign_date が 2999-12-31 の行を残します。全社平均には部門が空欄の役員も含めます。"
                if ja
                else "Keep December primary rows with resign_date equal to 2999-12-31. Include executives without a department in the overall mean."
            ),
            (
                "org_lv2 ごとに engagement_score を集計します。size は在籍人数、count は点数が入った件数、mean は空欄を除いた平均です。"
                if ja
                else "Group engagement_score by org_lv2. Use size for headcount, count for observed scores and mean for the average of those scores."
            ),
            (
                "全員の有効な点数から全社平均を直接求めます。部門平均を単純に平均すると、小さな部門の1人に大きな重みがつきます。"
                if ja
                else "Compute the company mean directly from all observed scores. An unweighted average of department means gives each person in a small department too much weight."
            ),
        ),
        question=(
            "エンジニアリング部門の何人分のスコアがあり、その平均は全社平均とどのくらい違いますか？"
            if ja
            else "How many Engineering scores are available, and how does the department mean compare with the company mean?"
        ),
        answer=(
            f"エンジニアリングは{len(scores)}人中{scores.count()}人にスコアがあり、平均{mean:.2f}点です。全社平均は{company:.2f}点で、部門平均から全社平均を引くと{mean-company:+.2f}点です。"
            if ja
            else f"Engineering has scores for {scores.count()} out of {len(scores)} people. Its mean is {mean:.2f} versus {company:.2f} company-wide, a difference of {mean-company:+.2f} points."
        ),
        pitfall=(
            "空欄を0点として集計すると対象外の人が多い部門ほど不利です。また、このデータではエンジニアリング部門の点数を低めに設定しています。差から職場環境の良し悪しや離職の原因を推定することはできません。"
            if ja
            else "Replacing blanks with zero penalizes departments with more ineligible staff. This simulation assigns lower scores to Engineering by design. The gap cannot explain real working conditions or the causes of turnover."
        ),
        code_label="Python · pandas",
        code=_script(
            result,
            'summary = df.groupby("org_lv2")["engagement_score"].agg(["size", "count", "mean"])\n'
            "print(summary.round(2))\n"
            'company = df["engagement_score"].mean()\n'
            f'gap = summary.loc["{dept}", "mean"] - company\n'
            'print(f"{company:.2f}", f"{gap:+.2f}")',
            closing=True,
        ),
    )


def _diversity(result: Result, ja: bool) -> Article:
    end = closing_snapshot(result.clean, "2025-12-01")
    managers = end[end.job_grade.isin(["Lv3", "Lv4", "Lv5", "Lv6"])]
    label = "女性" if ja else "Female"
    count = int(managers.gender.eq(label).sum())
    rate = f"{count / len(managers):.1%}"
    return Article(
        tool="Excel",
        title=(
            "女性管理職比率をExcelで計算する｜分母を間違えない集計方法"
            if ja
            else "Calculate the share of women in management in Excel"
        ),
        description=(
            "ダミーの社員名簿に管理職の判定列を追加し、Excelで年末時点の女性管理職比率を計算します。兼務や退職者の扱いも確認できます。"
            if ja
            else "Add a helper column to a synthetic employee workbook and calculate women's share of management at year-end, accounting for departures and secondary roles."
        ),
        intro=(
            "女性管理職の人数が同じでも、何人で割るかによって答える問いが変わります。今回は「管理職のうち女性が占める割合」を求めます。演習上、役員を含むLv3〜Lv6を管理職と定義します。"
            if ja
            else "The same count of women in leadership can answer two different questions depending on the denominator. Here we want the share of managers who are women. For this exercise, management includes grades Lv3 through Lv6, including executives."
        ),
        steps=(
            _excel_step(ja),
            (
                "テーブルの右端に ManagerFlag 列を追加し、最初のデータ行に下の式を入れます。12月の主所属で、月末退職者を除き、Lv3〜Lv6だけを対象とします。"
                if ja
                else "Add a ManagerFlag column to the table. Enter the formula in the first data row. It selects December primary assignments in Lv3 through Lv6, excluding month-end departures."
            ),
            (
                "式が最終行まで入ったか確認します。対象者のうち女性は1、それ以外は0、集計対象外の行は空文字になります。"
                if ja
                else "Check that the formula fills the whole column. Within the selected group, women receive 1 and everyone else receives 0. Rows outside the group return empty text."
            ),
            (
                "別シートで =COUNT(Staff[ManagerFlag]) が管理職数、=SUM(Staff[ManagerFlag]) が女性管理職数です。=AVERAGE(Staff[ManagerFlag]) をパーセント表示にします。"
                if ja
                else "On another sheet use =COUNT(Staff[ManagerFlag]) for all managers and =SUM(Staff[ManagerFlag]) for women managers. Format =AVERAGE(Staff[ManagerFlag]) as a percentage."
            ),
        ),
        question=(
            "年末の管理職に占める女性の割合は何%ですか？"
            if ja
            else "What percentage of the year-end management group are women?"
        ),
        answer=(
            f"管理職{len(managers)}人のうち女性が{count}人で、女性管理職比率は{rate}です。0と1の平均は、1の個数を対象者数で割った値に一致します。"
            if ja
            else f"{count} of {len(managers)} managers are women, or {rate}. Averaging the 0 and 1 values divides the number of ones by the total number of managers."
        ),
        pitfall=(
            "女性社員全員を分母にすると「女性社員のうち管理職の割合」になります。ほかの組織や年度と比べるときは、役員を含めるかなどの定義もそろえましょう。"
            if ja
            else "Dividing by all women employees gives the share of women who are managers. When comparing teams or years, also check whether the definition includes executives."
        ),
        code_label="Excel · ManagerFlag",
        code='=IF(AND([@is_primary_position],[@base_date]="2025-12-01",[@resign_date]="2999-12-31",'
        'OR([@job_grade]="Lv3",[@job_grade]="Lv4",[@job_grade]="Lv5",[@job_grade]="Lv6")),'
        f'--([@gender]="{label}"),"")',
    )


def _transfers(result: Result, ja: bool) -> Article:
    primary = result.clean[result.clean.is_primary_position].dropna(subset=["org_lv2"])
    june = primary[primary.base_date.eq("2025-06-01")].set_index("emp_id").org_lv2
    july = primary[primary.base_date.eq("2025-07-01")].set_index("emp_id").org_lv2
    matched = june.index.intersection(july.index)
    moved = int(june.loc[matched].ne(july.loc[matched]).sum())
    rate = f"{moved / len(matched):.1%}"
    return Article(
        tool="Python",
        title=(
            "組織再編の前後で異動人数を集計する｜pandasで社員IDを照合"
            if ja
            else "Count department transfers across a reorganization in pandas"
        ),
        description=(
            "6月と7月の架空の人事データを社員IDで並べ、部門を移った人数と異動率を計算。採用・退職と異動を区別します。"
            if ja
            else "Match June and July records by employee ID and measure internal transfers. Separate real department changes in the simulation from hiring and departures."
        ),
        intro=(
            "2つの部門で同じ人数が入れ替わると、部門別人数の増減はゼロでも異動は発生しています。7月の組織再編を例に、1人ずつ所属を突き合わせます。"
            if ja
            else "If two departments swap equal numbers of people, their totals stay flat even though employees moved. Compare individual assignments around a July reorganization to capture those moves."
        ),
        steps=(
            _python_step(ja),
            (
                "base_date が6月1日と7月1日の行を抽出します。月初同士を比べるため、7月末に退職する人も7月の比較対象に含めます。"
                if ja
                else "Select June 1 and July 1. This compares two month starts, so someone leaving at the end of July still counts in the July snapshot."
            ),
            (
                "pivot で社員IDを行、月を列にして org_lv2 を並べます。両月とも部門名がある人に絞ると、7月入社者や6月末退職者、部門のない役員が外れます。"
                if ja
                else "Pivot org_lv2 into month columns indexed by emp_id. Require a department in both months to exclude July hires, June exits and executives without a department."
            ),
            (
                "部門が変わった人を数え、両月の部門を比較できた人数で割ります。部門内のチーム変更は数えません。"
                if ja
                else "Count people with different department names, then divide by the matched population. Moves within one department do not count."
            ),
        ),
        question=(
            "6月から7月にかけて部門を異動したのは何人で、比較対象者の何%ですか？"
            if ja
            else "How many people switched departments from June to July, and what share of comparable employees moved?"
        ),
        answer=(
            f"両月の部門を比較できた{len(matched)}人のうち{moved}人が異動し、異動率は{rate}です。1回の異動を転出と転入の両方で数えると、この人数の2倍になります。"
            if ja
            else f"{moved} of {len(matched)} comparable employees changed departments, or {rate}. Adding outbound and inbound moves would count each of them twice."
        ),
        pitfall=(
            "この演習では部門名を固定しています。実務で部門の名称変更があるときは、新旧の部門コードを対応づけてから比較しないと、改称まで異動に見えてしまいます。"
            if ja
            else "Department labels stay fixed here. If a department changes its name, map old codes to new ones first or a rename could look like a transfer for everyone in it."
        ),
        code_label="Python · pandas",
        code=_script(
            result,
            'june, july = "2025-06-01", "2025-07-01"\n'
            'both = df[df["base_date"].isin([june, july])]\n'
            'org = both.pivot(index="emp_id", columns="base_date", values="org_lv2").dropna()\n'
            "moved = org[june] != org[july]\n"
            'print(len(org), moved.sum(), f"{moved.mean():.1%}")',
        ),
    )


def _ratings(result: Result, ja: bool) -> Article:
    reviews = result.clean[result.clean.reviewed & result.clean.is_primary_position]
    high = int(reviews.performance.isin(["A", "S"]).sum())
    rate = f"{high / len(reviews):.1%}"
    return Article(
        tool="Excel",
        title=(
            "人事評価の分布をExcelで集計する｜COUNTIFSでA・S評価の割合を出す"
            if ja
            else "Analyze performance ratings in Excel with COUNTIFS"
        ),
        description=(
            "月次の人事評価データで、実際に評価を行った行を絞り込み、A・S評価の件数と割合をExcelで集計します。"
            if ja
            else "Count A and S ratings with Excel COUNTIFS. Identify actual review events in a monthly HR workbook and check the totals across four rating bands."
        ),
        intro=(
            "前回の評価が毎月の名簿に残っていると、単純にA評価を数えた結果は「延べ何か月Aだったか」になります。今回は2025年中に実施した評価1回を1件として扱います。"
            if ja
            else "A rating can appear on the roster for months after a review. Counting every A in the sheet measures months carrying an A. For the 2025 review cycle, count each completed assessment once."
        ),
        steps=(
            _excel_step(ja),
            (
                "新しいシートのA2〜A5に S、A、B、C を順に入力します。B2に下の式を入れてB5までコピーすると、主所属で reviewed が TRUE の評価だけをS・A・B・C別に集計できます。"
                if ja
                else "In a new sheet, put S, A, B and C in cells A2 through A5. Enter the formula in B2 and fill down to B5. It counts each rating only on primary rows marked reviewed."
            ),
            (
                "B6に =COUNTIFS(Staff[is_primary_position],TRUE,Staff[reviewed],TRUE) を入れ、=SUM(B2:B5) と一致するか確認します。"
                if ja
                else "In B6 enter =COUNTIFS(Staff[is_primary_position],TRUE,Staff[reviewed],TRUE) and check it against =SUM(B2:B5)."
            ),
            (
                "B7に =SUM(B2:B3)/B6 を入れ、表示形式をパーセントに変更します。分母には、今回の評価を受けた人だけが入ります。"
                if ja
                else "In B7 enter =SUM(B2:B3)/B6 and format it as a percentage. Only people who had a review contribute to the denominator."
            ),
        ),
        question=(
            "実施した評価のうち、AまたはSの割合は何%ですか？"
            if ja
            else "What percentage of completed reviews received an A or S?"
        ),
        answer=(
            f"評価{len(reviews)}件のうち、A・Sは合計{high}件で{rate}です。四つの評価の合計と実施件数の差がゼロなら、評価の空欄や想定外の区分はありません。"
            if ja
            else f"{high} of {len(reviews)} completed reviews received A or S, or {rate}. If the four counts sum to the review total, no review has a missing or unrecognized rating."
        ),
        pitfall=(
            "評価対象外の人を分母に入れると、A・Sの割合を低く見積もります。高評価率だけから評価の公平性や組織の生産性は判断できません。"
            if ja
            else "Including people outside the review cycle lowers the share. A high-rating percentage alone cannot establish either fairness or productivity."
        ),
        code_label="Excel · B2",
        code="=COUNTIFS(Staff[is_primary_position],TRUE,Staff[reviewed],TRUE,Staff[performance],A2)",
    )


def _hiring(result: Result, ja: bool) -> Article:
    hires = int(result.metrics.hires.sum())
    late = int(result.metrics.hires.iloc[6:].sum())
    exits = int(result.metrics.exits.sum())
    closing = int(result.metrics.closing.iloc[-1])
    opening = int(result.metrics.opening.iloc[0])
    return Article(
        tool="Excel",
        title=(
            "採用計画をExcelで検証する｜月別の入退社数と人員の純増"
            if ja
            else "Check a hiring plan in Excel with monthly hires and exits"
        ),
        description=(
            "採用を後半に増やす会社の人事データで、月ごとの入社数と退職数をピボットテーブルにまとめ、年末人数まで検算します。"
            if ja
            else "Use an Excel PivotTable to track monthly hires and departures in a fast-growing company. Reconcile second-half hiring with net workforce growth."
        ),
        intro=(
            f"期首{opening}人の会社が、下半期に採用を加速させる計画を立てました。月ごとに何人の受け入れが必要か、採用数がそのまま人員の純増になるかを確認します。"
            if ja
            else f"A company starting with {opening} employees plans to ramp up hiring in the second half. Work out how many people need onboarding and how much the workforce actually grows."
        ),
        steps=(
            _excel_step(ja),
            (
                "日付は YYYY-MM-DD の文字列のまま使います。右端に Hires 列と Exits 列を追加し、下の1行目の式を Hires 列、2行目の式を Exits 列の最初のデータ行に入れます。"
                if ja
                else "Leave the dates as YYYY-MM-DD text. Add Hires and Exits columns. Enter the first formula in the first data row of Hires and the second in Exits."
            ),
            (
                "入社日は月初、退職日は月末です。LEFT で年月の7文字を比べ、該当月の主所属だけが1になることを確認します。退職日が 2999-12-31 なら退職に数えません。"
                if ja
                else "Hires start on the first day and departures take effect on the last day. Compare the first seven characters for year and month. Only matching primary rows should return 1. The marker 2999-12-31 never counts as an exit."
            ),
            (
                "［挿入］→［ピボットテーブル］で行に base_date、値に Hires と Exits を置き、両方を合計にします。7〜12月の採用数を足し、年間の入退社差を期首人数に加えます。"
                if ja
                else "Choose Insert → PivotTable. Use base_date for rows and sum Hires and Exits as values. Add the July–December hires, then add full-year hires and subtract full-year exits from opening headcount."
            ),
        ),
        question=(
            "下半期の採用は何人ですか？ 年間の採用人数と純増人数にはどの程度の差がありますか？"
            if ja
            else "How many hires joined in the second half? How does annual hiring compare with net growth?"
        ),
        answer=(
            f"下半期の採用は{late}人です。年間では{hires}人が入社し、{exits}人が退職したので純増は{hires-exits}人。期首{opening}人に加えると年末は{closing}人です。"
            if ja
            else f"{late} hires joined in the second half. Across the year, {hires} hires and {exits} exits produced a net gain of {hires-exits} people. Starting from {opening}, the company ended with {closing}."
        ),
        pitfall=(
            "hire_date は入社後の月にも繰り返し表示されます。入社年だけを見て行数を数えると、早い時期に入社した人ほど何度も採用に計上されます。"
            if ja
            else "Each hire_date repeats in every later month on the roster. Filtering by hire year alone counts early hires many times."
        ),
        code_label="Excel · Hires / Exits",
        code="=--AND([@is_primary_position],LEFT([@hire_date],7)=LEFT([@base_date],7))\n"
        "=--AND([@is_primary_position],LEFT([@resign_date],7)=LEFT([@base_date],7))",
    )


GUIDES = (
    Guide("cohort-retention", "attrition", ("csv",), _retention),
    Guide("salary-by-grade", "pay", ("csv",), _salary),
    Guide("engagement-score", "engagement", ("csv",), _engagement),
    Guide("women-in-management", "diversity", ("xlsx",), _diversity),
    Guide("department-transfers", "reorg", ("csv",), _transfers),
    Guide("performance-ratings", "performance", ("xlsx",), _ratings, week=2),
    Guide("hiring-plan", "growth", ("xlsx",), _hiring, week=4),
)
