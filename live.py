# app.py
import sys
import os
import shlex
import tempfile
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st
import pandas as pd

st.set_page_config(page_title="One-Click Runner", page_icon="⚡", layout="wide")
st.title("⚡ OTG Python Script Runner")

# =============================
# FIXED PATHS
# =============================
DEFAULT_SCRIPT_PATH = r"C:\Users\ppasoriya\Documents\Partap\live_otg.py"
DEFAULT_OUTPUT_PATH = Path(r"C:\Users\ppasoriya\Documents\OTG Project\final_raw_data.csv")

# Persist the last found output path across reruns
if "last_output_path" not in st.session_state:
    st.session_state["last_output_path"] = str(DEFAULT_OUTPUT_PATH)

# Columns to show in preview (order kept if present)
PREVIEW_COLS_TARGET = [
    "Sample ID",
    "Collection Date",
    "Date Received",
    "Date of Service",
    "Test Panel",
    "Billing Status",
    "Auth Status - Primary",
    "Report Result",
    "Client Name",
    "Physician Name",
    "Patient Full Name",
    "Patient DOB",
    "Patient Sex",
    #"Billed Diagnosis Codes",
    "Primary Insurance",
    "Secondary Insurance",
    "Tertiary Insurance",
    "Billed Procedure Codes",
    "Billed Modifiers",
    "Billed Diagnosis Codes",
    "Reference Procedure Codes",
    "Reference Diagnos Sequence",
    "Match_Flag",
    "Procedure_Audit",
    "Diagnosis_Audit",
]

# Filters only apply on these 3 (text) columns
FILTER_COLS = ["Match_Flag", "Procedure_Audit", "Diagnosis_Audit"]
BLANK = "(blank)"  # sentinel for NaN/empty cells in UI


# =============================
# Helpers
# =============================
def load_output_for_preview(path: Path) -> pd.DataFrame | None:
    """Load CSV/XLSX for preview as strings to avoid dtype issues."""
    try:
        if path.suffix.lower() == ".csv":
            return pd.read_csv(path, dtype=str, low_memory=False)
        if path.suffix.lower() in (".xlsx", ".xls"):
            # pip install openpyxl
            return pd.read_excel(path, dtype=str)
    except Exception as e:
        st.warning(f"Could not load preview: {e}")
    return None


def _norm(name: str) -> str:
    """Normalize a column name (lowercase, alnum only)."""
    return "".join(ch.lower() for ch in name if ch.isalnum())


def map_requested_columns(df: pd.DataFrame, targets: list[str]) -> dict[str, str | None]:
    """
    Map each requested column name to an actual df column using normalization.
    Returns dict: target_name -> actual_name_or_None
    """
    actuals = df.columns.tolist()
    norm_map = {_norm(col): col for col in actuals}
    result: dict[str, str | None] = {}
    for t in targets:
        t_norm = _norm(t)
        actual = norm_map.get(t_norm)
        if actual is None:
            # fallback: startswith match
            candidates = [col for col in actuals if _norm(col).startswith(t_norm)]
            actual = candidates[0] if candidates else None
        result[t] = actual
    return result


def _simple_multiselect_mask(df: pd.DataFrame, col: str, key_prefix: str):
    """
    Build a simple multiselect for text column `col`.
    - Options come from values present in the column (plus BLANK for NaN).
    - No All/Clear buttons; default is all values selected.
    - Empty selection = no filter (keeps preview visible).
    Returns a boolean mask to apply on df.
    """
    # Values as displayed to the user
    disp_vals = df[col].fillna(BLANK).astype(str).str.strip()
    options = sorted(disp_vals.unique().tolist())

    sel_key = f"{key_prefix}_sel_{_norm(col)}"
    if sel_key not in st.session_state:
        st.session_state[sel_key] = list(options)

    selected = st.multiselect(
        col,
        options=options,
        default=st.session_state[sel_key],
        key=f"{key_prefix}_ms_{_norm(col)}",
    )

    # Persist current selection
    st.session_state[sel_key] = selected

    # Empty selection => no filter (True everywhere)
    if not selected:
        return pd.Series(True, index=df.index)

    return disp_vals.isin(selected)


