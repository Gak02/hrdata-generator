"""Hands-on exercises for one calendar year of synthetic employee records."""

from hr_generator.exports import build_tables
from hr_generator.results import Result
from web.guide_types import Article, Guide


def excel_headcount(result: Result, ja: bool) -> Article:
    month = result.metrics.loc["2025-04-01"]
    closing, exits = int(month.closing), int(month.exits)
    roster = closing + exits
    formula = (
        '=SUMPRODUCT((Roster[base_date]="2025-04-01")*'
        "(Roster[is_primary_position]=TRUE)*"
        '(Roster[resign_date]<>"2025-04-30"))'
    )
    if ja:
        return Article(
            "Excel",
            "Excelで月末の在籍人数を集計する練習｜社員名簿のダミーデータ付き",
            "架空の社員名簿をExcel形式でダウンロード。SUMPRODUCTで対象月・主所属・退職日の3条件を組み合わせて、4月末の在籍人数を計算します。",
            "新入社員の受け入れを終え、5月に必要な座席数を見積もります。4月の名簿には月末に退職する社員も載っています。5月の入社予定者を加える前に、4月から引き続き必要になる席を数えましょう。",
            (
                "XLSXを開き、表内のセルを選んで「挿入」から「テーブル」を作成します。先頭行を見出しに指定し、テーブル名を Roster に変更します。",
                "base_date が 2025-04-01、is_primary_position が TRUE の行に絞り、名簿の人数を確認します。社員1人につき主所属は月に1行です。",
                "さらに resign_date が 2025-04-30 の人を数え、名簿の人数から引きます。2999-12-31 は在籍中を示す値です。",
                "フィルターを解除し、別シートの空きセルに下の式を貼ります。3条件すべてを満たす行だけが1となり、手計算と照合できます。",
            ),
            "4月末の退職を反映すると、引き続き必要な席は何席ですか？",
            f"名簿の{roster}人から月末退職の{exits}人を引くと、必要な席は{closing}席です。1人1席と仮定しています。",
            "この式はXLSXに保存された文字列の日付を比較します。CSVを直接開くとExcelが日付を変換することがあるので、結果が0ならまず元のXLSXで試してください。",
            formula,
            "Excel 数式",
        )
    return Article(
        "Excel",
        "Calculate month-end headcount in Excel with a sample employee roster",
        "Download a practice workbook and use SUMPRODUCT to count primary assignments after April departures. Check the result against a manual count.",
        "You need a desk plan for May. The April roster includes people who leave on the last day of the month. Work out how many desks will carry over before adding seats for new May hires.",
        (
            "Open the XLSX, select a cell in the data and choose Insert → Table. Confirm the table has headers and name it Roster.",
            "Filter base_date to 2025-04-01 and is_primary_position to TRUE. Count the rows. Each employee has one primary assignment per month.",
            "Within that list, count people whose resign_date is 2025-04-30. Subtract them from the roster. A value of 2999-12-31 marks an active employee.",
            "Clear the filters and paste the formula into a cell on a new sheet. Each row that meets all three conditions contributes one to the total. Compare it with your manual count.",
        ),
        "How many desks will carry over after April departures?",
        f"The roster contains {roster} people. Subtract {exits} departures to get {closing} desks, assuming one per person.",
        "This formula compares the text dates stored in the workbook. Opening the CSV directly can convert them to Excel dates. If you get zero, try the original XLSX.",
        formula,
        "Excel formula",
    )


