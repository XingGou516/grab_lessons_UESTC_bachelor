# UESTC 研究生网上选课辅助脚本

基于 **Selenium** 的电子科技大学研究生网上选课（抢课）自动化脚本。脚本负责自动完成「登录电子门户 → 进入研究生系统 → 跳转网上选课页面 → 轮询点击『选课』按钮 → 自动处理弹窗」，在开选瞬间帮你抢到心仪的课程。

> ⚠️ **免责声明**：本项目仅供学习 Selenium 自动化技术交流使用，请勿用于任何违反校规校纪或影响教务系统正常运行的场景。使用本脚本产生的任何后果由使用者自行承担。

---

## 原理介绍

### 关于 Chrome 与 Selenium

要理解这个脚本，先看三个角色：

| 角色 | 是什么 | 在这里的作用 |
|---|---|---|
| **Chrome** | 浏览器 | 像人一样「打开」教务网页、渲染页面、执行 JavaScript |
| **Selenium** | Python 自动化库 | 提供一套 API（`find_element`、`click`、`send_keys`…），让你用代码模拟人的浏览器操作 |
| **ChromeDriver** | 一个独立的驱动程序（可执行文件） | Selenium 与 Chrome 之间的「翻译官」：把 Selenium 的指令通过 [WebDriver 协议](https://www.w3.org/TR/webdriver/) 转发给 Chrome 执行 |

三者协作关系：

```
你的 Python 脚本 (Selenium API)
        │
        ▼
   ChromeDriver ──WebDriver 协议──► Chrome 浏览器 ──► 网页（教务系统）
```

- 脚本调 `driver.get(url)`，ChromeDriver 让 Chrome 打开网页；
- 脚本调 `find_element(...)`，ChromeDriver 去页面里找元素并返回；
- 脚本调 `element.click()`，Chrome 真实地点击那个按钮——和人工点击在服务器看来**没有区别**，这也是它能抢课的根本原因。

> **版本匹配**：Selenium 4.6+ 内置 **Selenium Manager**，启动时会自动下载与你 Chrome 版本匹配的 ChromeDriver，无需手动安装；若使用旧版 Selenium 或自定义 driver，可用 `--chromedriver` 参数指定路径。

### 脚本抢课流程

```
启动浏览器 ─► 打开电子门户 eportal.uestc.edu.cn
              │
              ├─ 已登录? ─► 直接进入选课页
              └─ 未登录? ─► 点击登录按钮 → 进入统一认证页
                             ├─ 自动填入学号 + 密码
                             ├─ 有验证码? ─► 暂停等待人工输入后继续
                             └─ 提交登录 → 跳回门户
                                        
进入研究生系统 → 点击「网上选课」→ 打开选课页（含 iframe 课程列表）
              │
              ▼
    ┌─ 自动轮询循环（直到 Ctrl+C 或成功）─┐
    │ ① 切入课程列表 iframe              │
    │ ② 查找可见的「选课」按钮           │
    │ ③ 排除列表中指定的课程编号         │
    │ ④ 点击「选课」                     │
    │ ⑤ 处理弹窗：成功提示 / 时间冲突    │
    │ ⑥ 定期刷新 iframe 保持页面最新     │
    └────────────────────────────────────┘
```

核心逻辑都在 `main.py` 的 `auto_select_courses()` 里：它以极短间隔反复探测「选课」按钮并点击，遇到「时间冲突」提示会自动换下一个候选，出现「成功/已选」提示时（`--stop-on-success`）自动退出。

---

## 环境要求

- **Python 3.8+**（开发环境为 3.13）
- **Google Chrome**（ChromeDriver 由 Selenium Manager 自动管理，一般无需手动下载）
- 安装依赖：

```bash
pip install selenium
```

## 使用说明

### 1. 配置凭据（三选一，推荐前两种）

| 方式 | 示例 | 说明 |
|---|---|---|
| **命令行参数** | `--username 学号 --password 密码` | 一次性，不落盘 |
| **环境变量**（推荐） | Windows: `set UESTC_USER=学号` / `set UESTC_PASS=密码`<br>Linux/macOS: `export UESTC_USER=学号` / `export UESTC_PASS=密码` | 凭据不进代码、不进命令行历史 |
| 代码内常量 | 编辑 `main.py` 中的 `USERNAME` / `PASSWORD` | ⚠️ 不推荐：容易随代码提交泄露 |

### 2. 基本用法——只登录并打开选课页

```bash
python main.py -u 学号 -p 密码
```

### 3. 自动抢课（核心场景）

```bash
python main.py -u 学号 -p 密码 --auto --stop-on-success
```

`--auto`：进入选课页面后自动开始轮询点击「选课」；`--stop-on-success`：出现「成功/已选」提示后停止。不带 `--stop-on-success` 则一直轮询，直到手动 `Ctrl+C`。

### 4. 排除不想选的课程

```bash
python main.py -u 学号 -p 密码 --auto --exclude 2000025001,0808126050,1500005003
```

`--exclude`：逗号分隔的课程编号列表，脚本会跳过这些课程不点击（可用于避开冲突课程或已修课程）。

### 5. 其它参数

| 参数 | 作用 |
|---|---|
| `--headless` | 无头模式，后台运行不弹出浏览器窗口（服务器上很有用） |
| `--refresh-interval 秒` | 课程列表 iframe 的定期刷新间隔，默认 15 秒 |
| `--chromedriver 路径` | 指定 ChromeDriver 可执行文件路径（一般不需要） |
| `--ignore-cert` | 忽略证书错误（仅特殊网络环境需要） |

### 完整示例（无头模式自动抢课，排除两门课）

```bash
python main.py -u 学号 -p 密码 --headless --auto --stop-on-success --exclude 2000025001,0808126050
```

---

## 文件说明

| 文件 | 说明 |
|---|---|
| `login.py` | `CourseSelect` 类：浏览器启动/关闭、自动登录（含验证码处理）、跳转选课页、基础抢课循环 |
| `main.py` | 命令行入口：参数解析、凭据优先级（命令行 > 环境变量 > 常量）、自动轮询选课主逻辑 |
| `test.py` | Selenium 环境自检小脚本（打开百度页面验证驱动可用） |

## 注意事项

1. **密码安全**：请优先使用环境变量或命令行参数，切勿把真实学号密码提交进 Git 仓库；如曾误提交，请立即修改密码并清理 Git 历史。
2. **验证码**：登录时若出现图形验证码，脚本会暂停并提示人工输入，处理完成后按回车继续。
3. **合规使用**：请遵守学校网络与教务系统使用规定，合理设置轮询频率，避免对系统造成压力。
4. **使用风险**：脚本自动点击可能触发系统的异常行为检测，请自行评估风险。
