"""Reviewed Excel and SQL instructions for the fixed 2025 practice downloads."""

_TABLE_JA = (
    "見出しから最終行までの表全体を選択し、［挿入］の［テーブル］で先頭行を見出しにします。"
    "テーブル内をクリックし、［挿入］の［ピボットテーブル］で新しいシートに集計表を作ります。"
)
_TABLE_EN = (
    "Select the full data range including headers. Choose Insert, then Table and check "
    "My table has headers. Click inside the table and use Insert, then PivotTable "
    "to create a report on a new worksheet."
)
_YEAR_END_JA = (
    "ピボットテーブルの［フィルター］に base_date、is_primary_position、resign_date を入れ、"
    "それぞれ 2025-12-01、TRUE、2999-12-31 を選びます。これで12月末の退職者を除いた主所属だけが残ります。"
)
_YEAR_END_EN = (
    "In the PivotTable, put base_date, is_primary_position and resign_date in Filters. "
    "Select 2025-12-01, TRUE and 2999-12-31 respectively to keep primary assignments "
    "and exclude December departures."
)


def _count_ja(field):
    return (
        f"［行］に {field}、［値］に emp_id を入れ、"
        "emp_id の［値フィールドの設定］で集計方法を［個数］にします。"
    )


def _count_en(field):
    return (
        f"Put {field} in Rows and emp_id in Values. "
        "Open Value Field Settings for emp_id and choose Count."
    )