def sql_join(result: Result, ja: bool) -> Article:
    primary = result.clean.loc[result.clean.is_primary_position]
    april = primary.loc[primary.base_date.eq("2025-04-01")]
    joined, paid = len(april), april.salary.count()
    id_only = primary.emp_id.isin(april.emp_id).sum()
    query = """SELECT COUNT(*) AS roster_rows,
       COUNT(c.salary) AS known_salaries
FROM Monthly_Snapshot AS s
LEFT JOIN Compensation AS c
  ON s.emp_id = c.emp_id
 AND s.base_date = c.base_date
WHERE s.is_primary_position = 'True'
  AND s.base_date = '2025-04-01';"""
    if ja:
        return Article(
            "SQL",
            "SQLのJOIN練習問題｜社員IDと年月で給与テーブルを結合する",
            "人事データのCSVを使って、LEFT JOINで行数が増える原因を検証。社員IDと基準日の複合キーで、給与が空欄の社員も残して集計します。",
            "4月の名簿に年収を付けると、結合前より行が大幅に増えました。給与表には同じ社員の年収が毎月記録されています。4月分だけが対応するように結合条件を組み直しましょう。",
            (
                "ZIPを展開し、Monthly_Snapshot.csv と Compensation.csv を拡張子を除いた名前のテーブルに取り込みます。日付と主所属フラグは文字列、salary は数値、空欄は NULL とします。",
                "まず名簿だけで、基準日が 2025-04-01 かつ主所属が True の行数を控えます。結合後にもこの人数が保たれるかを確認します。",
                "下のSQLを実行し、COUNT(*) と COUNT(c.salary) を比べます。後者は給与欄に値がある行だけを数えます。",
                "次に AND s.base_date = c.base_date の1行を外して再実行します。社員IDだけで結合すると、4月の名簿に他の月の給与も結び付きます。",
            ),
            "正しい結合後の行数と、年収を集計できる人数はそれぞれいくつですか？",
            f"結合後は{joined}行、年収の記録ありは{paid}人です。社員IDだけで結合すると{int(id_only):,}行に増えます。",
            "派遣社員の年収は元から空欄です。WHERE で salary IS NOT NULL を指定すると、その人たちが集計の母数からも外れます。",
            query,
            "SQL",
        )
    return Article(
        "SQL",
        "SQL JOIN practice with employee and salary tables",
        "Use a two-column key to join monthly HR records without multiplying rows. Download the CSV tables and compare COUNT(*) with COUNT(salary).",
        "Adding salaries to the April roster multiplied its row count. The compensation table records an annual salary for each month. Rebuild the join so that each employee matches only the April record.",
        (
            "Unzip Monthly_Snapshot.csv and Compensation.csv. Import each as a table named after its file without the extension. Load dates and the primary flag as text, salary as a number and blanks as NULL.",
            "Count rows in Monthly_Snapshot for 2025-04-01 with is_primary_position equal to 'True'. Record the count before adding pay.",
            "Run the query and compare COUNT(*) with COUNT(c.salary). The latter counts only rows with a known annual salary.",
            "Remove the line AND s.base_date = c.base_date and run it again. Each April employee now matches salary records from other months too.",
        ),
        "How many rows should the correct join return, and how many employees have a recorded salary?",
        f"The join returns {joined} rows with {paid} known salaries. Joining on employee ID alone produces {int(id_only):,} rows.",
        "Agency staff have blank salaries by design. A WHERE clause requiring a non-null salary would also remove those employees from the roster count.",
        query,
        "SQL",
    )


