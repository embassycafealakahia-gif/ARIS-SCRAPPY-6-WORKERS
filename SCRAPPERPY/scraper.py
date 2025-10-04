import os
import time
import shutil
import pandas as pd
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup

def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    
    chromium_path = shutil.which('chromium-browser') or shutil.which('chromium')
    if chromium_path:
        chrome_options.binary_location = chromium_path
    
    driver = webdriver.Chrome(options=chrome_options)
    return driver

def extract_contact_info(soup):
    phone_number = "Not Found"
    email_address = "Not Found"
    surname = "Not Found"
    other_names = "Not Found"
    sex = "Not Found"
    
    phone_input = soup.find('input', {'name': 'phone'}) or soup.find('input', {'id': 'phone'})
    if phone_input and phone_input.get('value'):
        phone_number = phone_input.get('value').strip()
    
    email_input = soup.find('input', {'name': 'email'}) or soup.find('input', {'id': 'email'})
    if email_input and email_input.get('value'):
        email_address = email_input.get('value').strip()
    
    surname_input = soup.find('input', {'name': 'surname'}) or soup.find('input', {'id': 'surname'})
    if surname_input and surname_input.get('value'):
        surname = surname_input.get('value').strip()
    
    other_names_input = soup.find('input', {'name': 'otherName'}) or soup.find('input', {'id': 'otherName'})
    if other_names_input and other_names_input.get('value'):
        other_names = other_names_input.get('value').strip()
    
    sex_select = soup.find('select', {'name': 'sex'}) or soup.find('select', {'id': 'sex'})
    if sex_select:
        selected_option = sex_select.find('option', selected=True) or sex_select.find('option')
        if selected_option and selected_option.get('value'):
            sex = selected_option.get('value').strip()
    
    return surname, other_names, sex, phone_number, email_address

def try_scrape_url(driver, url, reg_number):
    try:
        driver.get(url)
        time.sleep(1)
        
        input_field = None
        input_names = ["RegNo", "searchData"]
        
        for field_name in input_names:
            try:
                input_field = WebDriverWait(driver, 3).until(
                    EC.presence_of_element_located((By.NAME, field_name))
                )
                break
            except:
                continue
        
        if not input_field:
            raise Exception("Could not find registration number input field")
        
        input_field.clear()
        input_field.send_keys(reg_number)
        
        submit_button = None
        button_selectors = [
            (By.XPATH, "//button[contains(text(), 'Submit')]"),
            (By.XPATH, "//button[@type='submit']"),
            (By.XPATH, "//button[contains(@class, 'btn')]"),
            (By.CSS_SELECTOR, "button.btn-primary"),
            (By.XPATH, "//button"),
        ]
        
        for by_type, selector in button_selectors:
            try:
                submit_button = driver.find_element(by_type, selector)
                submit_button.click()
                break
            except:
                continue
        
        if not submit_button:
            raise Exception("Could not find submit button")
        
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CLASS_NAME, "pageData"))
        )
        
        time.sleep(1)
        
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        surname, other_names, sex, phone_number, email_address = extract_contact_info(soup)
        
        return surname, other_names, sex, phone_number, email_address
        
    except Exception as e:
        return "Not Found", "Not Found", "Not Found", "Not Found", "Not Found"

def scrape_student_info_with_driver(driver, reg_number):
    urls = [
        "https://aris.uniport.edu.ng/admissionregistration",
        "https://aris.uniport.edu.ng/onlinepayment",
        "https://aris.uniport.edu.ng/admissionacceptance"
    ]
    
    surname = "Not Found"
    other_names = "Not Found"
    sex = "Not Found"
    phone_number = "Not Found"
    email_address = "Not Found"
    
    for url in urls:
        sname, onames, sx, phone, email = try_scrape_url(driver, url, reg_number)
        
        if phone != "Not Found" or email != "Not Found" or sname != "Not Found" or onames != "Not Found" or sx != "Not Found":
            surname = sname
            other_names = onames
            sex = sx
            phone_number = phone
            email_address = email
            break
    
    return {
        'reg_number': reg_number,
        'surname': surname,
        'other_names': other_names,
        'sex': sex,
        'phone_number': phone_number,
        'email_address': email_address
    }

