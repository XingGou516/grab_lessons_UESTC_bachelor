#!/usr/bin/env python3
"""
Runner that imports CourseSelect from login.py and performs login.
Usage examples:
  python main.py --username USER --password PASS --headless
  or set env UESTC_USER / UESTC_PASS and run: python main.py --headless
"""

import argparse
import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from login import CourseSelect

# Configuration: set your credentials here so main.py can be run non-interactively

# Comma-separated default exclude list (managed in code like USERNAME/PASSWORD)
EXCLUDE_COURSES = ''  # e.g., '2000025001,123456'

USERNAME = ''  # Replace with your username
PASSWORD = ''  # Replace with your password



def run_login(username, password, headless=False, chromedriver=None, ignore_cert=False):
    """Start browser and attempt login. Returns (CourseSelect instance, success_bool)."""
    cs = CourseSelect(username=username, password=password, headless=headless,
                      chromedriver_path=chromedriver, ignore_certificate_errors=ignore_cert)
    cs.start_browser()
    try:
        ok = cs.login()
        return cs, ok
    except Exception as e:
        print(f'Error during login: {e}')
        return cs, False

# Tuning constants for responsiveness
CLICK_ALERT_WAIT = 0.35        # max seconds to wait for alert after click
IFRAME_RETRY_SLEEP = 0.2       # sleep when iframe switching fails
ERROR_BACKOFF_BASE = 0.5       # base backoff on errors (exponential)
RELOCATE_RETRIES = 2           # attempts to relocate a stale element
RELOCATE_SLEEP = 0.12          # sleep between relocate attempts


