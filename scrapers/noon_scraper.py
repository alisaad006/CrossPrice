#!/usr/bin/env python
# coding: utf-8

# In[1]:


from datetime import datetime
import time
import selenium 
import undetected_chromedriver as uc
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC


# In[2]:


options = uc.ChromeOptions()
options.add_argument("--lang=en-US")
options.add_experimental_option(
    "prefs",
    {
        "profile.default_content_setting_values.notifications": 2,
        "profile.managed_default_content_settings.popups": 2,
    },
)
driver = uc.Chrome(options=options)

try:
    driver.get("https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/apple/")
    
    elements = WebDriverWait(driver,15).until(EC.presence_of_all_elements_located((By.XPATH,"//div[@data-qa='plp-product-box']")))
    
    html_content = driver.page_source

    print(html_content)

    
except Exception as e:
    print("faild to open tha web page",e)


# In[3]:


from bs4 import BeautifulSoup
import pandas as pd

soup = BeautifulSoup(html_content,"html.parser")
print(soup.prettify())


# In[4]:


products = soup.find_all("div",{"data-qa":"plp-product-box"})
#for product in products:
#    print(product)

product_name = products[1].find("h2",{"data-qa":"plp-product-box-name"})

product_price = products[0].find("strong",{"class":"_amount_layq2_58"}).text.strip()
priceCurrency = products[0].find("span",{"class":"_currency_layq2_30"}).text.strip()
product_rate = products[0].find("div",{"class":"_textCtr_1r83y_16"}).text.strip()


print(product_rate)


# In[5]:


import re
from bs4 import BeautifulSoup


def get_product_info(product, driver):
    product_info = []

    scraped_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Title
    name_elem = product.find("h2", {"data-qa": "plp-product-box-name"})
    product_name = name_elem.text.strip() if name_elem else None

    # 2. Price
    price_elem = product.find("strong", {"class": "_amount_layq2_58"})
    product_price = price_elem.text.strip() if price_elem else None

    # 3. Currency
    curr_elem = product.find("span", {"class": "_currency_layq2_30"})
    priceCurrency = curr_elem.text.strip() if curr_elem else None

    # 4. Rate
    rate_elem = product.find("div", {"class": "_textCtr_1r83y_16"})
    product_rate = rate_elem.text.strip() if rate_elem else None

    # 5. Stock / Availability (من صفحة المنتج الداخلية)
    # 5. Extract Product URL & Stock
    product_URL = None
    stock_text = "Available"
    link_elem = product.find("a", class_=re.compile(r"_productBoxLink"))

    if link_elem and "href" in link_elem.attrs:
        product_URL = "https://www.noon.com" + link_elem["href"]

        # فتح صفحة المنتج
        driver.get(product_URL)
        product_soup = BeautifulSoup(driver.page_source, "html.parser")

        # جلب جميع العناصر التي تحتوي على nudgeText
        nudges = product_soup.find_all("div", class_=re.compile(r"nudgeText"))

        # البحث عن النص الخاص بالمخزون حصراً
        for nudge in nudges:
            text = nudge.text.strip()
            if any(keyword in text for keyword in ["left", "stock", "only", "units"]):
                stock_text = text
                break  # أول ما نلاقي جملة المخزون نوقف بحث
    # تجميع البيانات
    product_info.append(
        {
            "Title": product_name,
            "Price": product_price,
            "Currency": priceCurrency,
            "URL":product_URL,
            "Source":"https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/apple/",
            "Rate": product_rate,
            "Availability": stock_text,
            "Scraped at": scraped_time
        }
    )

    return product_info


# In[6]:


product_details = []
for i in range(len(products)):
    details_of_one_product = get_product_info(products[i],driver)
    product_details.extend(details_of_one_product)


# In[7]:


def To_DataFrame(Data):
    df = pd.DataFrame(Data)
    return df

To_DataFrame(product_details)