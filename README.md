# Qfunds - 基金量化交易辅助系统

## 1. 项目概述

Qfunds 是一个基于 Python 和 Streamlit 构建的基金量化交易辅助系统。该项目采用**多用户架构**，集成了基金数据采集、持仓管理、AI 投资建议、风险评估以及实时估值监控等功能。

系统的核心特点在于其**基于事务的收益计算机制（Transaction-based Accounting）**，通过“逐日回放”算法精确计算持仓成本和累计收益，支持买入/卖出费率计算及非交易日操作的自动顺延处理。

## 2. 系统架构

* **前端交互层**: 使用 `Streamlit` 构建 Web 界面，利用 `st.navigation` 进行多页面路由管理。
* **数据逻辑层**:
* **数据源**:
* 历史数据: `Akshare` (天天基金接口)。
* 实时估值: `Eastmoney` (天天基金) API 接口 (JSONP)。


* **计算引擎**: Pandas 用于时间序列处理，Plotly 用于交互式图表绘制。
* **AI 引擎**: 集成 OpenAI (及兼容接口如 DeepSeek/Qwen) 提供投资策略建议。


* **持久化层**: `SQLite` 数据库，用于存储用户信息、持仓数据、交易记录及历史/实时净值。

## 3. 核心业务逻辑与算法

### 3.1 收益计算：逐日回放机制 (Daily Replay Mechanism)

**位置**: `pages/portfolio.py` -> `check_fund_updates(user_id)`

这是系统中最为复杂的逻辑。为了确保收益计算的准确性（包含手续费、分红、中途加减仓），系统不单纯依赖当前持有份额 x 当前净值，而是采用**事件驱动**的方式重算。

* **逻辑流程**:
1. **确定回溯起点**: 获取持仓的 `last_settled_date`（上次结算日）。如果未结算，则追溯至最早一笔交易日期或持仓创建日的前一天。
2. **数据准备**:
* 从 `fund_historical_data` 拉取起点之后的所有历史净值 (`nav_data`)。
* 从 `transaction_records` 拉取状态为 `pending` 的待处理交易。


3. **时间轴迭代 (Simulation Loop)**:
* 系统按日期遍历每一天的数据。
* **动作 A (Mark-to-Market)**: 根据当日净值与昨日净值的变化，计算当日持有收益 (`daily_profit`) 并累加。
* **动作 B (Transaction Processing)**: 检查是否有 `apply_date <= current_date` 的待处理交易（支持非交易日录入，顺延至交易日处理）。
* **买入 (`buy`)**: 计算手续费（默认费率或数据库配置），更新持有份额 (`shares`) 和投入成本 (`cost`)。**注意**: 买入手续费直接计入累计亏损。
* **卖出 (`sell`)**: 计算赎回费，减少份额，按比例减少投入成本。**注意**: 赎回费计入累计亏损。
* **状态更新**: 将交易状态由 `pending` 更新为 `processed`，回填确认时的净值 (`price`) 和确认金额/份额。


* **动作 C (Watermark)**: 更新市值 (`market_value`) 和最后结算日期。


4. **原子提交**: 计算完成后，在一个数据库事务中批量更新 `portfolio_positions` 表，确保持仓数据的一致性。



### 3.2 实时估值与补全

**位置**: `pages/fund_detail.py` & `modules/fund_realtime_monitor.py`

* **数据获取**: 通过正则表达式解析天天基金的 JS 接口返回的 JSON 数据。
* **可视化逻辑**: 绘制实时分时图时，系统会生成 09:30 - 15:00 的完整时间序列。针对 A 股休市时间（11:30 - 13:00），前端逻辑会自动使用 11:30 的数据进行填充（Fill Forward），以保证折线图的连续性。

## 4. 模块功能详解

### 4.1 数据获取模块 (`modules/data_fetcher.py`)

负责与外部数据源交互。

* `get_historical_data(fund_code)`: 调用 `ak.fund_open_fund_info_em` 获取历史净值，并执行增量更新（仅插入数据库中不存在的日期数据）。
* `get_today_fund_info(fund_code)`: 获取实时估值、估算涨幅。
* `save_secret/get_secret`: 管理 API Key（存储于 `data/secrets.csv`）。

### 4.2 数据库管理模块 (`modules/database_manager.py`)

