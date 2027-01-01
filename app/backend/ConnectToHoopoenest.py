import os
import shutil
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support.ui import Select
from selenium.webdriver.support import expected_conditions as EC  # This is for explicit waits
from datetime import datetime, timezone  # time format for parameter[4-5]
from webdriver_manager.chrome import ChromeDriverManager  # This is to keep the chromedriver.exe file live update & install automatically 
import time  # for testing purposes
from .LogManager import log

# The browser is started on first use (see _ensure_driver), not at import time,
# so importing this module doesn't require Chrome or Hoopoenest to be running.
driver = None
wait = None


def _ensure_driver():
    global driver, wait
    if driver is not None:
        return

    # Set up Chrome options
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # If you want it to run without opening a browser window - ideally when not testing***

    # Specify the local path where the ChromeDriver will be stored
    local_driver_path = os.path.join(os.getcwd(), 'driverPATH')  # Modify this path as needed
    os.makedirs(local_driver_path, exist_ok=True)  # Create the driver folder if it doesn't exist

    # Use webdriver_manager to download the correct version of ChromeDriver
    chromedriver = ChromeDriverManager().install()

    # Move the downloaded chromedriver to your local driver folder
    driver_path = os.path.join(local_driver_path, 'chromedriver.exe')
    if not os.path.exists(driver_path):
        shutil.move(chromedriver, driver_path)

    # Initialize WebDriver with the locally saved chromedriver
    service = Service(driver_path)
    driver = webdriver.Chrome(service=service, options=chrome_options)

    # Open Hoopoenest command GUI URL
    driver.get("http://localhost:5000/commands")

    wait = WebDriverWait(driver, 10) # Max wait time of 10 seconds


"""
command structure (w explenation):
executecommand(
command - the name of the command to be sent (str),
parameters - a list holding spesific values called for each command: Int - a numeral value for stuff like duration, cool buttons (hadn't done this yet 8.10.24)
AllSats - a bool parameter to determine whether to select the checkbox "send to all satellites"
"""
def isparamindextype(index, expected_type, parameters): #returns the following in bool format: [if the index is valid and isn't NoneType, if the type is equal to expected_type]
        try:
            # Check if the type of value is the expected type
            if isinstance(parameters[index], type(None)):
                return False, False
            if isinstance(parameters[index], expected_type):
                return True, True  # Value exists and is of the expected type
            else:
                return True, False  # Value exists but is not of the expected type
        except IndexError:
            return False, False  # Index does not exist