STEPS = {
    "tenure-bands": {
        "ja": [
            (
                "XLSXをExcelで開き、列の順序と日付の文字列はそのままにします。AA1に tenure_years、"
                "AA2に =2025-VALUE(LEFT(H2,4)) と入力し、最終行まで式をコピーします。"
                "H列の hire_date から入社年を取り出し、2025年末の勤続満年数を求める式です。"
            ),
            _TABLE_JA,
            _YEAR_END_JA,
            _count_ja("tenure_years"),
            (
                "0年の行が勤続1年未満の人数です。1年から4年までの人数を足し、"
                "総計からこの合計と0年の人数を引くと、勤続5年以上の人数が求まります。"
            ),
        ],
        "en": [
            (
                "Open the XLSX in Excel. Keep the column order and dates as text. Enter tenure_years "
                "in AA1 and =2025-VALUE(LEFT(H2,4)) in AA2. Fill down to the last record. "
                "This subtracts the hire year in column H (hire_date) from 2025 to get completed years at year-end."
            ),
            _TABLE_EN,
            _YEAR_END_EN,
            _count_en("tenure_years"),
            (
                "Read the count for 0 years as the group with less than one year of service. "
                "Add the counts for years 1 through 4. Subtract both groups from the grand total "
                "to find how many employees have at least 5 years of service."
            ),
        ],
    },
    "age-profile": {
        "ja": [
            (
                "ExcelでXLSXを開き、C列の birth_date は文字列のままにします。AA1に age_years、"
                "AA2に =2025-VALUE(LEFT(C2,4)) と入力し、最終行まで式をコピーします。"
                "12月31日には全員がその年の誕生日を迎えているため、年の差が満年齢になります。"
            ),
            _TABLE_JA,
            _YEAR_END_JA,
            _count_ja("age_years"),
            (
                "行見出しの年齢を右クリックして［グループ化］を選び、開始を0、終了を79、単位を40にします。"
                "この教材では全員が範囲に収まるので、0～39歳と40～79歳の2行で人数を比較できます。"
            ),
        ],
        "en": [
            (
                "Open the XLSX in Excel and keep birth_date in column C as text. Enter age_years "
                "in AA1 and =2025-VALUE(LEFT(C2,4)) in AA2. Fill down to the last record. "
                "By December 31 every birthday has passed, so the year difference gives age in completed years."
            ),
            _TABLE_EN,
            _YEAR_END_EN,
            _count_en("age_years"),
            (
                "Right-click an age in the row labels and choose Group. Set Starting at to 0, "
                "Ending at to 79 and By to 40. This range covers everyone in the sample. "
                "Compare the counts for ages 0–39 and 40–79."
            ),
        ],
    },
    "contract-renewals": {
        "ja": [
            (
                "ExcelでXLSXを開き、L列の contract_end_date は文字列のままにします。AA1に end_year、"
                'AA2に =IF(L2="","未入力",LEFT(L2,4)) と入力し、最終行まで式をコピーします。'
                "満了日のない行に「未入力」と表示されることを確認します。"
            ),
            _TABLE_JA,
            _YEAR_END_JA,
            _count_ja("end_year"),
            (
                "行ラベルの一覧で「未入力」だけを外します。総計が満了日の記録のある人数、"
                "2026の行がそのうち翌年に満了予定の人数です。更新の有無はこの表からは分かりません。"
            ),
        ],
        "en": [
            (
                "Open the XLSX in Excel and keep contract_end_date in column L as text. "
                'Enter end_year in AA1 and =IF(L2="","Missing",LEFT(L2,4)) in AA2. '
                "Fill down to the last record. Check that a blank date produces the label Missing."
            ),
            _TABLE_EN,
            _YEAR_END_EN,
            _count_en("end_year"),
            (
                "In the row label filter, clear only Missing. The grand total counts people with "
                "a recorded end date. The 2026 row counts those due next year within that total. "
                "The date alone cannot tell you if the contract will be renewed."
            ),
        ],
    },
    "employment-mix": {
        "ja": [
            (
                "XLSXをExcelで開き、F列の emp_type で雇用形態を確認します。"
                "給与欄の salary が空白の行も含め、A列からZ列まで全件を使います。"
            ),
            _TABLE_JA,
            _YEAR_END_JA,
            _count_ja("emp_type"),
            (
                "正社員、契約社員、派遣社員の各行で人数を読み取ります。"
                "3行の合計が総計と一致することを確認し、給与の記録がない派遣社員も集計に含めます。"
            ),
        ],
        "en": [
            (
                "Open the XLSX in Excel and locate emp_type in column F. Use all records "
                "from columns A through Z, including rows with a blank salary."
            ),
            _TABLE_EN,
            _YEAR_END_EN,
            _count_en("emp_type"),
            (
                "Read the counts for Full-time, Contract and Temporary. Check that the three "
                "counts add up to the grand total and include temporary employees whose salary is blank."
            ),
        ],
    },
    "graduate-hiring": {
        "ja": [
            (
                "ExcelでXLSXを開き、H列の hire_date とY列の base_date は文字列のままにします。"
                "AA1に hired_this_month、AA2に =H2=Y2 と入力し、最終行まで式をコピーします。"
                "この教材では入社日は月初なので、入社月の行だけがTRUEになります。"
            ),
            _TABLE_JA,
            (
                "ピボットテーブルの［フィルター］に hired_this_month と is_primary_position を入れ、"
                "両方でTRUEを選びます。入社後に退職した人も対象なので、resign_date は絞り込みません。"
            ),
            _count_ja("hire_type"),
            (
                "新卒と中途の人数を読み取ります。2行の合計が総計と一致することを確認し、"
                "元の表で同じ emp_id を追って入社月の主所属が1行だけ数えられたか確かめます。"
            ),
        ],
        "en": [
            (
                "Open the XLSX in Excel. Keep hire_date in column H and base_date in column Y as text. "
                "Enter hired_this_month in AA1 and =H2=Y2 in AA2. Fill down to the last record. "
                "Hires start on the first of a month in this sample, so only the hire month returns TRUE."
            ),
            _TABLE_EN,
            (
                "In the PivotTable, put hired_this_month and is_primary_position in Filters. "
                "Select TRUE for both. Leave resign_date unfiltered to include hires who later left."
            ),
            _count_en("hire_type"),
            (
                "Read the counts for New graduate and Experienced. Check their sum against the grand total. "
                "Trace one new hire by emp_id in the source to confirm only the primary row for the hire month counts."
            ),
        ],
    },
    "salary-budget": {
        "ja": [
            "CSVを Roster として取り込みます。salary は数値、空欄はNULL、base_date、resign_date、is_primary_position は文字列にします。",
            "base_date が 2025-12-01、is_primary_position が True、resign_date が 2999-12-31 の行に絞ります。これで年末在籍者の主所属が残ります。",
            "掲載のSQLを実行し、salary に値がある人数を covered、全行数から covered を引いた人数を missing で確認します。",
            "annual は記録のある年収額の合計です。単位は円です。ほかの月まで加えると、同じ人の年収が重複します。",
        ],
        "en": [
            "Import the CSV as Roster. Use a numeric type for salary, NULL for blanks and text for base_date, resign_date and is_primary_position.",
            "Keep rows with base_date set to 2025-12-01, is_primary_position set to True and resign_date set to 2999-12-31. These are the primary assignments still active at year-end.",
            "Run the supplied SQL. Read covered as the count of populated salary values. Subtract that count from the filtered row count to check missing.",
            "Read annual as the sum of known annual salary rates in USD. Including earlier months would count the same annual rate repeatedly.",
        ],
    },
    "bonus-budget": {
        "ja": [
            "ZIPから Compensation.csv を取り出し、Compensation として読み込みます。emp_id は文字列、bonus_amount は数値とし、空欄はNULLにします。",
            "2025年分の表で bonus_amount が0より大きい行だけを使います。これで未記録の行と支給額が0円の行が外れます。",
            "掲載のSQLを実行します。recipients では emp_id の重複を除き、同じ人に複数回支給しても1人と数えます。",
            "total では対象の全行の bonus_amount を円単位で合計します。同じ金額の支給が複数あっても、金額は重複を除かずに足します。",
        ],
        "en": [
            "Extract Compensation.csv from the ZIP and import it as Compensation. Use text for emp_id, a numeric type for bonus_amount and NULL for blanks.",
            "Keep only positive bonus_amount values in this 2025 file. This removes both zero amounts and missing payments.",
            "Run the supplied SQL. The recipients column counts distinct emp_id values, so a person paid more than once counts once.",
            "Read total as the sum of bonus_amount in USD across all qualifying payments. Include every payment even when amounts match.",
        ],
    },
    "exit-reasons": {
        "ja": [
            "ZIP内の Resignation.csv を Resignation として取り込みます。resignation_reason は文字列にし、理由の区切り記号や空白を残します。",
            "この表は2025年の退職者1人につき1行です。掲載のSQLを実行し、全行を数えた exits を確認します。",
            "voluntary は resignation_reason が自己都合の3区分に一致する件数です。SQLには日本語版と英語版それぞれの表記が入っています。",
            "career はそのうち「自己都合 - キャリアチェンジ」の件数です。career は voluntary に、voluntary は exits に含まれるため、3列は合算しません。",
        ],
        "en": [
            "Extract Resignation.csv from the ZIP and load it as Resignation. Import resignation_reason as text and preserve spaces and punctuation in each label.",
            "Each row represents one person who left in 2025. Run the supplied SQL and check the full row count in exits.",
            "Read voluntary as the count of rows where resignation_reason matches any of the three voluntary categories. The query lists labels for both language editions.",
            "Read career as the count marked Voluntary - Career Change. These departures already count toward voluntary and exits, so adding the columns would double-count people.",
        ],
    },
    "hiring-channels": {
        "ja": [
            "ZIP内の Recruitment.csv を Recruitment として読み込みます。outcome、source と日付列は文字列にし、日付は年・月・日の順でハイフン区切りのままにします。",
            "outcome が hired で、hire_date が 2025-01-01 から 2025-12-31 までの行を両端を含めて選びます。応募日で区切ると前年に応募した入社者が漏れます。",
            "掲載のSQLを実行し、対象の全件数を hires で確認します。source が referral の件数が referrals、agency の件数が agencies です。",
            "hires から referrals と agencies を引き、ほかの経路からの入社人数も確認します。採用率を比較するには、別途、経路ごとの応募者数も必要です。",
        ],
        "en": [
            "Extract Recruitment.csv from the ZIP and import it as Recruitment. Keep outcome, source and the dates as text. Preserve the year-month-day order and hyphens.",
            "Keep rows with outcome set to hired and hire_date from 2025-01-01 through 2025-12-31 inclusive. Filtering on application date could miss people who applied the previous year.",
            "Run the supplied SQL. Read hires as the total number of matching rows. The referrals and agencies columns count rows where source is referral and agency respectively.",
            "Subtract referrals and agencies from hires to check the contribution of other channels. Comparing conversion rates would also require counts of applicants by channel.",
        ],
    },
    "distinct-employees": {
        "ja": [
            "2025年分のCSVを Roster として取り込みます。emp_id と is_primary_position はどちらも文字列にします。",
            "is_primary_position が True の主所属だけを選びます。年間に一度でも在籍した人を数えるため、退職者の行も残します。",
            "掲載のSQLを実行します。employee_months は対象行をすべて数えた延べ人月、people は emp_id の重複を除いた実人数です。",
            "12か月在籍した人は employee_months に12、people に1加わります。年内の在籍者に1人ずつ案内を送る場合は people を使います。",
        ],
        "en": [
            "Import the 2025 CSV as Roster. Load emp_id and is_primary_position as text.",
            "Keep only primary rows where is_primary_position is True. Leave people who departed during the year in scope because the list covers anyone employed during the year.",
            "Run the supplied SQL. The employee_months column counts every matching row. The people column counts each distinct emp_id once.",
            "Check the units with a full-year employee. That person contributes 12 to employee_months and 1 to people. Use people to size an invitation list with one entry per employee.",
        ],
    },
    "annual-turnover": {
        "ja": [
            "CSVを Roster として読み込みます。emp_id、base_date、resign_date、is_primary_position は文字列とし、is_primary_position が True の主所属を使います。",
            "掲載のSQLを実行し、base_date が 2025-01-01 の行で emp_id の重複を除いた人数を opening で確認します。教材では1月の入社がないため、この人数が年初の在籍者数です。",
            "exits は年間を通じて resign_date が在籍中を表す 2999-12-31 以外の人を emp_id ごとに1回数えます。年内に入社して退職した人も含めます。",
            "exits を opening で割り、100を掛けて小数第1位に丸めた値が percent です。分母は年初の人数で固定します。",
        ],
        "en": [
            "Load the CSV as Roster with emp_id, base_date, resign_date and is_primary_position stored as text. Keep primary assignments where is_primary_position is True.",
            "Run the supplied SQL. Check opening against the distinct emp_id count for base_date 2025-01-01. There are no January hires in this exercise, so this gives the opening headcount.",
            "For exits, count each emp_id once across the year when resign_date differs from the active marker 2999-12-31. Include people who joined and left during the same year.",
            "Check percent by dividing exits by opening, multiplying by 100 and rounding to one decimal place. Keep the opening headcount as the denominator throughout.",
        ],
    },
    "grade-promotions": {
        "ja": [
            "ZIPから Monthly_Snapshot.csv を取り出し、Monthly_Snapshot として読み込みます。emp_id、base_date、is_primary_position、job_grade は文字列、空欄はNULLにします。",
            "同じ表に n と d の別名を付け、emp_id で内部結合します。base_date は n で 2025-11-01、d で 2025-12-01 に絞ります。",
            "両月とも is_primary_position が True で job_grade がNULLでない行を残します。月初の比較なので12月末に退職する人も含みます。",
            "掲載のSQLを実行し、比較できた人数を comparable、12月の job_grade が11月より高い人数を promotions で確認します。等級は Lv1 から Lv6 の1桁なので文字列の順序で比較できます。",
        ],
        "en": [
            "Extract Monthly_Snapshot.csv from the ZIP and import it as Monthly_Snapshot. Load emp_id, base_date, is_primary_position and job_grade as text. Map blanks to NULL.",
            "Join the table to itself on emp_id using aliases n and d. Restrict base_date to 2025-11-01 for n and 2025-12-01 for d.",
            "For both months require is_primary_position to be True and job_grade to be present. These are start-of-month assignments, so December departures still count.",
            "Run the supplied SQL. Read comparable as the number of matched people and promotions as the number whose December job_grade exceeds their November grade. Text order works here because Lv1 through Lv6 use single digits.",
        ],
    },
}
