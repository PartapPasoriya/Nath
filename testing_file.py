import requests
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo  # Python 3.9+

api_url = "http://10.200.80.242:8013/send-email/"

headers = {
    # "Content-Type": "application/json",
    "X-API-KEY": "nathmds"  # replace with your actual API key
    # "api-key": "nathmds"  # replace with your actual API key
}
# For array fields in multipart, repeat the field name



# --- Option A (recommended): add 2 BUSINESS days (skip Sat/Sun) ---
def two_business_days_from_now_ist() -> str:
    d = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    added = 0
    while added < 2:
        d += timedelta(days=1)
        if d.weekday() < 5:  # Mon–Fri = 0..4
            added += 1
    return d.strftime("%m/%d/%Y")
appt_date = two_business_days_from_now_ist()
def build_email_body(appt_date) -> str:
    # appt_date = two_business_days_from_now_ist()
    return (
        f"Hello Everyone,\n\n"
        f"Attached are the Checkout forms by location for appointment date {appt_date}. "
        f"Kindly review and let us know if any changes are required."
    )

body = build_email_body(appt_date)
print(body)  # use this 'body' in your API call


data = [
    ("to", "pshaw@nos-mds.com"),
    # ("to", "second@example.com"),        # add more recipients by repeating
    # ("cc", "cc1@example.com"),           # optional, repeat for more CCs
    ("subject", f"Test Email - {appt_date}"),
    #("body", "This is a test email sent via API."),
    ("body", body),
]

path = Path(r"C:\Users\ppasoriya\Documents\2020-Scrum-Guide-US.pdf")

with path.open("rb") as f:
    files = [
        ("files", (path.name, f, "application/pdf"))  # <-- field name MUST be 'files'
    ]
    resp = requests.post(api_url, headers=headers, data=data, files=files, timeout=60)

print("Status:", resp.status_code)
print("Text:", resp.text)
print("Status:", resp.status_code)
print("Text:", resp.text)

print("Status:", resp.status_code)
print("Text:", resp.text)

print("Status:", resp.status_code)
print("Text:", resp.text)

print("Status:", resp.status_code)
print("Text:", resp.text)

print("Status:", resp.status_code)
print("Text:", resp.text)

print("Status:", resp.status_code)
print("Text:", resp.text)
