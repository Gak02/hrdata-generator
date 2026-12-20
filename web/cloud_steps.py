"""Reviewed Excel instructions for the fixed 2025 practice workbooks."""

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
}
