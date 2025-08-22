import pandas as pd
import polars as pl
from datetime import datetime

def process_reports(ar_report_path, ar_denial_path, transaction_report_path, wfms_report_path, output_path):

    # Load data
    df_ar_report = pd.read_csv(ar_report_path)
    df_ar_denial = pd.read_csv(ar_denial_path)
    df_transaction_report = pd.read_excel(transaction_report_path, skiprows=4)
    df_wfms = pd.read_csv(wfms_report_path)

    # AR Report column cleanup and renaming
    cols_to_remove = [
        'textbox2', 'textbox1', 'textbox23', 'textbox77', 'textbox79',
        'txtGroupByCarrierNameCodeHeaderr0c1', 'txtGroupByCarrierNameCodeHeaderr0c4',
        'textbox17', 'textbox70','txtGroupByPatientNameHeaderr0c6','txtGroupByPatientNameHeaderr0c9',
        'txtGroupByPatientNameHeaderr1c7','textbox25','textbox39','textbox87'
    ]
    df_ar_report = df_ar_report.drop(columns=cols_to_remove, errors='ignore')
    df_ar_report = df_ar_report.rename(columns={
        'txtReportCriteria': 'Practice',
        'textbox90': 'Chart Number',
        'textbox19': 'Patient Name',
        'txtGroupByPatientNameHeaderr1c2': 'DOB',
        'txtGroupByAgingDateHeaderr0c0': 'Modify Date',
        'txtDetail': 'Provider',
        'txtDetailsr0c2': 'CPT',
        'txtDetailsr0c3': 'DOS',
        'txtDetailsr0c5': 'Amount'
    })
    df_ar_report['Chart Number'] = df_ar_report['Chart Number'].astype(str).str.replace('Chart #:', '')
    df_ar_report['Modify Date'] = df_ar_report['Modify Date'].astype(str).str.replace('Aging Date:', '')

    # Denial Report column cleanup and renaming
    cols_to_remove_denial = [
        'ReportName', 'textbox9', 'textbox17', 'textbox15',
        'textbox5','textbox49',
        'textbox61', 'textbox41','textbox68','textbox11',
        'textbox10', 'textbox1', 'textbox64', 'textbox67'
    ]
    df_ar_denial = df_ar_denial.drop(columns=cols_to_remove_denial, errors='ignore')
    df_ar_denial = df_ar_denial.rename(columns={
        'PracticeName': 'Practice',
        'textbox2': 'Insurance Name',
        'textbox3': 'Provider',
        'textbox22': 'Visit #',
        'textbox29': 'DOS',
        'textbox26': 'CPT',
        'textbox12': 'Denial Date',
        'textbox14': 'Amount'
    })
    df_ar_denial['Insurance Name'] = df_ar_denial['Insurance Name'].astype(str).str.replace('Carrier: ', '')

    # Merge denial with transaction report for Chart Number and Patient Name
    unique_visits = df_ar_denial.groupby('Visit #').size().reset_index(name='count')
    unique_visits = unique_visits.merge(
        df_transaction_report[['Visit #', 'Chart Number', 'Patient Name']],
        on='Visit #',
        how='left'
    )
    unique_visits = unique_visits.drop_duplicates(subset=['Visit #'])

    # Join with polars for performance
    unique_visits_pl = pl.from_pandas(unique_visits)
    df_ar_denial_pl = pl.from_pandas(df_ar_denial)
    df_ar_denial_pl = df_ar_denial_pl.join(unique_visits_pl, on='Visit #', how='left')
    df_ar_denial = df_ar_denial_pl.to_pandas()

    # Composite key for matching
    df_ar_report['Chart Number'] = df_ar_report['Chart Number'].astype(str).str.strip()
    df_ar_report['DOS'] = df_ar_report['DOS'].astype(str)
    df_ar_denial['Chart Number'] = df_ar_denial['Chart Number'].astype(str)
    df_ar_denial['DOS'] = df_ar_denial['DOS'].astype(str)
    df_ar_report['composite_key'] = df_ar_report['Chart Number'] + '|' + df_ar_report['DOS']
    df_ar_denial['composite_key'] = df_ar_denial['Chart Number'] + '|' + df_ar_denial['DOS']
    denial_keys = set(df_ar_denial['composite_key'])

    # Categorize AR report
    df_ar_report['Category'] = df_ar_report['composite_key'].apply(
        lambda x: 'Denial' if x in denial_keys else 'Old AR'
    )

    # Date calculations
    df_ar_report['Modify Date'] = pd.to_datetime(df_ar_report['Modify Date'], errors='coerce')
    today = datetime.today().date()
    df_ar_report['Days Since Modify'] = (today - df_ar_report['Modify Date'].dt.date).apply(
        lambda x: x.days if pd.notnull(x) else None
    )
    df_ar_report = df_ar_report.loc[
        ~((df_ar_report['Category'] == 'Old AR') & (df_ar_report['Days Since Modify'] <= 30))
    ]

    # WFMS keys and filtering
    df_ar_report['Modify Date'] = pd.to_datetime(df_ar_report['Modify Date'], errors='coerce').dt.strftime('%m/%d/%Y')
    df_wfms['DOS'] = pd.to_datetime(df_wfms['DOS'], errors='coerce').dt.strftime('%m/%d/%Y')
    df_wfms['Last_Act_Dt'] = pd.to_datetime(df_wfms['Last_Act_Dt'], errors='coerce').dt.strftime('%m/%d/%Y')
    df_wfms['Key'] = (
        df_wfms['Pat_ID'].astype(str) + '|' +
        df_wfms['DOS'].astype(str) + '|' +
        df_wfms['Last_Act_Dt'].astype(str)
    )
    wfms_non_denial_keys = set(df_wfms.loc[df_wfms['Category'] != 'Denial', 'Key'])
    wfms_denial_keys = set(df_wfms.loc[df_wfms['Category'] == 'Denial', 'Key'])
    df_ar_report['Key'] = (
        df_ar_report['Chart Number'].astype(str) + '|' +
        df_ar_report['DOS'].astype(str) + '|' +
        df_ar_report['Modify Date'].astype(str)
    )
    df_ar_report = df_ar_report[
        ~(
            (df_ar_report['Category'] == 'Old AR') &
            (df_ar_report['Key'].isin(wfms_non_denial_keys))
        )
    ]
    df_ar_report = df_ar_report[
        ~(
            (df_ar_report['Category'] == 'Denial') &
            (df_ar_report['Key'].isin(wfms_denial_keys))
        )
    ]
    df_ar_report = df_ar_report.drop(columns=['composite_key', 'Days Since Modify', 'Key'], errors='ignore')

    # Save result
    df_ar_report.to_csv(output_path, index=False)
    return df_ar_report

# usage:
result_df = process_reports(
    ar_report_path=r"C:\Users\ppasoriya\Downloads\CarrierArDetail.csv",
    ar_denial_path=r"C:\Users\ppasoriya\Downloads\CarrierDenialAnalysis.csv",
    transaction_report_path=r"C:\Users\ppasoriya\Downloads\TransactionDetail.xlsx",
    wfms_report_path=r"C:\Users\ppasoriya\Downloads\report.csv",
    output_path=r"C:\Users\ppasoriya\Downloads\output1.csv"
)