def data_cleaning(result: Result, ja: bool) -> Article:
    counts = result.audit.issue.value_counts()
    duplicates, missing = counts["duplicates"], counts["missing"]
    remaining = len(result.clean)
    script = """import pandas as pd

df = pd.read_csv("practice.csv", encoding="utf-8-sig")
duplicate = df.duplicated(keep="first")
unique = df.loc[~duplicate].copy()
print("duplicates", duplicate.sum())
print("rows", len(unique))
print("missing names", unique["name"].isna().sum())"""
    if ja:
        return Article(
            "Python",
            "pandasでデータクレンジングを練習｜重複と欠損値のあるCSV",
            "重複・欠損・表記揺れ・外れ値を含む練習用CSVを配布。Pythonで重複行と氏名の欠損を探し、正解表と元データで処理結果を確かめます。",
            "毎月の社員名簿を連結したファイルに、同じ行が二重に紛れ込みました。同じ社員が翌月も載るのは自然です。月ごとの履歴を残しながら、余分なコピーと氏名の空欄を別々に調べます。",
            (
                "エラー入りCSV（末尾が _mixed.csv）を practice.csv に変更します。pandasを使える環境で、そのファイルと同じフォルダから下のコードを実行します。",
                "duplicated で全列が一致する行の2件目以降に印を付けます。元データを残して作業用の表を作り、重複を外した後の行数を数えます。",
                "作業用の表で name 列だけに isna を適用します。空欄のまま件数を記録し、給与など他の列の空欄は集計に含めません。",
                "正解表の issue 列で duplicates と missing の件数を照合します。元のクリーンなCSVとも行数を比べ、次は emp_type の前後の空白と salary の外れ値を探してみましょう。",
            ),
            "余分なコピーは何行で、除外後は何行残りますか？ そのうち氏名の欠損は何件ですか？",
            f"重複は{duplicates}行、除外後は{remaining:,}行です。氏名の欠損は{missing}件です。表記揺れや外れ値はこの段階では残っています。",
            "emp_id だけで重複を判定すると、別の月の正しい行まで消えます。正解表の row_number は見出しを除いて1から始まるため、pandasの初期インデックスとは1つずれます。",
            script,
            "Python · pandas",
        )
    return Article(
        "Python",
        "Practice data cleaning in pandas with a messy employee CSV",
        "Find duplicate rows and missing names in a downloadable HR dataset. Compare your pandas results with a row-level answer key and a clean reference file.",
        "Someone appended extra copies of some rows while combining monthly rosters. Seeing the same employee in another month is expected. Keep that history intact while auditing exact duplicates and missing names separately.",
        (
            "Rename the file ending in _mixed.csv to practice.csv. Run the code in the same directory using Python with pandas installed.",
            "Mark all but the first copy of each exact row with duplicated. Keep the source intact and count rows in a separate working copy after excluding duplicates.",
            "Apply isna to the name column alone. Count missing names without filling them or including blanks from other fields such as salary.",
            "Check the duplicates and missing counts in the answer key’s issue column. Compare your row count with the clean CSV. Then try finding spaces around emp_type and outliers in salary.",
        ),
        "How many extra copies are there, how many rows remain and how many remaining names are blank?",
        f"Remove {duplicates} extra copies to get {remaining:,} rows, including {missing} missing names. Formatting issues and outliers are still present.",
        "Deduplicating on emp_id alone would erase valid monthly observations. The answer key numbers data rows from 1 without the header, one ahead of the default pandas index.",
        script,
        "Python · pandas",
    )


def power_bi_hires(result: Result, ja: bool) -> Article:
    april = result.metrics.at["2025-04-01", "hires"]
    total = result.metrics.hires.sum()
    portion = f"{april / total:.1%}"
    dax = """Hires =
COALESCE(
    CALCULATE(
        DISTINCTCOUNT(Roster[emp_id]),
        FILTER(
            Roster,
            Roster[is_primary_position] = TRUE()
                && Roster[hire_date] = Roster[base_date]
        )
    ),
    0
)"""
    if ja:
        return Article(
            "Power BI",
            "Power BIの練習用CSVで月別入社人数を可視化する",
            "架空の人事データをPower BIに読み込み、DAXのメジャーで入社人数を集計。月別の縦棒グラフと年間合計のカードを作ります。",
            "入社研修をどの月に多く開くべきか、年間の入社人数と月ごとの偏りから検討します。このデータでは期間中の入社日は毎月1日です。入社月の行だけを選べば、翌月以降の名簿から同じ人を重ねて数えずに済みます。",
            (
                "Power BI DesktopにCSVを読み込み、テーブル名を Roster にします。base_date と hire_date の型を日付、is_primary_position を真偽値に設定します。",
                "「新しいメジャー」に下のDAXを貼ります。入社日が基準日と一致する主所属だけを選び、社員IDの種類数を数えます。該当者がいない月は0人と表示します。",
                "縦棒グラフの横軸に base_date の日付列そのものを置き、縦軸に Hires を設定します。月の順に並べ、値をラベルで表示します。",
                "同じ Hires をカードにも置きます。棒の選択を解除した状態で年間合計を読み、4月の棒の値を年間合計で割ります。",
            ),
            "4月の入社人数は、期間中に入社した全員の何％ですか？",
            f"4月は{april}人、年間で{total}人なので、4月の割合は{portion}です。研修の定員を決める際はこの月の集中を考慮できます。",
            "この式は入社日が各月の初日になる教材用です。月の途中にも入社するデータでは、日付の一致条件を入社年月と基準年月の一致に変えます。",
            dax,
            "DAX",
        )
    return Article(
        "Power BI",
        "Build a monthly hiring dashboard in Power BI with a practice CSV",
        "Create a DAX measure for monthly hires, plot a column chart and compare April hiring with an annual total using synthetic HR data.",
        "Plan the timing of onboarding sessions. All new hires in this file start on the first day of a month. Selecting just that month’s row prevents a hire from appearing in every later training cohort.",
        (
            "Import the CSV into Power BI Desktop and name the table Roster. Set base_date and hire_date to Date and is_primary_position to True/False.",
            "Paste the DAX into a new measure. It counts distinct employees on primary rows where the two dates match. COALESCE displays zero in a month with no hires.",
            "Build a column chart using the base_date column itself on the X-axis and Hires on the Y-axis. Sort chronologically and show data labels.",
            "Put the same Hires measure on a card. Clear any bar selection so the card displays the annual total. Divide April’s value by that total.",
        ),
        "What share of all hires in this period started in April?",
        f"April accounts for {april} of {total} hires, or {portion}. Plan enough onboarding capacity for that concentration.",
        "This measure assumes first-of-month start dates. For mid-month hires, compare year and month on both sides instead of requiring an exact date match.",
        dax,
        "DAX",
    )