def execute_command(command : str, parameters : list, AllSats : bool, Satellite : str):
    _ensure_driver()

    # choosing the satellite from the dropdown menu:
    dropdown = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".select-dropdown.dropdown-trigger")))
    dropdown.click()
    satellite_option = wait.until(EC.element_to_be_clickable((By.XPATH, f"//span[text()='{Satellite}']")))
    satellite_option.click()

    # clicks dynamically the command button by name inputted {command}:
    try:    click_command_button(command)
    except:
        print("the command " + str(command) + " was not found within hoopoenest")
        log("the command " + str(command) + " was not found within hoopoenest", "ERROR")

    # If AllSats is True, click the checkbox
    if AllSats:
        isForAllSats_checkbox = driver.find_element(By.NAME, "isForAllSats")
        driver.execute_script("arguments[0].click();", isForAllSats_checkbox)  # Force the click via JS

    n = 0 # this is responsible to let know where to put parameters[0] and parameters[1] without putting it in the wrong box due to parameters[4] and parameters[5] when isExactDate is False
    if isparamindextype(4, list, parameters)[0] and isparamindextype(4, list, parameters)[1]:  # if a list exists in parameters[4] 
        n+=3
        if isparamindextype(5, list, parameters)[0] and isparamindextype(5, list, parameters)[1]:
            n+=3
    if isparamindextype(6, list, parameters)[0] and isparamindextype(6, list, parameters)[1]:
        n+= len(parameters[6])

    # inputting accordingly parameters[0] and parameters[1] according to type (int/str)
    if isparamindextype(0, int, parameters)[0] and isparamindextype(0, int, parameters)[1]:  # int types
        number_inputs = wait.until(EC.presence_of_all_elements_located((By.XPATH, "//input[@type='number']")))
        number_inputs[0 + n].send_keys(parameters[0])
        
        if isparamindextype(1, int, parameters)[0]:  # Second number input (if available)
            number_inputs[1 + n].send_keys(parameters[1])
   
    elif isparamindextype(0, str, parameters)[1] and isparamindextype(1, str, parameters)[0]:  # str types
        text_inputs = wait.until(EC.presence_of_all_elements_located((By.XPATH, "//input[@type='text']")))
        text_inputs[0 + n].send_keys(parameters[0])
        
        if isparamindextype(1, str, parameters)[0]:
            text_inputs[1 + n].send_keys(parameters[1])

    # inputting accordingly parameters[2] and parameters[3] using the string values into dropdowns
    if isparamindextype(2, str, parameters)[0]:
        select_elements = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "select.browser-default")))
        select_dropdown_1 = Select(select_elements[0])  # First dropdown
        select_dropdown_1.select_by_visible_text(str(parameters[2]))

        if isparamindextype(3, str, parameters)[0]:
            select_dropdown_2 = Select(select_elements[1])  # Second dropdown
            select_dropdown_2.select_by_visible_text(str(parameters[3]))

    # inputting accordingly parameters[4] and parameters[5] using datetime (checks by length of date1/2 whether IsExactDate)
    if isparamindextype(4, list, parameters)[0] and isparamindextype(4, list, parameters)[1]:  # if a list exists in parameters[4]
        # without ExactDate (h,m,s):
        if len(parameters[4]) == 3:
            number_inputs = wait.until(EC.presence_of_all_elements_located((By.XPATH, "//input[@type='number']")))
            # Loop through both the index and the values of parameters[4]
            for index, value in enumerate(parameters[4]):
                if index < len(number_inputs):
                    number_inputs[index].send_keys(str(value))  # Input the corresponding number
            
            if isparamindextype(5, list, parameters)[0] and isparamindextype(5, list, parameters)[1]:  # if a list exists in parameters[5]
                if len(parameters[5]) == 3:
                    # Additional number inputs for the second set of time values
                    for index, value in enumerate(parameters[5]):
                        if index < len(number_inputs):
                            number_inputs[index + 3].send_keys(str(value))  # Input the corresponding number

        # isForAllSats_checkbox = driver.find_element(By.NAME, "isForAllSats")
        # driver.execute_script("arguments[0].click();", isForAllSats_checkbox)  # Force the click via JS

        # with ExactDate (dd,mm,yy,hh,mm,ss):
        
        elif len(parameters[4]) == 6:
            isExactDate_checkbox = driver.find_element(By.XPATH, "//input[@type='checkbox'][1]")
            driver.execute_script("arguments[0].click();", isExactDate_checkbox)  # Force the click via JS

            # Format the datetime correctly (forcing the year to always have 4 digits)
            formatted_date_1 = f"{parameters[4][0]:02d}-{parameters[4][1]:02d}-{str(parameters[4][2]).zfill(4)}"  # Ensure year is always 4 digits
            formatted_time_1 = f"{parameters[4][3]:02d}:{parameters[4][4]:02d}:{parameters[4][5]:02d}"
    
            datetime_input_1 = wait.until(EC.element_to_be_clickable((By.XPATH, "(//input[@type='datetime-local'])[1]")))
            datetime_input_1.clear()  # Clear the field first
    
            # Send the date and time parts separately
            datetime_input_1.send_keys(formatted_date_1)  # Send the date part (DD-MM-YYYY)
            datetime_input_1.send_keys(Keys.TAB)  # Switch to the time part
            datetime_input_1.send_keys(formatted_time_1)  # Send the time part (HH:MM:SS)

            # Repeat for second datetime input (if exists)
            if isparamindextype(5, list, parameters)[0] and isparamindextype(5, list, parameters)[1]:  # if a list exists in parameters[5]
                if len(parameters[5]) == 6:
                    isExactDate_checkbox1 = driver.find_element(By.XPATH, "//p[label/span[contains(text(),'Exact Date?')]][2]//input[@type='checkbox']")
                    driver.execute_script("arguments[0].click();", isExactDate_checkbox1)  # Force the click via JS

                    # Properly format the second datetime
                    formatted_date_2 = f"{parameters[5][0]:02d}-{parameters[5][1]:02d}-{str(parameters[5][2]).zfill(4)}"  # Ensure year is 4 digits
                    formatted_time_2 = f"{parameters[5][3]:02d}:{parameters[5][4]:02d}:{parameters[5][5]:02d}"

                    datetime_input_2 = wait.until(EC.element_to_be_clickable((By.XPATH, "(//input[@type='datetime-local'])[2]")))
                    datetime_input_2.clear()  # Clear the field first

                    # Send the date and time parts separately
                    datetime_input_2.send_keys(formatted_date_2)  # Send the date part (DD-MM-YYYY)
                    datetime_input_2.send_keys(Keys.TAB)  # Switch to the time part
                    datetime_input_2.send_keys(formatted_time_2)  # Send the time part (HH:MM:SS)

    # inputting accordingly parameters[6] using for, so as long as the list is, each int number will be put inside each corresponding input box:
    if isparamindextype(6, list, parameters)[0] and isparamindextype(6, list, parameters)[1]:
        number_inputs1 = wait.until(EC.presence_of_all_elements_located((By.XPATH, "//input[@type='number']")))
        # Loop through both the index and the values of parameters[6]
        for index, value in enumerate(parameters[6]):
            if index < len(number_inputs1):
                    if isparamindextype(index, int, parameters[6]):
                        number_inputs1[index].send_keys(str(value))  # Input the corresponding int from parameters[6] list
    

        time.sleep(60) # wait between commands
        




    # clicking the Send/Submit command and executes the command:
    submit_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".waves-effect.waves-blue.btn-flat")))
    submit_button.click()
   
    """
    add here the log submission back to the database of successful command***
    """
   
   # Send the Escape key to close the menu and return to original state (in order to act again)
    body_element = wait.until(EC.presence_of_element_located((By.TAG_NAME, 'body')))
    body_element.send_keys(Keys.ESCAPE) 