def worker_scrape(reg_number):
    driver = None
    try:
        driver = setup_driver()
        result = scrape_student_info_with_driver(driver, reg_number)
        return result
    except Exception as e:
        return {
            'reg_number': reg_number,
            'surname': 'Error',
            'other_names': 'Error',
            'sex': 'Error',
            'phone_number': 'Error',
            'email_address': 'Error'
        }
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass

def main():
    os.makedirs('output', exist_ok=True)
    
    if not os.path.exists('reg_numbers.txt'):
        print("Creating sample reg_numbers.txt file...")
        with open('reg_numbers.txt', 'w') as f:
            f.write("# Add registration numbers, one per line\n")
            f.write("# Example:\n")
            f.write("# 2023001\n")
            f.write("# 2023002\n")
        print("Please add registration numbers to reg_numbers.txt and run the script again.")
        return
    
    with open('reg_numbers.txt', 'r') as f:
        reg_numbers = [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]
    
    if not reg_numbers:
        print("No registration numbers found in reg_numbers.txt")
        return
    
    num_workers = 6
    output_file = 'output/student_contacts.csv'
    
    with open(output_file, 'w') as f:
        f.write('reg_number,surname,other_names,sex,phone_number,email_address\n')
    
    start_time = datetime.now()
    print(f"\n{'='*60}")
    print(f"PARALLEL SCRAPING STARTED (AUTO-SAVE MODE)")
    print(f"Start Time: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total Records: {len(reg_numbers)}")
    print(f"Parallel Agents: {num_workers}")
    print(f"Output File: {output_file}")
    print(f"{'='*60}\n")
    print(f"💾 Results are being saved automatically as each agent completes!\n")
    
    results = []
    completed = 0
    
    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        future_to_reg = {executor.submit(worker_scrape, reg_num): reg_num for reg_num in reg_numbers}
        
        for future in as_completed(future_to_reg):
            reg_num = future_to_reg[future]
            completed += 1
            
            elapsed = (datetime.now() - start_time).total_seconds()
            avg_time = elapsed / completed if completed > 0 else 0
            remaining = avg_time * (len(reg_numbers) - completed)
            
            try:
                result = future.result()
                results.append(result)
                
                with open(output_file, 'a') as f:
                    f.write(f"{result['reg_number']},{result['surname']},{result['other_names']},{result['sex']},{result['phone_number']},{result['email_address']}\n")
                
                status = "✓" if result['phone_number'] != 'Not Found' and result['phone_number'] != 'Error' else "✗"
                print(f"{status} [{completed}/{len(reg_numbers)}] {reg_num} | Saved! | Elapsed: {int(elapsed)}s | ETA: {int(remaining)}s")
            except Exception as e:
                error_result = {
                    'reg_number': reg_num,
                    'surname': 'Error',
                    'other_names': 'Error',
                    'sex': 'Error',
                    'phone_number': 'Error',
                    'email_address': 'Error'
                }
                results.append(error_result)
                
                with open(output_file, 'a') as f:
                    f.write(f"{reg_num},Error,Error,Error,Error,Error\n")
                
                print(f"✗ [{completed}/{len(reg_numbers)}] {reg_num} | Error | Elapsed: {int(elapsed)}s | ETA: {int(remaining)}s")
    
    end_time = datetime.now()
    total_time = end_time - start_time
    
    successful = len([r for r in results if r['phone_number'] != 'Not Found' and r['phone_number'] != 'Error'])
    
    print(f"\n{'='*60}")
    print(f"SCRAPING COMPLETED!")
    print(f"{'='*60}")
    print(f"Start Time:    {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"End Time:      {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total Time:    {str(total_time).split('.')[0]}")
    print(f"Records:       {len(reg_numbers)}")
    print(f"Success Rate:  {successful}/{len(reg_numbers)}")
    print(f"Agents Used:   {num_workers}")
    print(f"Output File:   {output_file}")
    print(f"{'='*60}\n")
    
    try:
        df = pd.read_csv(output_file)
        print(f"Summary:")
        print(df.to_string(index=False))
    except:
        print("Could not read final CSV file")

if __name__ == "__main__":
    main()