def auto_select_courses(driver, refresh_interval=15.0, stop_after_success=False, exclude_course_ids=None):
    """在当前已打开的选课页面内自动轮询点击“选课”按钮。

    不依赖对 login.py 的修改，只使用 driver。

    Parameters:
        driver (WebDriver): selenium driver 已在选课主页面 (含 iframe allSubjectIframe)
        refresh_interval (float): iframe 定期刷新间隔（秒），默认 15.0
        # Note: This function runs indefinitely until manually interrupted (Ctrl+C).
        stop_after_success (bool): 成功提示后停止
    """
    success_keywords = ('成功', '已选', '完成')
    conflict_keywords = ('冲突', '时间冲突')

    def _accept_alert_if_any():
        try:
            alert = WebDriverWait(driver, CLICK_ALERT_WAIT).until(EC.alert_is_present())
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
            modals = driver.find_elements(By.CSS_SELECTOR, '.bootbox, .modal')
            for m in modals:
                try:
                    if not m.is_displayed():
                        continue
                    txt = m.text.strip()
                except Exception:
                    continue
                if not txt:
                    continue
                if any(k in txt for k in conflict_keywords + success_keywords + ('提示', '确认', '是否')):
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
                            print(f'[Dialog] Auto-confirm: {txt[:40]}')
                            handled = True
                            text_hit = txt
                            break
                        except Exception as ce:
                            print(f'[Dialog] Click failed: {ce}')
        except Exception as e:
            print(f'[Dialog] Handling error: {e}')
        return handled, text_hit

    # normalize exclude list to a set of strings
    exclude_set = set()
    if exclude_course_ids:
        # allow a comma-separated string or an iterable
        if isinstance(exclude_course_ids, str):
            parts = [p.strip() for p in exclude_course_ids.split(',') if p.strip()]
        else:
            parts = [str(p).strip() for p in exclude_course_ids if p]
        exclude_set = set(parts)

    # Use time-based iframe refresh; polling runs continuously until user interrupts.
    last_refresh_time = time.time()
    iframe_refresh = max(float(refresh_interval), 1.0)
    print(f'[AUTO] 开始自动轮询 (iframe_refresh={iframe_refresh}s) ...')
    try:
        while True:
            try:
                # 回到顶层处理弹窗
                driver.switch_to.default_content()
                alert_ok, alert_txt = _accept_alert_if_any()
                if alert_ok and stop_after_success and any(k in alert_txt for k in success_keywords):
                    print('[AUTO] 成功提示 (alert) 后退出。')
                    break
                dialog_ok, dialog_txt = _handle_bootbox_or_dialog()
                if dialog_ok and stop_after_success and any(k in dialog_txt for k in success_keywords):
                    print('[AUTO] 成功提示 (dialog) 后退出。')
                    break

                # Assume page defaults to 可选课程; ensure iframe src points to available courses and switch in
                try:
                    driver.switch_to.default_content()
                    try:
                        driver.execute_script("var f=document.getElementById('allSubjectIframe'); if(f && (!f.src || f.src.indexOf('dxkc')===-1)){ f.src='/pyxx/pygl/pyjhxk/dxkc'; }")
                    except Exception:
                        pass
                    WebDriverWait(driver, 5).until(EC.frame_to_be_available_and_switch_to_it((By.ID, 'allSubjectIframe')))
                except Exception as fe:
                    print(f'[AUTO] 切入可选课程 iframe 失败: {fe}')
                    time.sleep(0.5)
                    continue

                # Prefer elements that explicitly mean "选课" and avoid matching labels like "已退选课程列表"
                # Try primary (more specific) XPath first.
                candidates = driver.find_elements(By.XPATH,
                    "//*[self::a or self::button or self::input][(contains(normalize-space(.), '选课') or @value='选课')"
                    " and not(contains(normalize-space(.), '已退选')) and not(contains(normalize-space(.), '已选'))"
                    " and not(contains(normalize-space(.), '退选')) and not(contains(normalize-space(.), '列表'))]")
                used_primary_xpath = True
                if not candidates:
                    # Fallback: more permissive XPath when primary finds nothing.
                    used_primary_xpath = False
                    candidates = driver.find_elements(By.XPATH,
                        "//*[self::a or self::button or self::input][normalize-space(.)='选课' or @value='选课']")

                # Debug: show what candidate texts we found
                try:
                    texts = [ (c.tag_name, (c.text or c.get_attribute('value') or '').strip()) for c in candidates[:8] ]
                    if texts:
                        print(f'[AUTO] 候选元素样例: {texts}')
                        # Log concisely when the primary XPath (the first selector) produced results
                        if used_primary_xpath:
                            print('[AUTO] 匹配方式: primary XPath (首选)')
                except Exception:
                    pass
                # Build a one-shot list of candidate items with metadata, then filter exclude_set
                items = []
                for c in candidates:
                    try:
                        txt = (c.text or c.get_attribute('value') or '').strip()
                        onclick = c.get_attribute('onclick') or ''
                        course_id = None
                        # try extract id from onclick first
                        try:
                            import re
                            m = re.search(r"['\"](\d{6,})['\"]", onclick)
                            if m:
                                course_id = m.group(1)
                        except Exception:
                            course_id = None
                        # fallback: parse ancestor tr text
                        if not course_id:
                            try:
                                tr = c.find_element(By.XPATH, './ancestor::tr')
                                trtxt = (tr.text or '').strip().replace('\n', ' | ')
                                try:
                                    import re
                                    m = re.search(r"\b\d{6,}\b", trtxt)
                                    if m:
                                        course_id = m.group(0)
                                except Exception:
                                    course_id = None
                            except Exception:
                                trtxt = ''
                        items.append({'elem': c, 'onclick': onclick, 'course_id': course_id, 'text': txt})
                    except Exception:
                        continue

                # filter excluded ids up-front
                filtered = []
                excluded_ids = []
                for it in items:
                    if it['course_id'] and it['course_id'] in exclude_set:
                        excluded_ids.append(it['course_id'])
                    else:
                        filtered.append(it)

                if items:
                    print(f"[AUTO] 本轮候选: {len(items)} 个，已过滤 exclude: {len(excluded_ids)} 个{(' ids: ' + ','.join(excluded_ids)) if excluded_ids else ''}")

                clicked = False
                attempted = set()
                for it in filtered:
                    try:
                        c = it['elem']
                        txt = it['text']
                        # skip if already attempted in this round (safety)
                        if it['course_id'] and it['course_id'] in attempted:
                            continue
                        # basic visibility/class checks
                        try:
                            cls = c.get_attribute('class') or ''
                            if 'disabled' in cls:
                                continue
                            if not c.is_displayed():
                                continue
                        except Exception:
                            # element may be stale; attempt relocation
                            pass

                        # ensure element is in view
                        try:
                            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", c)
                        except Exception:
                            pass

                        # debug info
                        try:
                            eid = c.get_attribute('id') or ''
                            href = c.get_attribute('href') or ''
                            onclick = it['onclick'] or ''
                            print(f"[AUTO][DEBUG] 尝试元素: tag={c.tag_name} id='{eid}' onclick='{onclick}' text='{txt[:40]}'")
                        except Exception:
                            pass

                        # attempt click, with relocation fallback on stale/no-such
                        clicked_this = False
                        # try clicking; if it fails, attempt a bounded relocation retry loop
                        clicked_this = False
                        try:
                            try:
                                c.click()
                            except Exception:
                                driver.execute_script('arguments[0].click();', c)
                            clicked_this = True
                        except Exception as eclick:
                            relocated = None
                            cid = it.get('course_id')
                            frag = (it.get('onclick') or '')[:40]
                            # bounded retries to relocate stale/no-such elements
                            for rtry in range(RELOCATE_RETRIES + 1):
                                try:
                                    if cid:
                                        rels = driver.find_elements(By.XPATH, f"//*[contains(@onclick, '{cid}')]")
                                        if rels:
                                            relocated = rels[0]
                                    if not relocated and frag:
                                        rels = driver.find_elements(By.XPATH, f"//*[contains(@onclick, '{frag}')]")
                                        if rels:
                                            relocated = rels[0]
                                except Exception:
                                    relocated = None

                                if relocated:
                                    try:
                                        driver.execute_script('arguments[0].scrollIntoView({block:"center"});', relocated)
                                        try:
                                            relocated.click()
                                        except Exception:
                                            driver.execute_script('arguments[0].click();', relocated)
                                        clicked_this = True
                                        c = relocated
                                        break
                                    except Exception:
                                        clicked_this = False

                                # not found/clicked yet -> short sleep then retry
                                if rtry < RELOCATE_RETRIES:
                                    try:
                                        time.sleep(RELOCATE_SLEEP)
                                    except Exception:
                                        pass

                            # if still not clicked, as last resort execute onclick JS directly
                            if not clicked_this:
                                js = it.get('onclick')
                                if js:
                                    try:
                                        driver.execute_script(js)
                                        clicked_this = True
                                    except Exception:
                                        clicked_this = False

                        print(f"[AUTO] 点击尝试: {txt}")
                        # After clicking, check for alerts/dialogs. If conflict, try next candidate.
                        driver.switch_to.default_content()
                        # wait briefly for an alert to appear instead of fixed sleep
                        try:
                            WebDriverWait(driver, CLICK_ALERT_WAIT).until(EC.alert_is_present())
                        except Exception:
                            pass
                        a_ok, a_txt = _accept_alert_if_any()
                        if a_ok:
                            # If alert indicates time conflict, continue to next candidate
                            if any(k in a_txt for k in conflict_keywords):
                                print(f"[AUTO] 冲突提示, 尝试下一个 (alert): {a_txt}")
                                attempted.add(it.get('course_id') or txt)
                                continue
                            # success-like alert
                            if stop_after_success and any(k in a_txt for k in success_keywords):
                                print('[AUTO] 成功后退出。')
                                return
                            # otherwise, treat as handled and move on
                            attempted.add(it.get('course_id') or txt)
                            continue

                        # no alert: check bootbox/dialogs
                        d_ok, d_txt = _handle_bootbox_or_dialog()
                        if d_ok:
                            if any(k in d_txt for k in conflict_keywords):
                                print(f"[AUTO] 冲突提示, 尝试下一个 (dialog): {d_txt}")
                                attempted.add(it.get('course_id') or txt)
                                continue
                            if stop_after_success and any(k in d_txt for k in success_keywords):
                                print('[AUTO] 成功后退出。')
                                return
                            # otherwise, handled dialog; continue outer loop
                            attempted.add(it.get('course_id') or txt)
                            continue

                        # No alert or dialog: assume click had effect; mark as clicked and continue to next candidate
                        if clicked_this:
                            print(f"[AUTO] 点击: {txt}")
                            attempted.add(it.get('course_id') or txt)
                            # per your choice B, continue trying other candidates in this round
                            continue
                        else:
                            attempted.add(it.get('course_id') or txt)
                            continue
                    except Exception as ce:
                        print(f'[AUTO] 点击异常: {ce}')

                # Periodic iframe refresh based on elapsed time
                if not clicked and (time.time() - last_refresh_time) >= iframe_refresh:
                    try:
                        driver.switch_to.default_content()
                        driver.execute_script("var f=document.getElementById('allSubjectIframe'); if(f) f.contentWindow.location.reload();")
                        print('[AUTO] 定期刷新 iframe.')
                        last_refresh_time = time.time()
                    except Exception as re:
                        print(f'[AUTO] 刷新失败: {re}')

                # Immediately proceed to the next round (no per-round sleep)
            except Exception as e:
                print(f'[AUTO] 循环错误: {e}')
                try:
                    driver.switch_to.default_content()
                except Exception:
                    pass
                time.sleep(1.0)
    except KeyboardInterrupt:
        print('\n[AUTO] 用户中断。')


