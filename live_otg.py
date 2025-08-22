import pandas as pd
import polars as pl
import numpy as np

def process_otg_data(
    raw_path,
    business_rules_path,
    payer_contract_path,
    diagnos_series_path,
    merged_output_path,
    cleaned_raw_data_path,
    raw_data_with_business_rules_path,
    final_raw_data_path
):

    # Load raw data and reference files
    raw_df = pd.read_csv(raw_path, sep='\t')
    raw_df = raw_df[raw_df['Billing Status'] != 'PENDING_ELIGIBILITY']
    raw_df['Test Panel'] = raw_df['Test Panel'].apply(lambda x: 'NIPT' if 'NIPT' in str(x) else x)
    business_rule_df = pd.read_excel(business_rules_path)
    payer_contract_df = pd.read_excel(payer_contract_path)
    diagnos_series_df = pd.read_excel(diagnos_series_path)

    # Group by 'Sample ID' and 'Collection Date'
    raw_group_df = (
        raw_df.groupby(['Sample ID', 'Collection Date'], as_index=False)
        .agg({
            'Procedure Codes': lambda x: ', '.join(x.dropna().astype(str)),
            'Charge Message Procedure Code Modifiers': lambda x: ', '.join(x.dropna().astype(str).unique())
        })
    )

    # Convert to polars and join
    for col in raw_df.columns:
        raw_df[col] = raw_df[col].astype(str)
    pl_raw_df = pl.from_pandas(raw_df)
    pl_raw_group_df = pl.from_pandas(raw_group_df)
    pl_merged = pl_raw_df.join(
        pl_raw_group_df,
        on=['Sample ID', 'Collection Date'],
        how='left',
        suffix='_agg'
    )
    pl_merged.write_csv(merged_output_path)

    # Back to pandas, remove duplicates
    raw_df = pl_merged.to_pandas()
    raw_df = raw_df.drop_duplicates(subset=['Sample ID', 'Collection Date'])
    raw_df.to_csv(cleaned_raw_data_path, index=False)

    # Strip join keys
    raw_df['Insurance Provider'] = raw_df['Insurance Provider'].astype(str).str.strip()
    raw_df['Test Panel'] = raw_df['Test Panel'].astype(str).str.strip()
    business_rule_df['Insurance Provider'] = business_rule_df['Insurance Provider'].astype(str).str.strip()
    business_rule_df['Test Panel'] = business_rule_df['Test Panel'].astype(str).str.strip()

    # Merge with business rules
    raw_df = pd.merge(
        raw_df,
        business_rule_df,
        on=['Insurance Provider', 'Test Panel'],
        how='left',
        indicator='Match_Flag'
    )
    raw_df['Match_Flag'] = raw_df['Match_Flag'].apply(lambda x: 'Payer & Panel matched' if x == 'both' else 'Payer or Panel not found')

    # Secondary insurance validation
    def validate_secondary_insurance(row):
        if str(row.get('Secondary Insurance Rule', '')).strip().lower() == 'yes':
            if pd.notna(row.get('Insurance Provider.1', '')) and str(row['Insurance Provider.1']).strip():
                return row['Insurance Provider.1']
            else:
                return 'No'
        else:
            return 'No'
    raw_df['Secondary insurance validate'] = raw_df.apply(validate_secondary_insurance, axis=1)
    raw_df = raw_df.drop_duplicates(subset=['Sample ID', 'Collection Date'])
    raw_df.to_csv(raw_data_with_business_rules_path, index=False)

    # Filter for secondary insurance
    filtered_df = raw_df[raw_df['Secondary insurance validate'] != 'No']

    # Payer contract match
    payer_set = set(payer_contract_df['Payer in GxLIMS'].astype(str).str.strip())
    filtered_df['Payer_Match'] = filtered_df['Secondary insurance validate'].astype(str).str.strip().apply(
        lambda x: 'Yes' if x in payer_set else 'No'
    )

    # Merge with business_rule_df for secondary insurance
    merged_df = pd.merge(
        filtered_df,
        business_rule_df,
        left_on=['Secondary insurance validate', 'Test Panel'],
        right_on=['Insurance Provider', 'Test Panel'],
        how='left',
        suffixes=('', '_medicaid')
    )
    merged_df = merged_df.drop_duplicates(subset=['Sample ID', 'Collection Date'])

    # Map columns back to raw_df
    columns_to_map = ['Sample ID', 'Collection Date'] + [
        col for col in merged_df.columns if col not in raw_df.columns and col not in ['Sample ID', 'Collection Date']
    ]
    mapping_df = merged_df[columns_to_map].drop_duplicates(subset=['Sample ID', 'Collection Date'])
    raw_df = pd.merge(
        raw_df,
        mapping_df,
        on=['Sample ID', 'Collection Date'],
        how='left',
        suffixes=('', '_from_merged')
    )

    # Update CPT and Diagnosis Sequence
    mask = (
        (raw_df['Secondary insurance validate'] == raw_df['Insurance Provider_medicaid']) &
        (raw_df['Payer_Match'] == 'Yes')
    )
    raw_df.loc[mask, 'CPT Codes'] = raw_df.loc[mask, 'CPT Codes_medicaid']
    raw_df.loc[mask, 'Diagnosis Sequecne'] = raw_df.loc[mask, 'Diagnosis Sequecne_medicaid']

    # Drop intermediate columns
    columns_to_drop = [
        'Secondary insurance validate',
        'Payer_Match',
        'Insurance Provider_medicaid',
        'CPT Codes_medicaid',
        'Diagnosis Sequecne_medicaid',
        'Secondary Insurance Rule_medicaid',
        'Financial Class_medicaid',
        'Conditions_medicaid'
    ]
    raw_df = raw_df.drop(columns=columns_to_drop, errors='ignore')
    raw_df = raw_df.reset_index(drop=True)

    # Procedure audit
    def audit_procedure(row):
        proc_agg = [x.strip() for x in str(row.get('Procedure Codes_agg', '')).split(',') if x.strip()]
        cpt_codes = [x.strip() for x in str(row.get('CPT Codes', '')).split(',') if x.strip()]
        return 'Matched' if proc_agg == cpt_codes else 'Rejected'
    raw_df['Procedure_Audit'] = raw_df.apply(audit_procedure, axis=1)
    raw_df.columns = raw_df.columns.str.strip()

    # Diagnosis audit setup
    trimester2 = {
        'Trimester2': [
            "O09.521", "O09.522", "O09.523", "O09.291", "O09.292", "O09.293",
            "O09.511", "O09.512", "O09.513", "O09.891", "O09.892", "O09.893",
            "O09.211", "O09.212", "O09.213", "O09.811", "O09.812", "O09.813",
            "O09.611", "O09.612", "O09.613"
        ]
    }
    trimester = {
        'Trimester': [
            "Z34.81", "Z34.82", "Z34.83",
            "Z34.01", "Z34.02", "Z34.03"
        ]
    }
    gender = "Z31.430"
    pregnancy = "Z33.1"
    var_to_icd = {
        "Trimester": trimester["Trimester"],
        "Gender": [gender],
        "Pregnancy": [pregnancy]
    }

    def audit_diag_order(row):
        codes = [x.strip() for x in str(row['Diagnosis Codes']).split('~') if x.strip()]
        test_panel = str(row.get('Test Panel', '')).strip()
        if test_panel == 'NIPT' and all(code.startswith('O') for code in codes):
            for code in codes:
                if code in trimester2['Trimester2']:
                    return "Matched"
                else:
                    return "Rejected"
        seq_vars = [x.strip() for x in str(row['Diagnosis Sequecne']).split(',') if x.strip()]
        expected = []
        for var in seq_vars:
            expected.extend(var_to_icd.get(var, []))
        expected_filtered = []
        idx = 0
        for var in seq_vars:
            icds = var_to_icd.get(var, [])
            for code in codes[idx:]:
                if code in icds:
                    expected_filtered.append(code)
                    idx += 1
                    break
            else:
                expected_filtered.append(icds[0] if icds else "")
                idx += 1
        return "Matched" if codes == expected_filtered else "Rejected"

    raw_df['Diagnosis_Audit'] = raw_df.apply(audit_diag_order, axis=1)

    # Address audit
    address_fields = [
        'Patient Address 1',
        'Patient Address City',
        'Patient Address State',
        'Patient Address Zip Code'
    ]
    def address_audit(row):
        for field in address_fields:
            if pd.isna(row.get(field, None)) or str(row.get(field, '')).strip() == '':
                return 'No'
        return 'Yes'
    raw_df['address_audit'] = raw_df.apply(address_audit, axis=1)
    
    """
    Rename the columns in the DataFrame for clarity and consistency.

    """
    col={
    'Procedure Codes_agg': 'Billed Procedure Codes',
    'Charge Message Procedure Code Modifiers_agg': 'Billed Modifiers',
    'CPT Codes': 'Reference Procedure Codes',
    'Diagnosis Sequecne': 'Reference Diagnos Sequence',
    'Insurance Provider':'Primary Insurance','Insurance Provider.1':'Secondary Insurance',
    'Insurance Provider.2':'Tertiary Insurance',
    'Diagnosis Codes':'Billed Diagnosis Codes'
        }
    raw_df=raw_df.rename(columns=col)

    columns_to_drop = [
        'Sample Accession', 'Specimen Type', 'Test Code', 'Auth Applied Date - Primary', 'Auth Number - Primary',
        'Auth Status - Secondary', 'Auth Applied Date - Secondary', 'Auth Number - Secondary',
        'Auth Status - Tertiary', 'Auth Applied Date - Tertiary', 'Auth Number - Tertiary', 'Time Sent',
        'Report Completion Date', 'Report Release Date', 'Report Details', 'Physician NPI', 'Patient First Name',
        'Patient Last Name', 'Patient SSN Available', 'Patient Address 1', 'Patient Address 2', 'Patient Address City',
        'Patient Address State', 'Patient Address Zip Code', 'Patient Address Country', 'Patient for Billing Purposes Full Name',
        'Patient for Billing Purposes First Name', 'Patient for Billing Purposes Last Name', 'Patient for Billing Purposes DOB',
        'Patient for Billing Purposes Sex', 'Patient for Billing Purposes Address 1', 'Patient for Billing Purposes Address 2',
        'Patient for Billing Purposes Address City', 'Patient for Billing Purposes Address State',
        'Patient for Billing Purposes Address Zip Code', 'Patient for Billing Purposes Address Country', 'Payment Type',
        'Procedure Codes', 'Procedure Codes PA Required', 'Procedure Codes PA Status', 'Procedure Codes Modifiers',
        'Charge Message Procedure Code Modifiers','Relation to Insured', 'Policy ID', 'Plan Type',
        'Group Number', 'Insured Person Full Name', 'Insured Person First Name', 'Insured Person Last Name',
        'Insured Person DOB', 'Insured Person Sex', 'Insured Person Address 1', 'Insured Person Address 2',
        'Insured Person Address City', 'Insured Person Address State', 'Insured Person Address Zip Code',
        'Insured Person Address Country', 'Relation to Insured.1', 'Policy ID.1', 'Plan Type.1', 'Group Number.1',
        'Insured Person Full Name.1', 'Insured Person First Name.1', 'Insured Person Last Name.1', 'Insured Person DOB.1',
        'Insured Person Sex.1', 'Insured Person Address 1.1', 'Insured Person Address 2.1', 'Insured Person Address City.1',
        'Insured Person Address State.1', 'Insured Person Address Zip Code.1', 'Insured Person Address Country                .1',
        'Relation to Insured.2', 'Policy ID.2', 'Plan Type.2', 'Group Number.2', 'Insured Person Full Name.2',
        'Insured Person First Name.2', 'Insured Person Last Name.2', 'Insured Person DOB.2', 'Insured Person Sex.2',
        'Insured Person Address 1.2', 'Insured Person Address 2.2', 'Insured Person Address City.2', 'Insured Person Address State.2',
        'Insured Person Address Zip Code.2', 'Insured Person Address Country                .2', 'Unnamed: 104', 'Unnamed: 105',
        'Unnamed: 106', 'Unnamed: 107', 'Secondary Insurance Rule', 'Financial Class', 'Conditions', 'address_audit'
    ]
    raw_df = raw_df.drop(columns=columns_to_drop, errors='ignore')

    # Save final output
    raw_df.to_csv(final_raw_data_path, index=False)
    print("Data processing complete. Final data saved to:", final_raw_data_path)
    return raw_df

# Example usage:
raw_path = r"C:\Users\ppasoriya\Documents\Partap\sample3.tsv"
business_rules_path = r"C:\Users\ppasoriya\Documents\Partap\business_rules.xlsx"
payer_contract_path = r"C:\Users\ppasoriya\Documents\Partap\payer_contract.xlsx"
diagnos_series_path = r"C:\Users\ppasoriya\Documents\Partap\diagnos_series.xlsx"

df = process_otg_data(
    raw_path,
    business_rules_path,
    payer_contract_path,
    diagnos_series_path,
    "C:/Users/ppasoriya/Documents/OTG Project/merged_output.csv",
    "C:/Users/ppasoriya/Documents/OTG Project/cleaned_raw_data.csv",
    "C:/Users/ppasoriya/Documents/OTG Project/raw_data_with_business_rules.csv",
    "C:/Users/ppasoriya/Documents/OTG Project/final_raw_data.csv"
)