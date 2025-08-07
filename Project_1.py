import requests

api_url = "http://10.200.80.242:8013/send-email/"

headers = {
    # "Content-Type": "application/json",
    "X-API-KEY": "nathmds"  # replace with your actual API key
}

# Required JSON body
data = {
    "to": "recipient@example.com",
    "subject": "Test Email",
    "body": "This is a test email sent via API."
}

files = {
    "attachments": open(r"C:\Users\ppasoriya\Documents\2020-Scrum-Guide-US.pdf", "rb")  # Replace with your file path
}

response = requests.post(api_url, headers=headers, data=data, files=files)

print("Status Code:", response.status_code)
try:
    print("Response JSON:", response.json())
except Exception:
    print("Raw Response:", response.text)