#this function is responsible for clicking the button by name and excluding main menu buttons (it's also future-proof for any command by name, regardless of lower/higher case)
def click_command_button(command_name):
    # Define the main menu buttons to exclude
    main_menu_buttons = ["Beacons", "Commands", "Telemetry", "Graphs", "Command History", "Auto Playlist"]

    # Convert the main menu button names into a string format for exclusion in XPath
    exclude_buttons = " and ".join([f"not(contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{button.lower()}'))" for button in main_menu_buttons])

    # Define the XPath that will match the correct command and exclude the main menu
    xpath = f"//a[@href='#edit-command-modal']//p[translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')='{command_name.lower()}' and {exclude_buttons}]"
    
    # Wait for the button to be clickable and then click it
    
    wait.until(EC.element_to_be_clickable((By.XPATH, xpath))).click()

    
# Execute commands here for testing: (Ideally will be activated from Command Manager)
"""
execute_command("ping", [], False, "tevel-14")
execute_command("set baud rate", [None, None, 9600], True, "T3TYB-Taybe")
execute_command("set idel state", [6969, None, "On"], True, "T6NZR-Nazareth")
execute_command("ANT set arm status", [None, None, "Side A", "arm"], True, "T2YRC-Yerucham")
execute_command("dump by days", [600, None, "Solar Panel", None, [29,12,9999,59,59,59], [10,3,2007,14,59,59]], True, "T1OFK-Ofakim")
execute_command("ADCS_SET_SGP4_ORBIT_PARAMS_ST", [None, None, None, None, [23,10,2024,0,40,23], None, [1,2,3,4,5,6,7,8]], False, "duchifat-3")
"""



def get_live_datetime_UTC():
    now_utc = datetime.now(timezone.utc)  # Get UTC time directly
    return [now_utc.day, now_utc.month, now_utc.year, now_utc.hour, now_utc.minute, now_utc.second]


"""
# Execute "Update Sat Time" with live UTC time
execute_command("Update Sat Time", [None, None, None, None, get_live_datetime_UTC()], False, "tevel-14")
execute_command("Update Sat Time", [None, None, None, None, get_live_datetime_UTC()], False, "tevel-19")
"""


#parameters = [Num1, Num2, Dropdown1, Dropdown2, date1, date2, NumList1]
# empty example: ( "ping", [None, None, None, None, None, None, None], False, "T1OFK-Ofakim")
#date = [hour, min, sec] or #date = [ dd, mm, yyyy, hh, mm, ss]


#full layout for transmitting command offical*: (DO NOT MODIFY) 
#execute_command(CommandName,[Num1, Num2, Dropdown1, Dropdown2, date1=[dd,mm,yy,hh,mm,ss]/[h,m,s], date2=[dd,mm,yy,hh,mm,ss]/[h,m,s], NumList1=[1,2,3,4,5,6...]], isAllSats, SatelliteName)

#an empty parameters list will look like this: [None, None, None....], and anything that will be filled, will be executed. (so can't faultly add extra parameters)

