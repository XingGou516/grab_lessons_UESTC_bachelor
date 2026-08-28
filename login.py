#!/usr/bin/env python3
"""
Selenium script for navigating to UESTC graduate system from E-Portal.

This script logs into the E-Portal and navigates to the graduate system page.
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import os
import traceback
import sys


class CourseSelect:
    def __init__(self, username, password, headless=False, chromedriver_path=None, implicitly_wait=2, ignore_certificate_errors=False):
        self.username = username
        self.password = password
        self.headless = headless
        self.chromedriver_path = chromedriver_path
        self.implicitly_wait = implicitly_wait
        self.ignore_certificate_errors = ignore_certificate_errors
        self.driver = None

    def start_browser(self):
        opts = Options()
        if self.headless:
            opts.add_argument('--headless=new')
            opts.add_argument('--disable-gpu')
        opts.add_argument('--no-sandbox')
        opts.add_argument('--disable-dev-shm-usage')
        if self.ignore_certificate_errors:
            opts.add_argument('--ignore-certificate-errors')

        if self.chromedriver_path:
            svc = Service(self.chromedriver_path)
            self.driver = webdriver.Chrome(service=svc, options=opts)
        else:
            self.driver = webdriver.Chrome(options=opts)

        self.driver.implicitly_wait(self.implicitly_wait)

    def stop_browser(self):
        try:
            if self.driver:
                self.driver.quit()
        except Exception:
            pass

    def _first_visible(self, by, value):
        els = self.driver.find_elements(by, value)
        for e in els:
            try:
                if e.is_displayed():
                    return e
            except Exception:
                pass
        return None

    def _js_set_value(self, element, value):
        try:
            self.driver.execute_script(
                "arguments[0].focus();arguments[0].value=arguments[1];"
                "var ev=new Event('input',{bubbles:true});arguments[0].dispatchEvent(ev);"
                "var ev2=new Event('change',{bubbles:true});arguments[0].dispatchEvent(ev2);",
                element, value
            )
            return True
        except Exception:
            return False

    def login(self):
        """Login to E-Portal and authenticate."""
        # Navigate to E-Portal
        self.driver.get('https://eportal.uestc.edu.cn/new/index.html')
        print('Navigated to E-Portal.')
        # wait for document ready (short timeout)
        try:
            WebDriverWait(self.driver, 8).until(lambda d: d.execute_script("return document.readyState") == 'complete')
        except Exception:
            pass

        # Check if already logged in
        if self.is_logged_in():
            print('Already logged in.')
            return True

        # Click login button
        if not self.click_login_button():
            print('Failed to click login button.')
            return False

        # Perform auto-login
        if not self.auto_login():
            print('Auto-login failed.')
            return False

        return True

    def is_logged_in(self):
        """Check if user is logged in by looking for login button."""
        try:
            login_btn = self.driver.find_element(By.ID, 'ampLoginBtn')
            return False  # If login button is present, not logged in
        except Exception:
            return True  # If login button not found, assume logged in

    def click_login_button(self):
        """Click the login button to initiate login process."""
        try:
            # Wait for the page to fully load (wait for loading page to disappear)
            WebDriverWait(self.driver, 20).until(
                lambda d: d.execute_script("return document.querySelector('.amp-loading-page') === null || document.querySelector('.amp-loading-page').style.opacity === '0'")
            )
            print('Page loading completed.')

            # Wait for the login button to be present
            login_btn = WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.ID, 'ampLoginBtn'))
            )
            print('Login button found.')

            # Scroll to the element
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", login_btn)
            print('Scrolled to login button.')

            # Wait briefly for any UI transition; prefer waiting for computed visibility instead of blind sleep
            try:
                WebDriverWait(self.driver, 3).until(
                    lambda d: d.execute_script("var elem=arguments[0];var s=window.getComputedStyle(elem);return s&&s.display!=='none'&&s.visibility!=='hidden'&&elem.offsetHeight>0;", login_btn)
                )
            except Exception:
                pass

            # Check if element is visible using JavaScript
            is_visible = self.driver.execute_script("""
                var elem = arguments[0];
                var style = window.getComputedStyle(elem);
                return style.display !== 'none' && style.visibility !== 'hidden' && elem.offsetHeight > 0;
            """, login_btn)
            print(f'Login button visible: {is_visible}')

            if not is_visible:
                print('Login button is not visible, waiting...')
                WebDriverWait(self.driver, 10).until(
                    lambda d: d.execute_script("""
                        var elem = arguments[0];
                        var style = window.getComputedStyle(elem);
                        return style.display !== 'none' && style.visibility !== 'hidden' && elem.offsetHeight > 0;
                    """, login_btn)
                )
                print('Login button now visible.')

            # Try JavaScript click first
            try:
                self.driver.execute_script("arguments[0].click();", login_btn)
                print('Login button clicked successfully with JavaScript.')
                return True
            except Exception as js_e:
                print(f'JavaScript click failed: {js_e}')

            # Fallback to regular click
            try:
                login_btn.click()
                print('Login button clicked successfully with regular click.')
                return True
            except Exception as click_e:
                print(f'Regular click failed: {click_e}')
                return False

        except Exception as e:
            print(f'Failed to find or wait for login button: {e}')
            # Save screenshot and page source for debugging
            try:
                self.driver.save_screenshot('debug_login_page.png')
                with open('debug_login_page_source.html', 'w', encoding='utf-8') as f:
                    f.write(self.driver.page_source)
                print('Screenshot and page source saved for debugging.')
            except Exception:
                pass
            return False

    def auto_login(self):
        """Auto-login using username and password."""
        if not self.username or not self.password:
            print('Username or password not provided.')
            return False

        try:
            # Wait for login page to load
            WebDriverWait(self.driver, 15).until(
                lambda d: 'authserver' in d.current_url.lower()
            )
            print('Login page loaded.')

            # Ensure account-login tab is selected
            try:
                a = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.ID, 'userNameLogin_a'))
                )
                if a.is_displayed():
                    try:
                        a.click()
                    except Exception:
                        self.driver.execute_script("if(typeof showTabHeadAndDiv==='function'){showTabHeadAndDiv('userNameLogin',1);}")
            except Exception:
                pass

            # Locate username/password fields
            username_el = None
            password_el = None
            end_time = time.time() + 10
            while time.time() < end_time and (username_el is None or password_el is None):
                if username_el is None:
                    username_el = self._first_visible(By.ID, 'username')
                if password_el is None:
                    password_el = self._first_visible(By.ID, 'password')
                if username_el and password_el:
                    break
                time.sleep(0.3)
            if not (username_el and password_el):
                raise RuntimeError('Visible username/password inputs not found')

            # Fill credentials
            for el, val, label in (
                (username_el, self.username, 'username'),
                (password_el, self.password, 'password'),
            ):
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                except Exception:
                    pass
                filled = False
                try:
                    el.clear()
                except Exception:
                    pass
                try:
                    el.send_keys(val)
                    filled = True
                except Exception as se:
                    if self._js_set_value(el, val):
                        filled = True
                    else:
                        print(f'[WARN] send_keys failed for {label}: {se}')
                if not filled:
                    raise RuntimeError(f'Unable to set {label} field')

            # Verify password
            verify_attempts = 0
            while verify_attempts < 5:
                pw_val = password_el.get_attribute('value') or ''
                if pw_val.strip():
                    break
                verify_attempts += 1
                print(f'[INFO] Password field empty after attempt {verify_attempts}, retrying fill...')
                try:
                    password_el.clear()
                except Exception:
                    pass
                try:
                    password_el.send_keys(self.password)
                except Exception:
                    self._js_set_value(password_el, self.password)
                time.sleep(0.4)
            else:
                print('[ERROR] Unable to fill password field.')
                return False

            # Check for captcha
            try:
                captcha = self.driver.find_element(By.ID, 'captchaDiv')
                visible = self.driver.execute_script(
                    "return (function(el){if(!el) return false; var s=window.getComputedStyle(el); return s && s.display !== 'none' && s.visibility !== 'hidden' && el.offsetHeight>0;})(arguments[0]);",
                    captcha)
                if visible:
                    print('[INFO] Captcha detected. Please solve it manually.')
                    input('> Press Enter after solving captcha...')
            except Exception:
                pass

            # Click login button
            try:
                submit = self.driver.find_element(By.ID, 'login_submit')
                self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", submit)
                WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.ID, 'login_submit')))
                try:
                    submit.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", submit)
            except Exception:
                try:
                    self.driver.execute_script("if(typeof startLogin === 'function'){startLogin(document.getElementById('login_submit'));}")
                except Exception:
                    pass

            # Wait for redirect
            try:
                WebDriverWait(self.driver, 15).until(lambda d: 'authserver' not in d.current_url)
                print('Login successful.')
                return True
            except Exception:
                print('Login did not redirect within timeout.')
                return False

        except Exception as e:
            print(f'Auto-login error: {e}')
            return False

    def goto_wsxk(self):
        """Navigate to the course selection page by clicking the graduate system link and then the further link."""
        # Click the link to graduate system from E-Portal
        link = WebDriverWait(self.driver, 15).until(
            EC.element_to_be_clickable((By.XPATH, '//*[@id="widget-hot-01"]/div[1]/widget-app-item[1]/div/div/div[2]/div[1]'))
        )
        link.click()
        print('Clicked graduate system link.')

        # Wait for the new window and switch to it
        WebDriverWait(self.driver, 10).until(lambda d: len(d.window_handles) > 1)
        self.driver.switch_to.window(self.driver.window_handles[-1])
        print('Switched to new window:', self.driver.current_url)

        # Locate the course selection link (prefer href, fallback to text-based XPath)
        try:
            target = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a[href='/pyxx/pygl/pyjhxk/wsxk']"))
            )
        except Exception:
            target = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//a[.//div[contains(text(), '网上选课')]]"))
            )

        # Ensure target is in view, then try to click (selenium -> JS fallback)
        try:
            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target)
        except Exception:
            pass

        try:
            target.click()
            print('Clicked course selection via selenium click().')
        except Exception:
            # JS click fallback
            self.driver.execute_script("arguments[0].click();", target)
            print('Clicked course selection via JS click().')

        # Wait for navigation to complete
        WebDriverWait(self.driver, 15).until(lambda d: 'wsxk' in d.current_url)
        print('Navigation complete, current_url=', self.driver.current_url)

    def grab_loop(self, target_xpath, target_text, interval=1):
        """Repeatedly attempt to click the target element."""
        print(f'Starting grab loop for {target_text} with interval {interval}s.')
        while True:
            try:
                # Find elements matching the XPath
                elements = self.driver.find_elements(By.XPATH, target_xpath)
                for el in elements:
                    if el.text.strip() == target_text:
                        try:
                            el.click()
                            print(f'Successfully clicked on {target_text}')
                            time.sleep(interval)
                            break
                        except Exception as e:
                            print(f'Failed to click: {e}')
                            time.sleep(interval)
                else:
                    print(f'No element with text {target_text} found.')
                    time.sleep(interval)
            except Exception as e:
                print(f'Error in grab loop: {e}')
                time.sleep(interval)

    # --- New generic auto selection loop ---
    def auto_select_courses(self, interval=1.0, max_loops=None, stop_after_success=False):
        """
        自动轮询 iframe 内的“选课”按钮并点击。

        Behavior:
          - Ensures we are on a URL containing 'wsxk'.
          - Switches into iframe id 'allSubjectIframe'.
          - Finds any visible, enabled element (a/button/input) whose text/value contains '选课'.
          - Clicks it, then handles possible alert / bootbox / dialog popups (时间冲突 / 成功 / 提示 等) by自动确认.
          - Continues until KeyboardInterrupt, or max_loops reached, or stop_after_success satisfied.

        Parameters:
          interval (float): sleep seconds between polling cycles.
          max_loops (int|None): optional cap on cycles.
          stop_after_success (bool): stop when a dialog indicating success appears.
        """
        loop = 0
        success_keywords = ('成功', '已选', '完成')
        conflict_keywords = ('冲突', '时间冲突')

        def _accept_alert_if_any():
            try:
                alert = WebDriverWait(self.driver, 0.8).until(EC.alert_is_present())
                txt = alert.text
                print(f'[Alert] {txt}')
                alert.accept()
                return True, txt
            except Exception:
                return False, ''

        def _handle_bootbox_or_dialog():
            handled = False
            text_hit = ''
            try:
                # bootbox modals usually have .bootbox, also generic .modal
                modals = self.driver.find_elements(By.CSS_SELECTOR, '.bootbox, .modal')
                for m in modals:
                    try:
                        if not m.is_displayed():
                            continue
                        txt = m.text.strip()
                    except Exception:
                        continue
                    if not txt:
                        continue
                    # Heuristic: only auto-confirm if contains key Chinese words
                    if any(k in txt for k in conflict_keywords + success_keywords + ('提示', '确认', '是否')):
                        # find confirm button
                        btns = m.find_elements(By.CSS_SELECTOR, 'button')
                        target_btn = None
                        for b in btns:
                            btxt = (b.text or '').strip()
                            if any(k in btxt for k in ('确定', '确认', '是', 'Yes', 'OK')):
                                target_btn = b
                                break
                        if target_btn is None and btns:
                            target_btn = btns[0]
                        if target_btn:
                            try:
                                target_btn.click()
                                print(f'[Dialog] Auto-click confirm. Text snippet: {txt[:40]}')
                                handled = True
                                text_hit = txt
                                break
                            except Exception as ce:
                                print(f'[Dialog] Click failed: {ce}')
            except Exception as e:
                print(f'[Dialog] Handling error: {e}')
            return handled, text_hit

        print(f'[AUTO] 开始自动轮询选课 (interval={interval}s). Ctrl+C 结束。')
        while True:
            if max_loops is not None and loop >= max_loops:
                print('[AUTO] 达到 max_loops，结束。')
                break
            loop += 1
            try:
                # Ensure on selection page
                if 'wsxk' not in self.driver.current_url:
                    print('[AUTO] 不在选课页面，尝试跳转...')
                    try:
                        self.goto_wsxk()
                    except Exception as ge:
                        print(f'[AUTO] 跳转失败: {ge}')
                        time.sleep(interval)
                        continue

                # Always start from top document for frame + potential dialogs
                self.driver.switch_to.default_content()

                # Handle any pending alert/dialog from previous iteration first
                alert_ok, alert_txt = _accept_alert_if_any()
                if alert_ok and stop_after_success and any(k in alert_txt for k in success_keywords):
                    print('[AUTO] 成功提示 (alert) 后退出。')
                    break
                dialog_ok, dialog_txt = _handle_bootbox_or_dialog()
                if dialog_ok and stop_after_success and any(k in dialog_txt for k in success_keywords):
                    print('[AUTO] 成功提示 (dialog) 后退出。')
                    break

                # Enter iframe
                try:
                    WebDriverWait(self.driver, 5).until(EC.frame_to_be_available_and_switch_to_it((By.ID, 'allSubjectIframe')))
                except Exception as fe:
                    print(f'[AUTO] 找不到 iframe allSubjectIframe: {fe}')
                    time.sleep(interval)
                    continue

                # Locate selectable buttons
                candidates = self.driver.find_elements(By.XPATH, "//*[self::a or self::button or self::input][contains(normalize-space(.), '选课') or @value='选课']")
                clicked = False
                for c in candidates:
                    try:
                        txt = (c.text or c.get_attribute('value') or '').strip()
                        cls = c.get_attribute('class') or ''
                        if not txt or '选课' not in txt:
                            continue
                        if 'disabled' in cls:
                            continue
                        if not c.is_displayed():
                            continue
                        # Scroll and click
                        try:
                            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", c)
                        except Exception:
                            pass
                        try:
                            c.click()
                        except Exception:
                            self.driver.execute_script('arguments[0].click();', c)
                        print(f'[AUTO] 点击按钮: {txt}')
                        clicked = True
                        # After click, switch out to handle dialogs
                        self.driver.switch_to.default_content()
                        # Wait briefly for potential popup
                        time.sleep(0.4)
                        a_ok, a_txt = _accept_alert_if_any()
                        if not a_ok:
                            d_ok, d_txt = _handle_bootbox_or_dialog()
                            if d_ok and stop_after_success and any(k in d_txt for k in success_keywords):
                                print('[AUTO] 成功后退出。')
                                return
                        else:
                            if stop_after_success and any(k in a_txt for k in success_keywords):
                                print('[AUTO] 成功后退出。')
                                return
                        # Only click one per loop
                        break
                    except Exception as ce:
                        print(f'[AUTO] 点击异常: {ce}')

                if not clicked:
                    # Optionally refresh iframe every few loops
                    if loop % 15 == 0:
                        try:
                            self.driver.switch_to.default_content()
                            self.driver.execute_script("var f=document.getElementById('allSubjectIframe'); if(f) f.contentWindow.location.reload();")
                            print('[AUTO] 定期刷新 iframe.')
                        except Exception as re:
                            print(f'[AUTO] 刷新失败: {re}')
                time.sleep(interval)
            except KeyboardInterrupt:
                print('\n[AUTO] 用户中断，退出。')
                break
            except Exception as e:
                print(f'[AUTO] 循环错误: {e}')
                try:
                    self.driver.switch_to.default_content()
                except Exception:
                    pass
                time.sleep(max(1.0, interval))