def show_preview_selectedcols_with_3_filters(df: pd.DataFrame):
    """Show fixed preview columns; filter only on the 3 audit columns."""

    st.subheader("Preview (fixed columns; filters on 3 audit fields)")

    # Map configured names -> actual df columns
    map_preview = map_requested_columns(df, PREVIEW_COLS_TARGET)
    map_filters = map_requested_columns(df, FILTER_COLS)

    actual_preview_cols = [map_preview[t] for t in PREVIEW_COLS_TARGET if map_preview[t] in df.columns]
    actual_filter_cols = [map_filters[t] for t in FILTER_COLS if map_filters[t] in df.columns]

    missing_preview = [t for t, a in map_preview.items() if a is None]
    missing_filters = [t for t, a in map_filters.items() if a is None]
    if missing_preview:
        st.caption("⚠️ Missing preview columns: " + ", ".join(missing_preview))
    if missing_filters:
        st.caption("⚠️ Missing filter columns: " + ", ".join(missing_filters))

    with st.expander("Filter options", expanded=True):
        masks = []
        for col in actual_filter_cols:
            masks.append(_simple_multiselect_mask(df, col, key_prefix="flt"))

        max_rows = st.slider("Max rows to show", 50, 5000, 500, 50, key="row_cap")

    # Combine masks (AND). If none, keep all.
    if masks:
        combined = masks[0]
        for m in masks[1:]:
            combined = combined & m
        fdf = df.loc[combined].copy()
    else:
        fdf = df.copy()

    # Columns to display: fixed list (present ones only)
    cols_to_show = actual_preview_cols
    if not cols_to_show:
        cols_to_show = df.columns.tolist()[:20]
        st.caption("ℹ️ None of the target preview columns found; showing first 20 columns.")

    limited = fdf.loc[:, cols_to_show].head(max_rows)

    # If filters make it empty, show unfiltered rows instead (so UI never blanks)
    if limited.empty:
        st.warning("Current filter combination returned 0 rows — showing unfiltered preview instead.")
        limited = df.loc[:, cols_to_show].head(max_rows)

    st.dataframe(limited, use_container_width=True, height=520)
    st.caption(
        f"Showing {len(limited):,} rows • Columns shown: {len(cols_to_show)} "
        f"(from {len(df):,} total rows, {len(df.columns)} total columns)"
    )


# =============================
# Script source selector
# =============================
st.subheader("Script source")
src = st.radio(
    "Choose how to provide the Python script to run",
    ["Use default path", "Type a script path", "Upload a .py script"],
    horizontal=True,
    key="src_choice",
)

uploaded_script_path = None
typed_script_path = None

if src == "Type a script path":
    typed_script_path = st.text_input(
        "Script full path (.py)",
        placeholder=r"C:\Users\ppasoriya\Documents\Partap\live_otg.py",
        key="typed_script",
    )
elif src == "Upload a .py script":
    up_py = st.file_uploader(
        "Upload .py", type=["py"], accept_multiple_files=False, key="upload_py"
    )
    if up_py is not None:
        tmp_dir = Path(tempfile.mkdtemp(prefix="st_script_"))
        uploaded_script_path = tmp_dir / up_py.name
        uploaded_script_path.write_bytes(up_py.read())
        st.caption(f"Using uploaded script: `{uploaded_script_path}`")

# Final script path resolution
if src == "Use default path":
    script_path = Path(DEFAULT_SCRIPT_PATH).expanduser().resolve()
elif src == "Type a script path":
    script_path = Path(typed_script_path).expanduser().resolve() if typed_script_path else None
else:
    script_path = uploaded_script_path

if not script_path:
    st.info("No script provided yet. Falling back to default path.")
    script_path = Path(DEFAULT_SCRIPT_PATH).expanduser().resolve()


# =============================
# Optional input file (any type)
# =============================
st.subheader("Optional Input File")
c_in1, c_in2 = st.columns(2)
with c_in1:
    typed_input_path = st.text_input("Input file path (optional)", key="typed_input")