def main():
    parser = argparse.ArgumentParser(description='Run login using CourseSelect from login.py')
    parser.add_argument('--username', '-u', help='UESTC username')
    parser.add_argument('--password', '-p', help='UESTC password')
    parser.add_argument('--headless', action='store_true', help='Run browser in headless mode')
    parser.add_argument('--chromedriver', help='Path to chromedriver executable')
    parser.add_argument('--ignore-cert', action='store_true', help='Ignore certificate errors')
    # Auto select related
    parser.add_argument('--auto', action='store_true', help='进入页面后自动循环点击“选课”按钮')
    parser.add_argument('--refresh-interval', type=float, default=15.0, help='iframe 定期刷新间隔秒 (默认 15.0)')
    # removed --max-loops option; polling now runs until manually interrupted
    parser.add_argument('--stop-on-success', action='store_true', help='出现成功提示后停止循环')
    parser.add_argument('--exclude', help='逗号分隔的课程编号，排除不尝试选课，例如: 2000025001,123456')
    args = parser.parse_args()

    # Prefer explicit CLI args, then env, then the constants configured above.
    username = args.username or os.getenv('UESTC_USER') or USERNAME
    password = args.password or os.getenv('UESTC_PASS') or PASSWORD

    cs, ok = run_login(username, password, headless=args.headless,
                       chromedriver=args.chromedriver, ignore_cert=args.ignore_cert)

    if ok:
        print('登录成功，准备进入选课页面...')
        try:
            cs.goto_wsxk()
            print('已进入选课页面。')
            if args.auto:
                print('[AUTO] 启动自动抢课循环 (Ctrl+C 结束) ...')
                # prefer CLI --exclude, fall back to code-managed EXCLUDE_COURSES
                exclude_arg = args.exclude if args.exclude is not None else EXCLUDE_COURSES
                auto_select_courses(cs.driver,
                                    refresh_interval=args.refresh_interval,
                                    stop_after_success=args.stop_on_success,
                                    exclude_course_ids=exclude_arg)
        except Exception as e:
            print(f'进入选课页面失败: {e}')
    else:
        print('登录失败')

    # decide whether to close browser
    try:
        choice = input('> 脚本结束，是否关闭浏览器？(y/n，默认 y): ').strip().lower()
    except Exception:
        choice = 'y'
    if choice != 'n':
        cs.stop_browser()
    else:
        print('浏览器保持打开，按 Ctrl+C 手动关闭。')
        cs.driver = None


if __name__ == '__main__':
    main()