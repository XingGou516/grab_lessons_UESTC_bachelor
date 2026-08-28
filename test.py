from selenium import webdriver
import time
def main():
    a = webdriver.Chrome()
    a.get('https://www.baidu.com')
    time.sleep(10)
    a.quit()
main()