with c_in2:
    up_input = st.file_uploader(
        "Or upload input file (any type)", accept_multiple_files=False, key="upload_input"
    )

uploaded_input_path = None
if up_input is not None:
    tmp_in_dir = Path(tempfile.mkdtemp(prefix="st_input_"))
    uploaded_input_path = tmp_in_dir / up_input.name
    uploaded_input_path.write_bytes(up_input.read())
    st.caption(f"Using uploaded input: `{uploaded_input_path}`")

# Decide final input file path to pass to script
input_file_path = uploaded_input_path if uploaded_input_path is not None else (
    Path(typed_input_path).expanduser().resolve() if typed_input_path.strip() else None
)


# =============================
# Run options + RUN
# =============================
st.subheader("Run options")
overwrite = st.toggle("Overwrite output if exists", value=False, key="overwrite")
show_logs = st.toggle("Show live logs", value=True, key="show_logs")
extra_args = st.text_input(
    "Extra CLI args (optional)",
    help="Examples: --start 2025-08-01 --end 2025-08-15",
    key="extra_args",
)

st.caption(f"🔒 Default output path: `{DEFAULT_OUTPUT_PATH}`")
run_btn = st.button("▶️ Run now", key="run_btn_main", use_container_width=True)

if run_btn:
    # Ensure parent dir exists
    out_path = Path(st.session_state["last_output_path"]).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Overwrite handling
    if out_path.exists() and overwrite:
        try:
            out_path.unlink()
        except Exception as e:
            st.warning(f"Could not remove existing output before run: {e}")

    if out_path.exists() and not overwrite:
        st.error(f"Output already exists: {out_path}. Enable Overwrite to replace.")
    else:
        # Build command: python live_otg.py --out <out_path> [--input <file>] [extra args...]
        cmd = [sys.executable, str(script_path), "--out", str(out_path)]
        if input_file_path:
            cmd += ["--input", str(input_file_path)]
        if extra_args.strip():
            cmd += shlex.split(extra_args, posix=os.name != "nt")

        st.write("**Command:**")
        st.code(" ".join(shlex.quote(p) for p in cmd))

        with st.expander("Debug info", expanded=False):
            st.write(
                {
                    "python": sys.executable,
                    "script_path": str(script_path),
                    "working_dir": str(script_path.parent),
                    "expected_output": str(out_path),
                }
            )

        # Run and stream logs
        with st.status("Running…", expanded=True) as status:
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    cwd=str(script_path.parent),
                )
                for line in proc.stdout or []:
                    if show_logs:
                        st.write(line.rstrip())
                code = proc.wait()
                if code != 0:
                    status.update(label=f"❌ Failed (exit code {code})", state="error")
                else:
                    status.update(label="✅ Finished", state="complete")
                    # Remember where we saved the output for future previews
                    st.session_state["last_output_path"] = str(out_path)
            except FileNotFoundError as e:
                status.update(label="❌ Could not start the process", state="error")
                st.error(str(e))


# =============================
# ALWAYS-ON PREVIEW (outside run_btn)
# =============================
st.markdown("---")
st.header("📄 Preview")

# Allow changing which file to preview (defaults to last successful run)
preview_path_text = st.text_input(
    "Output file to preview",
    value=st.session_state["last_output_path"],
    key="preview_path_text",
    help="Change if your script writes a different file name.",
)
preview_path = Path(preview_path_text).expanduser().resolve()

# Sync if user changed path
if str(preview_path) != st.session_state["last_output_path"]:
    st.session_state["last_output_path"] = str(preview_path)

if preview_path.exists():
    df = load_output_for_preview(preview_path)
    if df is not None and not df.empty:
        show_preview_selectedcols_with_3_filters(df)
        st.success(f"Previewing: {preview_path}")
        st.download_button(
            "⬇️ Download current output",
            data=preview_path.read_bytes(),
            file_name=preview_path.name,
            mime="application/octet-stream",
            use_container_width=True,
        )
    else:
        st.info("Preview not available (empty or unsupported format).")
else:
    st.info(f"No output file found at: {preview_path}")
