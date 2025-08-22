import streamlit as st
import pandas as pd
import os

st.title("📥 Excel Upload and Save Utility")

# Folder where you want to save
SAVE_DIR = "uploaded_files"
os.makedirs(SAVE_DIR, exist_ok=True)

# Upload the file
uploaded_file = st.file_uploader("Upload an Excel file", type=["xlsx", "xls"])

if uploaded_file is not None:
    try:
        # Read the Excel file for preview
        df = pd.read_excel(uploaded_file)
        st.success("✅ File read successfully!")
        st.dataframe(df)

        # Get the original filename
        original_filename = uploaded_file.name

        # Save to disk
        save_path = os.path.join(SAVE_DIR, original_filename)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        st.success(f"📂 File saved to: `{save_path}`")

    except Exception as e:
        st.error(f"❌ Error processing file: {e}")
