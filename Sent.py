from selenium import webdriver
from selenium.webdriver.common.by import By
import time
import os, time
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
from selenium.webdriver.support.ui import Select

options = Options()
options.add_argument("--ignore-certificate-errors")

# Set download directory
download_dir = r"H:\AR PRODUCTION REPORTS\Business Intelligence\Python Automation\Prince Dubey\New folder (2)"
prefs = {
    "download.default_directory": download_dir,
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True
}
options.add_experimental_option("prefs", prefs)
driver = webdriver.Chrome(options=options)
driver.maximize_window()

driver.get("https://gxlims.otogenetics.com/auth/login")

# Wait for the login page to load
WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.NAME, "username")))

# Handle SSL warning if it appears
try:
    advanced_button = driver.find_element(By.ID, "details-button")
    advanced_button.click()
    time.sleep(1)
    proceed_link = driver.find_element(By.ID, "proceed-link")
    proceed_link.click()
    time.sleep(2)
except Exception as e:
    print("No SSL warning page detected or elements not found.")

# Enter login credentials
driver.find_element(By.NAME, "username").send_keys("business.intelligence")
driver.find_element(By.NAME, "password").send_keys("America@2026")
driver.find_element(By.XPATH, "//button[@type='submit']").click()

webdriverwait = WebDriverWait(driver, 250)

# Navigate through menus
menu1 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/a/span[1]")))
menu1.click()
time.sleep(1)

menu2 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/ul/li[1]/a")))
menu2.click()
time.sleep(5)

# menu3 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/ul/li[1]/ul/li[2]/a")))
# menu3.click()
# time.sleep(5)

sent_link = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//a[@href='/insurance/search/sent_charges']")))
sent_link.click()
time.sleep(20)
# Enter start and end dates
start_date = "2024-07-01"
end_date = "2024-08-07"

start_date_field = webdriverwait.until(EC.presence_of_element_located((By.ID, "startDate")))
start_date_field.clear()
start_date_field.send_keys(start_date)

end_date_field = webdriverwait.until(EC.presence_of_element_located((By.ID, "endDate")))
end_date_field.clear()
end_date_field.send_keys(end_date)
time.sleep(5)


# Click the "Export Current Entries to TSV" button
export_button = webdriverwait.until(
    EC.element_to_be_clickable((By.ID, "btnExportTSV"))
)
export_button.click()

# Wait for the "click here to download" link to appear
download_link = webdriverwait.until(
    EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'click here to download')]"))
)

# Click it
download_link.click()

print("Clicked the download link.")


# Rename the downloaded TSV file
downloaded_file = None
for f in os.listdir(download_dir):
    if f.endswith(".tsv"):
        downloaded_file = f
        break

if downloaded_file:
    src = os.path.join(download_dir, downloaded_file)
    dst = os.path.join(download_dir, "EClinics Sent Elg.tsv")
    os.rename(src, dst)
    print(f"Downloaded file saved as: {dst}")
else:
    print("TSV file not found in download directory.")
time.sleep(50)
driver.quit()



# # Scroll Down
# driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")

# # Click the "Export Current Entries to Tab Separated Values" button
# export_button = webdriverwait.until(EC.element_to_be_clickable((By.ID, "btnExportTSV")))
# export_button.click()

# # Wait until any .tsv file appears in the download directory
# download_complete = False
# timeout = time.time() + 60  # 60 seconds timeout
# while time.time() < timeout:
#     if any(filename.endswith(".tsv") for filename in os.listdir(download_dir)):
#         download_complete = True
#         break
#     time.sleep(1)

# if download_complete:
#     print("✅ TSV file downloaded successfully.")
# else:
#     print("⚠️ TSV file download did not complete in time.")