封装所有 SQL 操作，实现 ORM 雏形。

* **表结构管理**: `initialize_database()` 负责创建 `users`, `fund_basic_info`, `fund_historical_data`, `portfolio_positions`, `transaction_records` 等表。
* **事务管理**: 大部分写入操作（如持仓更新）通过 `cursor.execute` 并在业务层控制 commit/rollback。
* **关键查询**:
* `get_portfolio_positions(user_id)`: 联表查询用户持仓及用户信息。
* `insert_realtime_data(...)`: 存储分时数据，用于盘中监控。



### 4.3 风险控制模块 (`modules/risk_control.py`)

提供基于统计学的风险指标。

* `assess_risk(fund_code, historical_data)`:
* **波动率 (Volatility)**: 基于日收益率的标准差计算。
* **最大回撤 (Max Drawdown)**: 计算 `(Peak - Current) / Peak` 的最大值。
* **风险评级**: 根据波动率阈值（如 <1% 为低风险）输出评级文本。



### 4.4 AI 策略模块 (`modules/ai_strategy.py`)

* `get_investment_advice(...)`: 构造 Prompt，将最近 10 条历史净值数据封装为 JSON，调用 LLM API 获取投资建议、金额区间及买卖时机判断。

### 4.5 实时监控守护进程 (`modules/fund_realtime_monitor.py`)

独立运行的脚本，用于后台数据采集。

* `run()`: 主循环，每分钟执行一次。
* `monitor_once()`:
* 检查 `is_trading_time()` (09:30-16:00)。
* 遍历所有用户持仓的基金代码。
* 调用 `save_realtime_data` 存入 `fund_realtime_data` 表。
* **整点触发**: 每逢整点调用 `fetch_and_save_historical_data` 更新历史净值。



## 5. 数据库设计 (Schema)

系统使用 SQLite (`data/database/qfunds.db`)，核心表结构如下：

| 表名 | 描述 | 关键字段 |
| --- | --- | --- |
| **users** | 用户信息 | `id`, `username`, `display_name` |
| **fund_basic_info** | 基金基础信息 | `fund_code` (PK), `fund_name`, `fee_rate` |
| **fund_historical_data** | 历史净值 | `fund_code`, `date`, `nav` (单位净值), `daily_return` |
| **portfolio_positions** | 用户持仓汇总 | `user_id`, `fund_code`, `shares`, `amount` (市值), `total_profit`, `last_settled_date` |
| **transaction_records** | 交易流水 | `id`, `operation_type` ('buy'/'sell'), `apply_date`, `status` ('pending'/'processed'), `transaction_fee` |
| **fund_realtime_data** | 分时估值数据 | `fund_code`, `record_time`, `estimated_return` |

## 6. 页面功能路由 (`main.py`)

* **`main.py`**: 程序入口，负责初始化目录结构、数据库连接，并配置 `st.navigation`。
* **`pages/portfolio.py` (持仓管理)**:
* 功能：多用户切换、持仓列表卡片展示、加/减仓（触发弹窗）、手动刷新数据（触发回放计算）。
* 交互：使用 `st.dialog` 实现模态框交易录入。


* **`pages/fund_detail.py` (基金详情)**:
* 功能：展示实时分时图（Plotly）、历史净值走势（支持时间范围筛选：近1月/3月/1年等）。


* **`pages/fund_analysis.py` (基金分析)**:
* 功能：AI 建议生成、风险评估报告。


* **`pages/database.py` (数据库管理)**:
* 功能：表结构预览、数据统计、健康检查 (`PRAGMA integrity_check`)、数据库备份。



## 7. 安装与启动

1. **环境依赖**:
```bash
pip install -r requirements.txt

```


*关键库: `streamlit`, `pandas`, `akshare`, `plotly`, `openai*`
2. **启动应用**:
```bash
streamlit run main.py

```


3. **后台监控 (可选)**:
若需要记录盘中详细分时数据，需单独运行监控脚本：
```bash
python -m modules.fund_realtime_monitor

```



---

**注意**: 项目中存在 `modules/portfolio_manager.py`，这是一个基于 CSV 文件存储的旧版本实现。当前的生产逻辑主要由 `pages/portfolio.py` 配合 `DatabaseManager` (SQLite) 完成。