def tableau_departments(result: Result, ja: bool) -> Article:
    primary = result.clean.loc[result.clean.is_primary_position]
    counts = (
        primary.groupby(["org_lv2", "base_date"]).emp_id.nunique().unstack(fill_value=0)
    )
    march, april = counts["2025-03-01"], counts["2025-04-01"]
    change = april - march
    top = change[change == change.max()].index
    summary = ("、" if ja else ", ").join(
        f"{name} ({march[name]} → {april[name]})" for name in top
    )
    if ja:
        return Article(
            "Tableau",
            "Tableauで部門別の社員数を比較するハイライト表の作り方",
            "練習用の人事CSVから、部門と月を軸に人数を色分けする表を作成。COUNTDで社員を数え、3月から4月に最も人数が増えた部門を探します。",
            "春の採用後、受け入れ支援が必要になりそうな部門を探します。規模の大きい部門はいつも色が濃く見えます。各セルに人数も表示し、隣り合う月の差を比べましょう。",
            (
                "Tableau DesktopでCSVに接続します。base_date を日付型にし、主所属の is_primary_position が True の行だけを残します。部門が空欄の役員は比較から除きます。",
                "行に org_lv2、列に base_date を置き、日付は不連続の月に設定します。1年分の12列で、各部門の月初名簿を横に追えます。",
                "マークを「四角」にし、emp_id を「色」と「ラベル」の両方に置きます。どちらも集計方法を個別のカウント（COUNTD）にします。",
                "部門ごとに4月の人数から3月の人数を引きます。4月の色が最も濃い部門と、増加人数が最大の部門を見比べます。",
            ),
            "3月から4月にかけて、月初の名簿人数が最も増えた部門はどこですか？",
            f"{summary} で、増加は{change.max()}人です。月初の値なので、4月末に退職する人も4月の人数に含まれます。",
            "名簿人数の差には前月末の退職も含まれます。入社人数そのものを調べるときは hire_date を使ってください。複数年を扱う場合は年も列に追加します。",
        )
    return Article(
        "Tableau",
        "Build a Tableau highlight table for headcount by department",
        "Use a practice CSV and COUNTD to compare monthly department sizes. Find the largest increase from March to April with colors and labels.",
        "Which department might need extra support after spring hiring? Large departments tend to have darker cells every month. Add labels so you can compare neighboring months and see where headcount actually grew.",
        (
            "Connect to the CSV in Tableau Desktop. Set base_date to Date, filter is_primary_position to True and exclude executives with a blank department.",
            "Put org_lv2 on Rows and base_date on Columns as a discrete month. The twelve columns follow each department’s roster at the start of each month.",
            "Choose Square marks and drag emp_id to both Color and Label. Set both aggregations to Count (Distinct), shown as COUNTD.",
            "For each department, subtract the March count from the April count. Compare the department with the darkest April cell to the one with the biggest gain.",
        ),
        "Which department had the largest increase in month-start headcount from March to April?",
        f"{summary} gained {change.max()} people. The April roster includes employees who leave at the end of April.",
        "Changes in headcount reflect departures at the end of the previous month too. Count hires using hire_date. Add year to Columns when working with several years.",
    )


