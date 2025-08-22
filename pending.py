from selenium import webdriver
from selenium.webdriver.common.by import By
import time
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
 
def download_pending_eligibility_tsv():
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
 
    webdriverwait = WebDriverWait(driver, 30)
 
    # Navigate through menus
    menu1 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/a/span[1]")))
    menu1.click()
    time.sleep(1)
 
    menu2 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/ul/li[1]/a")))
    menu2.click()
    time.sleep(1)
 
    menu3 = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='ul_mainSidebarMenu']/li[2]/ul/li[1]/ul/li[2]/a")))
    menu3.click()
    time.sleep(5)
 
    # Select 'PENDING_ELIGIBILITY' from dropdown
    select_elem = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='search_table_wrapper']/div[2]/div/div[1]/div[3]/div/table/tfoot/tr/th[5]/select")))
    Select(select_elem).select_by_visible_text("PENDING_ELIGIBILITY")
    time.sleep(5)
 
    # Click download button
    download = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='btnExportTSV']")))
    download.click()
 
    # Click download link
    click_here = webdriverwait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='progress-bar-message']/a")))
    click_here.click()
    time.sleep(10)  # Wait for download to complete
 
    # Rename the downloaded TSV file
    downloaded_file = None
    for f in os.listdir(download_dir):
        if f.endswith(".tsv"):
            downloaded_file = f
            break
 
    if downloaded_file:
        src = os.path.join(download_dir, downloaded_file)
        dst = os.path.join(download_dir, "EClinics Pending Elg.tsv")
        os.rename(src, dst)
        print(f"Downloaded file saved as: {dst}")
    else:
        print("TSV file not found in download directory.")
 
    driver.quit()
 
# Run the function
download_pending_eligibility_tsv()
 
# Output path
print(r"H:\AR PRODUCTION REPORTS\Business Intelligence\ALL BOTS-NATH\AR\Client\OTG_862\OTG Eligibility with Eclinic\Old Excel")
 
 