def sql_recruitment(result: Result, ja: bool) -> Article:
    applications = build_tables(result.clean, result.config)["Recruitment"]
    total = len(applications)
    interviews = applications.interview_date.count()
    offers = applications.offer_date.count()
    hires = applications.outcome.eq("hired").sum()
    conversion = f"{hires / offers:.1%}"
    query = """SELECT COUNT(*) AS applications,
       COUNT(NULLIF(interview_date, '')) AS interviews,
       COUNT(NULLIF(offer_date, '')) AS offers,
       SUM(CASE WHEN outcome = 'hired' THEN 1 ELSE 0 END) AS hires
FROM Recruitment;"""
    if ja:
        return Article(
            "SQL",
            "SQLで採用ファネルを集計する練習｜応募から入社までの歩留まり",
            "応募者のサンプルデータで、応募・面接・内定・入社の件数を集計します。SQLのNULLIFとCASEを使い、内定から入社に進んだ割合を計算します。",
            "採用担当者から、内定を出した人のうち何割が入社したかを聞かれました。入社に至らなかった応募も残した状態で、選考の各段階を通過した件数を数えます。",
            (
                "ZIPの Recruitment.csv を Recruitment テーブルに読み込みます。日付列は文字列で取り込みます。1行が1応募で、過去に入社した社員の選考も含む全期間が対象です。",
                "まず COUNT(*) で全応募を数えます。面接日と内定日の空文字は NULLIF で NULL にそろえ、日付のある行だけを COUNT します。",
                "outcome が hired の行を1、それ以外を0に変換して合計します。4つの件数が応募から入社まで順に小さくなることを確認します。",
                "入社件数を内定件数で割り、パーセントで小数第1位まで求めます。応募件数を分母にしたときに何を測るかも考えてみましょう。",
            ),
            "応募から入社まで各段階で何件あり、内定のうち何％が入社に至りましたか？",
            f"応募{total}件、面接{interviews}件、内定{offers}件、入社{hires}件。内定から入社の割合は{conversion}です。",
            "hire_date で先に絞ると、内定辞退者の行が消えます。教材では1求人につき1人の入社を仮定しており、この割合は採用市場の目安には使えません。",
            query,
            "SQL",
        )
    return Article(
        "SQL",
        "Calculate recruiting funnel conversion in SQL",
        "Count applications, interviews, offers and hires in a practice CSV. Use NULLIF and CASE to measure conversion from offers to hires.",
        "A recruiter wants to know what proportion of offers turned into hires. Keep unsuccessful applications in the table while counting how many applicants reached each stage.",
        (
            "Import Recruitment.csv from the ZIP as Recruitment with dates stored as text. Each row represents one application. Use all available history, including recruitment before the roster period.",
            "Count all applications with COUNT(*). Use NULLIF to turn empty date strings into NULL so COUNT includes only applicants with an interview or offer date.",
            "Assign one to each hired outcome and zero to every other outcome, then sum. Check that the counts decrease as you move down the funnel.",
            "Divide hires by offers and format as a percentage to one decimal place. Consider what changes if applications are the denominator.",
        ),
        "How many applications reached each stage, and what percentage of offers converted to hires?",
        f"{total} applications, {interviews} interviews, {offers} offers and {hires} hires. Offer-to-hire conversion is {conversion}.",
        "Filtering by hire_date first drops applicants who declined. The simulation assumes one hire per requisition, so the result cannot serve as a recruiting benchmark.",
        query,
        "SQL",
    )


def sql_lag_salary(result: Result, ja: bool) -> Article:
    primary = result.clean.loc[result.clean.is_primary_position]
    pay = primary.pivot(index="emp_id", columns="base_date", values="salary")
    pair = pay[["2025-11-01", "2025-12-01"]].dropna()
    increases = pair["2025-12-01"].gt(pair["2025-11-01"]).sum()
    comparable = len(pair)
    share = f"{increases / comparable:.1%}"
    query = """WITH pay_history AS (
    SELECT emp_id, base_date, salary,
           LAG(salary) OVER (
               PARTITION BY emp_id ORDER BY base_date
           ) AS previous_salary
    FROM Compensation
    WHERE base_date IN ('2025-11-01', '2025-12-01')
)
SELECT COUNT(*) AS comparable,
       SUM(CASE WHEN salary > previous_salary
                THEN 1 ELSE 0 END) AS increases
FROM pay_history
WHERE base_date = '2025-12-01'
  AND salary IS NOT NULL
  AND previous_salary IS NOT NULL;"""
    if ja:
        return Article(
            "SQL",
            "SQLのLAG関数で前月比を出す練習｜年収が上がった社員の割合",
            "給与の月次CSVでウィンドウ関数を練習。LAGで前月の年収を取得し、11月と12月の両方に給与記録がある社員のうち、年収が増えた割合を計算します。",
            "12月の平均年収が上がっても、高い年収の社員が新しく入った影響かもしれません。同じ人の11月と12月を対応させて、年収が実際に増えた人数を確認します。",
            (
                "ZIP内の Compensation.csv を Compensation テーブルに取り込みます。base_date は年月日順の文字列、salary は数値にし、給与の空欄を NULL として扱います。",
                "比較対象を11月と12月に絞ります。PARTITION BY で社員ごとに区切り、基準日順に並べた1行前の年収を LAG で取り出します。",
                "外側のクエリで12月を選び、当月と前月の年収がそろった社員を数えます。12月入社で前月の記録がない人は分母から外れます。",
                "年収が上がった人に1を付けて合計します。比較できた人数で割って割合を求め、平均年収の変化率と何が違うか整理します。",
            ),
            "11月と12月の年収を比較できる社員のうち、12月に年収が増えたのは何人で、何％ですか？",
            f"比較できる{comparable}人のうち{increases}人が増加し、割合は{share}です。これは増額を経験した人の比率で、金額の上昇率とは別の指標です。",
            "LAG が返すのは並び順で1つ前の行です。内側で12月だけを選ぶと11月を参照できません。一方、全期間を使うと欠測月を飛び越す可能性があります。",
            query,
            "SQL",
        )
    return Article(
        "SQL",
        "SQL LAG practice with monthly salary history",
        "Use a window function to compare November and December salaries for the same people. Calculate the share who received an increase.",
        "Average pay can rise when a highly paid employee joins. Match the same people across November and December to find how many actually received a higher annual salary.",
        (
            "Import Compensation.csv from the ZIP as Compensation. Use ISO date text for base_date, a numeric type for salary and NULL for blank amounts.",
            "Keep November and December. Use PARTITION BY to restart the sequence for each employee, order by date and fetch the preceding salary with LAG.",
            "In the outer query, select December and count only people with both salary values. This excludes December hires with no previous record from the denominator.",
            "Sum one for each increase. Divide by the comparable headcount and consider how this measure differs from the change in average salary.",
        ),
        "Among employees with both salaries, how many saw an increase in December and what percentage is that?",
        f"Of {comparable} comparable employees, {increases} received increases ({share}). This percentage measures how widespread raises were, regardless of their size.",
        "LAG retrieves the preceding row in sequence. A December-only filter inside the window query removes November. Keeping every month risks reaching across a missing month.",
        query,
        "SQL",
    )


GUIDES = (
    Guide("excel-headcount", "workforce", ("xlsx", "csv"), excel_headcount),
    Guide("sql-join", "workforce", ("zip",), sql_join),
    Guide(
        "data-cleaning",
        "workforce",
        ("csv", "audit", "clean"),
        data_cleaning,
        mode="mixed",
    ),
    Guide("power-bi-hires", "workforce", ("csv",), power_bi_hires),
    Guide("tableau-departments", "workforce", ("csv",), tableau_departments),
    Guide("sql-recruitment-funnel", "workforce", ("zip",), sql_recruitment, week=1),
    Guide("sql-lag-salary", "pay", ("zip",), sql_lag_salary, week=3),
)
