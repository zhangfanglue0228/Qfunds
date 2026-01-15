import streamlit as st
from modules.data_fetcher import DataFetcher
from modules.database_manager import DatabaseManager
import pandas as pd
import os
from datetime import datetime

# 页面配置
st.set_page_config(page_title="基金持仓", layout="wide")

# 初始化模块
fetcher = DataFetcher()
db_manager = DatabaseManager()

@st.dialog("💡 基金系统操作指南")
def show_usage_tips():
    """显示系统使用说明"""
    st.markdown("""
    ### 📝 核心操作规则说明
    
    #### 1. 关于"添加新基金"与"加仓"的区别
    
    **📥 添加新基金**：仅用于录入**已有底仓**（Snapshot）
    * 系统会将其视为"既定事实"，直接写入数据库
    * **不扣除手续费**，**不等待交易日确认**
    * *适用场景*：你已经在其他软件持有某基金，现在想同步到本系统
    
    **💰 加仓/减仓**：用于发起**新交易**
    * 系统会将其视为"待处理请求"，会计算手续费
    * 遵循交易日逻辑，需要等待确认
    * *适用场景*：你今天刚买入或卖出了一笔基金
    
    #### 2. 非交易日（周末/节假日）操作说明
    
    **📅 非交易日操作流程**：
    * 如果在**非交易日**（如周六）录入"加仓"或"减仓"
    * 系统会暂时标记为 `pending`（待处理）
    * 直到**下一个交易日（通常是周一）** 净值更新并点击"刷新"后
    * 系统才会自动合并处理该交易
    
    **⚠️ 重要提醒**：成交价格将按**确认日（周一）** 的净值计算，而非录入时的参考净值
    
    #### 3. 关于手续费
    
    **💸 买入（加仓）手续费**：
    * 系统会根据设定的费率（默认0.15%）自动从本金中扣除
    * 手续费会计入累计亏损
    
    **💸 卖出（减仓）手续费**：
    * 由于赎回费率复杂，请在弹窗中**手动输入**实际产生的赎回费用
    * 系统会将其计入累计亏损
    
    #### 4. 数据更新机制
    
    **🔄 刷新基金数据**：
    * 点击"🔄 刷新基金数据"按钮会触发"逐日回放"
    * 系统会从上次结算日开始，重新跑一遍所有日期的净值和交易
    * 确保收益计算精确，处理非交易日顺延的交易
    
    ---
    
    **💡 温馨提示**：
    * 建议在交易日结束后进行数据刷新
    * 非交易日录入的交易会在下一个交易日自动处理
    * 如有疑问，请随时查看此说明
    """)

@st.dialog("加仓操作")
def add_position_dialog(user_id, fund_code, fund_name, current_shares, current_amount, current_total_profit):
    st.write(f"基金：{fund_name} ({fund_code})")
    # Inputs
    date = st.date_input("交易日期", datetime.now(), key=f"add_date_{fund_code}")
    amount = st.number_input("加仓金额 (元)", min_value=0.0, step=100.0, key=f"add_amount_{fund_code}")
    
    # Fee Rate
    db_rate = db_manager.get_fund_fee(fund_code)
    default_rate = float(db_rate) if db_rate is not None else 0.15
    fee_rate = st.number_input("手续费率 (%)", value=default_rate, step=0.01, format="%.2f", key=f"add_rate_{fund_code}")
        
    if st.button("✅ 确认加仓", key=f"add_confirm_{fund_code}", use_container_width=True):
        if amount <= 0:
            st.error("请输入有效的加仓金额")
            return

        # 1. Save fee rate if changed or new
        if db_rate is None or abs(fee_rate - default_rate) > 0.0001:
            db_manager.set_fund_fee(fund_code, fee_rate)
            
        # 2. 插入交易记录（统一使用pending状态，由check_fund_updates统一处理）
        date_str = date.strftime('%Y-%m-%d')
        
        # 插入交易记录
        db_manager.add_transaction_record(
            user_id=user_id,
            fund_code=fund_code,
            operation_type='buy',
            amount=round(amount, 2),
            shares=None, 
            price=None,
            status='pending',
            date=date_str,
            transaction_fee=0  # 买入手续费在check_fund_updates中计算并更新
        )
        
        # 3. 调用逐日回放函数统一处理
        check_fund_updates(user_id)
        
        st.success("加仓交易已记录，正在计算收益...")
        st.rerun()

@st.dialog("减仓操作")
def reduce_position_dialog(user_id, fund_code, fund_name, current_shares, current_amount, current_total_profit):
    st.write(f"基金：{fund_name} ({fund_code})")
    st.write(f"当前持有份额: {current_shares:.2f}")
    
    date = st.date_input("交易日期", datetime.now(), key=f"reduce_date_{fund_code}")
    shares_to_sell = st.number_input("卖出份额", min_value=0.0, max_value=float(current_shares), step=100.0, key=f"reduce_shares_{fund_code}")
    transaction_fee = st.number_input("赎回手续费 (元)", min_value=0.0, value=0.0, step=1.0, key=f"reduce_fee_{fund_code}")
    
    if st.button("✅ 确认减仓", key=f"reduce_confirm_{fund_code}", use_container_width=True):
        if shares_to_sell <= 0:
            st.error("请输入有效的卖出份额")
            return

        date_str = date.strftime('%Y-%m-%d')
        
        # 插入交易记录（统一使用pending状态，由check_fund_updates统一处理）
        db_manager.add_transaction_record(
            user_id=user_id,
            fund_code=fund_code,
            operation_type='sell',
            amount=0,
            shares=round(shares_to_sell, 4),  # 份额保留4位小数
            price=None,
            status='pending',
            date=date_str,
            transaction_fee=transaction_fee
        )
        
        # 调用逐日回放函数统一处理
        check_fund_updates(user_id)
        
        st.success("减仓交易已记录，正在计算收益...")
        st.rerun()

def process_pending_transactions(user_id):
    """处理待处理的交易记录 - 现在由check_fund_updates统一处理"""
    pending_txs = db_manager.get_pending_transactions(user_id)
    if not pending_txs:
        return
    
    # 不再直接处理交易，而是由check_fund_updates统一处理
    # 这里只显示待处理交易信息
    st.info(f"发现 {len(pending_txs)} 条待处理交易，将在下次刷新时自动处理")

st.title("🧬 基金量化交易系统")

# 添加使用说明按钮
col1, col2 = st.columns([3, 1])
with col1:   
    # 多用户持仓管理
    st.header("📊 多用户持仓管理")
with col2:
    if st.button("📝 使用说明", type="secondary", use_container_width=True):
        show_usage_tips()

# 用户管理区域
st.sidebar.subheader("用户管理")

# 获取所有用户
users = db_manager.get_all_users()

# 如果没有用户，显示提示信息
if not users:
    st.sidebar.warning("⚠️ 暂无用户，请先添加用户")
    selected_user_id = None
else:
    # 用户选择下拉框
    user_options = {user['id']: f"{user['username']} ({user['display_name']})" for user in users}
    selected_user_id = st.sidebar.selectbox(
        "选择用户",
        options=list(user_options.keys()),
        format_func=lambda x: user_options[x],
        index=0
    )

# 显示当前用户信息
if selected_user_id and users:
    current_user = next((user for user in users if user['id'] == selected_user_id), None)
    if current_user:
        st.sidebar.info(f"当前用户: {current_user['display_name']}")

# 添加新用户功能
st.sidebar.subheader("👤 添加新用户")
with st.sidebar.form("add_user_form"):
    new_username = st.text_input("用户名*", placeholder="请输入用户名", help="用户名必须唯一")
    new_display_name = st.text_input("显示名称*", placeholder="请输入显示名称", help="用户显示的名称")
    
    if st.form_submit_button("✅ 添加用户", use_container_width=True):
        if new_username and new_display_name:
            try:
                result = db_manager.create_user(new_username, new_display_name, "", "")
                if result:
                    st.sidebar.success(f"✅ 用户 {new_display_name} 添加成功！")
                    st.rerun()
                else:
                    st.sidebar.error("❌ 添加用户失败，请检查用户名是否重复")
            except Exception as e:
                st.sidebar.error(f"❌ 添加用户失败: {str(e)}")
        else:
            st.sidebar.warning("⚠️ 请输入用户名和显示名称")

# 删除用户功能（仅管理员使用）
if users and len(users) > 1:  # 至少保留一个用户
    st.sidebar.subheader("🗑️ 删除用户")
    delete_user_id = st.sidebar.selectbox(
        "选择要删除的用户",
        options=[user['id'] for user in users if user['id'] != selected_user_id],
        format_func=lambda x: next((f"{user['username']} ({user['display_name']})" for user in users if user['id'] == x), ""),
        index=0
    )
    
    # 删除确认功能
    if delete_user_id:
        delete_user_info = next((user for user in users if user['id'] == delete_user_id), None)
        if delete_user_info:
            st.sidebar.warning(f"⚠️ 即将删除用户: {delete_user_info['display_name']} ({delete_user_info['username']})")
            
            col1, col2 = st.sidebar.columns(2)
            with col1:
                if st.button("✅ 确认删除", type="primary", key="confirm_delete", use_container_width=True):
                    try:
                        result = db_manager.delete_user(int(delete_user_id))
                        if result:
                            st.sidebar.success("✅ 用户删除成功！")
                            st.rerun()
                        else:
                            st.sidebar.error("❌ 删除用户失败")
                    except Exception as e:
                        st.sidebar.error(f"❌ 删除用户失败: {str(e)}")
            with col2:
                if st.button("❌ 取消", type="secondary", key="cancel_delete", use_container_width=True):
                    st.sidebar.info("🗑️ 删除操作已取消")
                    st.rerun()

# 获取当前用户的持仓数据
if selected_user_id:
    positions_data = db_manager.get_portfolio_positions(int(selected_user_id))
    positions = pd.DataFrame(positions_data) if positions_data else pd.DataFrame()
else:
    positions = pd.DataFrame()

# # 显示持仓信息
# st.header("📊 持仓信息")

# 添加基金功能
with st.expander("添加新基金", expanded=False):
    with st.form("add_fund_form"):
        new_fund_code = st.text_input("基金代码", placeholder="请输入基金代码")
        initial_amount = st.number_input("持仓金额", min_value=0.0, value=0.0, step=100.0)
        initial_shares = st.number_input("持有份额", min_value=0.0, value=0.0, step=100.0)
        initial_profit = st.number_input("累积收益", value=0.0, step=100.0)
        add_submitted = st.form_submit_button("✅ 添加基金", use_container_width=True)
        
        if add_submitted and new_fund_code and selected_user_id:
            try:
                # 获取基金基本信息
                fund_info = fetcher.get_fund_basic_info(new_fund_code)
                # 获取基金的历史净值信息
                fetcher.get_historical_data(new_fund_code)
                if 'error' not in fund_info:
                    # 插入持仓信息到数据库
                    db_manager.insert_portfolio_position(
                        user_id=int(selected_user_id),
                        fund_code=new_fund_code,
                        fund_name=fund_info['fund_name'],
                        amount=initial_amount,
                        shares=initial_shares,
                        total_profit=initial_profit
                    )
                    st.success(f"✅ 成功添加基金 {fund_info['fund_name']} ({new_fund_code})")
                    # 重新加载持仓数据
                    positions_data = db_manager.get_portfolio_positions(int(selected_user_id))
                    positions = pd.DataFrame(positions_data) if positions_data else pd.DataFrame()
                else:
                    st.error("❌ 无法获取基金信息，请检查基金代码是否正确")
            except Exception as e:
                st.error(f"❌ 添加基金时发生错误: {str(e)}")
        elif add_submitted and not selected_user_id:
            st.error("❌ 请先选择用户")

# 新增功能：检查并计算基金每日收益
def check_fund_updates(user_id):
    """基金增量更新与收益计算系统 - 基于逐日回放机制
    
    Args:
        user_id: 用户ID
    """
    import pandas as pd
    from datetime import datetime, timedelta
    
    # 获取数据库连接
    try:
        conn = db_manager.get_connection()
        if not conn:
            st.error("数据库连接失败，无法计算收益")
            return
    except Exception as e:
        st.error(f"数据库连接异常: {e}")
        return
    
    try:
        cursor = conn.cursor()
        
        # 步骤1：获取用户持仓
        cursor.execute("""
            SELECT fund_code, fund_name, amount, shares, total_profit, cost_price, last_settled_date
            FROM portfolio_positions 
            WHERE user_id = ?
        """, (user_id,))
        
        positions = cursor.fetchall()
        if not positions:
            st.info("该用户暂无持仓记录")
            return
        
        # 转换为DataFrame便于处理
        positions_df = pd.DataFrame(positions, columns=['fund_code', 'fund_name', 'amount', 'shares', 'total_profit', 'cost_price', 'last_settled_date'])
        
        updated_funds = []
        
        for _, position in positions_df.iterrows():
            fund_code = position['fund_code']
            fund_name = position['fund_name']
            
            # 步骤2：确定回溯起点 (Start Date)
            last_settled_date = position['last_settled_date']
            
            if last_settled_date:
                start_date = last_settled_date
            else:
                # 查询该基金最早的交易日期
                cursor.execute("""
                    SELECT MIN(apply_date) as earliest_date
                    FROM transaction_records 
                    WHERE user_id = ? AND fund_code = ? AND status = 'processed'
                """, (user_id, fund_code))
                
                result = cursor.fetchone()
                if result and result[0]:
                    # 修改点：解析日期并减去1天
                    tx_dt = datetime.strptime(result[0][:10], '%Y-%m-%d')
                    start_date = (tx_dt - timedelta(days=1)).strftime('%Y-%m-%d')
                else:
                    # 如果没有交易记录，从持仓创建日期开始
                    cursor.execute("""
                        SELECT created_at FROM portfolio_positions 
                        WHERE user_id = ? AND fund_code = ?
                    """, (user_id, fund_code))
                    
                    create_result = cursor.fetchone()
                    if create_result and create_result[0]:
                        # 修改点：解析日期并减去1天
                        create_dt = datetime.strptime(create_result[0][:10], '%Y-%m-%d')
                        start_date = (create_dt - timedelta(days=1)).strftime('%Y-%m-%d')
                    else:
                        # 默认 fallback 也往前推一点
                        start_date = (datetime.now() - timedelta(days=31)).strftime('%Y-%m-%d')  # 默认31天前
            
            # 步骤3：准备回放数据
            # 净值数据：查询从start_date之后的所有净值记录
            nav_query = """
                SELECT date, nav, daily_return
                FROM fund_historical_data 
                WHERE fund_code = ? AND date > ? 
                ORDER BY date ASC
            """
            
            cursor.execute(nav_query, (fund_code, start_date))
            nav_data = cursor.fetchall()
            
            if not nav_data:
                continue
            
            # 交易数据：查询待处理的交易记录
            tx_query = """
                SELECT id, operation_type, amount, shares, apply_date, transaction_fee
                FROM transaction_records 
                WHERE user_id = ? AND fund_code = ? AND status = 'pending' AND apply_date > ?
                ORDER BY apply_date ASC
            """
            
            cursor.execute(tx_query, (user_id, fund_code, start_date))
            pending_transactions = cursor.fetchall()
            
            # 步骤4：逐日回放循环 (Simulation Loop)
            # 初始化临时变量
            temp_shares = position['shares'] or 0
            temp_market_value = position['amount'] or 0
            temp_total_profit = position['total_profit'] or 0
            temp_cost = (temp_market_value - temp_total_profit) if temp_market_value > temp_total_profit else 0
            
            # 获取起始日期的净值作为昨日净值
            prev_nav_query = """
                SELECT nav FROM fund_historical_data 
                WHERE fund_code = ? AND date = ?
            """
            
            cursor.execute(prev_nav_query, (fund_code, start_date))
            prev_nav_result = cursor.fetchone()
            prev_nav = prev_nav_result[0] if prev_nav_result else None
            
            # 开始事务
            cursor.execute("BEGIN TRANSACTION")
            
            try:
                # 遍历净值数据
                for nav_row in nav_data:
                    current_date = nav_row[0]
                    current_nav = nav_row[1]
                    daily_return = nav_row[2]
                    
                    # 动作A：计算当日持有收益
                    if current_nav is not None and current_nav > 0:
                        if prev_nav is not None and prev_nav > 0:
                            daily_profit = (current_nav - prev_nav) * temp_shares
                        else:
                            # 如果没有昨日净值，使用日增长率估算
                            daily_profit = temp_market_value * daily_return / 100 if daily_return is not None else 0
                        
                        temp_total_profit += daily_profit
                        temp_market_value = temp_shares * current_nav
                    else:
                        # 当日净值缺失或为0，跳过收益计算
                        daily_profit = 0
                        print(f"基金 {fund_code} 在 {current_date} 的净值为0或缺失，跳过收益计算")
                    
                    # 动作B：处理当日发生的交易（支持非交易日顺延）
                    # 关键修改：找出所有"申请日期 <= 当前净值日期"的待处理交易
                    current_batch_transactions = [
                        tx for tx in pending_transactions 
                        if tx[4] <= current_date  # 支持非交易日顺延
                    ]
                    
                    # 处理当前批次交易，并在处理成功后立即移除
                    processed_txs = []
                    for tx in current_batch_transactions:
                        tx_id, op_type, tx_amount, tx_shares, apply_date, transaction_fee = tx
                        
                        if op_type == 'buy':
                            # 买入操作
                            if tx_amount and tx_amount > 0 and current_nav > 0:
                                # 修改点3：从fund_basic_info表中读取实际买入费率
                                fee_rate = db_manager.get_fund_fee(fund_code)
                                
                                # 如果数据库中没有费率，使用默认费率0.15%
                                if fee_rate is None:
                                    fee_rate = 0.0015
                                else:
                                    # 费率在数据库中存储为百分比，需要转换为小数
                                    fee_rate = fee_rate / 100.0
                                
                                # 实际用于购买基金的金额 = 总金额 / (1 + 费率)
                                actual_investment = tx_amount / (1 + fee_rate)
                                new_shares = actual_investment / current_nav
                                temp_shares += new_shares
                                temp_cost += tx_amount  # 成本仍按用户实际投入金额计算
                                
                                # 计算买入手续费
                                buy_fee = tx_amount - actual_investment
                                
                                # 关键修复：将买入手续费计入累计亏损
                                temp_total_profit -= buy_fee
                                
                                # 更新交易记录，将计算出的买入手续费更新到数据库
                                cursor.execute("""
                                    UPDATE transaction_records 
                                    SET status = 'processed', price = ?, confirmed_shares = ?, transaction_fee = ?
                                    WHERE id = ?
                                """, (current_nav, new_shares, buy_fee, tx_id))
                                
                                # 关键修改：标记该交易为已处理
                                processed_txs.append(tx)
                            else:
                                # 净值缺失或为0，跳过处理
                                print(f"基金 {fund_code} 在 {current_date} 的净值为0或缺失，跳过买入交易处理")
                            
                        elif op_type == 'sell':
                            # 卖出操作
                            if tx_shares and tx_shares > 0 and temp_shares > 0 and current_nav > 0:
                                # 检查卖出份额是否超过当前持有份额
                                if tx_shares > temp_shares:
                                    # 卖出份额超过当前持有份额，按实际持有份额处理
                                    sold_shares = temp_shares
                                    print(f"基金 {fund_code} 卖出份额超过当前持有份额，按实际持有份额 {sold_shares} 处理")
                                else:
                                    sold_shares = tx_shares
                                
                                pre_sell_shares = temp_shares
                                redeem_amount = sold_shares * current_nav
                                
                                temp_shares -= sold_shares
                                
                                # 按比例扣减成本
                                if pre_sell_shares > 0:
                                    cost_reduction = temp_cost * (sold_shares / pre_sell_shares)
                                    temp_cost -= cost_reduction
                                
                                # 关键修复：将赎回手续费计入累计亏损
                                temp_total_profit -= transaction_fee
                                
                                # 更新交易记录
                                cursor.execute("""
                                    UPDATE transaction_records 
                                    SET status = 'processed', price = ?, confirmed_amount = ?
                                    WHERE id = ?
                                """, (current_nav, redeem_amount, tx_id))
                                
                                # 关键修改：标记该交易为已处理
                                processed_txs.append(tx)
                            else:
                                # 净值缺失或为0，或份额不足，跳过处理
                                print(f"基金 {fund_code} 在 {current_date} 的净值为0或缺失，或份额不足，跳过卖出交易处理")
                    
                    # 关键修改：在处理完当前批次的所有交易后，从pending_transactions中移除已处理的交易
                    for processed_tx in processed_txs:
                        if processed_tx in pending_transactions:
                            pending_transactions.remove(processed_tx)
                    
                    # 修改点2：交易后强制重算市值
                    # 在交易处理后，重新计算市值以反映交易后的最新份额
                    if current_nav is not None and current_nav > 0:
                        temp_market_value = temp_shares * current_nav
                    
                    # 动作C：更新水位线
                    last_settled_date = current_date
                    prev_nav = current_nav
                
                # 步骤5：批量提交
                # 更新持仓信息
                update_position_query = """
                    UPDATE portfolio_positions 
                    SET amount = ?, shares = ?, total_profit = ?, cost_price = ?, 
                        last_settled_date = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ? AND fund_code = ?
                """
                
                # 计算成本价（除零保护）
                if temp_shares > 0:
                    new_cost_price = temp_cost / temp_shares
                else:
                    new_cost_price = 0
                    temp_market_value = 0
                    # 关键修改：不清空历史累计收益，保留temp_total_profit的值
                    temp_cost = 0
                
                # 精度控制：金额保留2位小数，份额保留4位小数，收益保留2位小数，成本价保留4位小数
                temp_market_value = round(temp_market_value, 2)
                temp_shares = round(temp_shares, 4)
                temp_total_profit = round(temp_total_profit, 2)
                new_cost_price = round(new_cost_price, 4)
                
                cursor.execute(update_position_query, (
                    temp_market_value, temp_shares, temp_total_profit, new_cost_price,
                    last_settled_date, user_id, fund_code
                ))
                
                # 提交事务
                conn.commit()
                
                updated_funds.append({
                    'fund_code': fund_code,
                    'fund_name': fund_name,
                    'days_count': len(nav_data),
                    'accumulated_profit': temp_total_profit - (position['total_profit'] or 0),
                    'latest_date': last_settled_date,
                    'new_amount': temp_market_value
                })
                
                print(f"基金 {fund_code} 逐日回放完成：更新 {len(nav_data)} 天数据，累积收益 {temp_total_profit:.2f} 元")
                
            except Exception as e:
                # 回滚事务
                conn.rollback()
                print(f"基金 {fund_code} 逐日回放出错: {e}")
                continue
        
        # 显示更新信息
        if updated_funds:
            st.subheader("📈 基金收益更新情况（逐日回放机制）")
            for fund in updated_funds:
                profit_change = fund['accumulated_profit']
                profit_text = f"+{profit_change:.2f}元" if profit_change > 0 else f"{profit_change:.2f}元"
                st.success(f"{fund['fund_name']} ({fund['fund_code']}): 更新 {fund['days_count']} 天数据，收益变化 {profit_text}，最新结算日期 {fund['latest_date']}")
        else:
            st.info("暂无需要更新的基金收益数据")
            
    except Exception as e:
        print(f"检查基金更新时出错: {e}")
        # 确保在异常时回滚事务
        try:
            conn.rollback()
        except:
            pass

# 添加刷新按钮 - 优化样式
if st.button("🔄 刷新基金数据", type="secondary"):
    # 重新加载持仓数据
    if selected_user_id:
        positions_data = db_manager.get_portfolio_positions(int(selected_user_id))
        positions = pd.DataFrame(positions_data) if positions_data else pd.DataFrame()
        if not positions.empty:
            check_fund_updates(int(selected_user_id))
            # 关键修改：使用 st.rerun() 强制刷新页面，确保持仓明细数据同步更新
            st.rerun()
        else:
            st.info("暂无持仓记录")
    else:
        st.info("请先选择用户")

# 显示持仓汇总信息
if selected_user_id:
    portfolio_summary = db_manager.get_portfolio_summary(int(selected_user_id))
    if portfolio_summary:
        # print("持仓汇总信息:", portfolio_summary)
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("持仓数量", portfolio_summary.get('total_positions', 0))
        with col2:
            total_amount = portfolio_summary.get('total_amount', 0) or 0
            st.metric("总持仓金额", f"¥{total_amount:,.2f}")
        with col3:
            total_profit = portfolio_summary.get('total_profit', 0) or 0
            st.metric("总收益", f"¥{total_profit:,.2f}")
        with col4:
            total_profit_rate = portfolio_summary.get('total_profit_rate', 0) or 0
            st.metric("总收益率", f"{total_profit_rate:.2f}%")

if positions.empty:
    st.info("暂无持仓记录，请先进行交易操作或添加基金")
else:
    # 显示持仓表格
    st.subheader("持仓明细")
    
    # 为每个持仓记录创建美观的卡片式显示
    for index, position in positions.iterrows():
        fund_code = position['fund_code']
        fund_name = position['fund_name']
        amount = position['amount']
        shares = position['shares']
        total_profit = position['total_profit']
        # 动态计算收益率：收益率 = 总收益 / (持仓金额 - 总收益) * 100
        cost_basis = amount - total_profit if amount and total_profit else amount
        profit_rate = (total_profit / cost_basis * 100) if cost_basis and cost_basis > 0 else 0
        
        # 创建卡片容器，使用更美观的样式
        with st.container():
            # 使用CSS样式美化卡片
            st.markdown("""
            <style>
            .fund-card {
                border: 1px solid #e0e0e0;
                border-radius: 10px;
                padding: 15px;
                margin: 10px 0;
                background: linear-gradient(135deg, #f8f9fa 0%, #ffffff 100%);
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                transition: all 0.3s ease;
            }
            .fund-card:hover {
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                transform: translateY(-2px);
            }
            .profit-positive {
                color: #ef4444; /* Red for positive */
                font-weight: bold;
            }
            .profit-negative {
                color: #10b981; /* Green for negative */
                font-weight: bold;
            }
            .small-button {
                font-size: 12px;
                padding: 4px 8px;
                margin: 2px;
            }
            </style>
            """, unsafe_allow_html=True)
            
            # 主卡片内容
            col1, col2, col3, col4, col5, col6 = st.columns([3, 2, 2, 2, 2, 3])
            
            with col1:
                st.markdown(f"**{fund_name}**")
                # Removed backticks
                st.markdown(f"<span style='color: #6b7280; font-size: 19px;'>{fund_code}</span>", unsafe_allow_html=True)
            
            with col2:
                st.markdown("<span style='color: #6b7280; font-size: 14px;'>持仓金额</span>", unsafe_allow_html=True)
                st.markdown(f"**¥{amount:,.2f}**")
            
            with col3:
                st.markdown("<span style='color: #6b7280; font-size: 14px;'>持有份额</span>", unsafe_allow_html=True)
                st.markdown(f"**{shares:,.2f}**")
            
            with col4:
                st.markdown("<span style='color: #6b7280; font-size: 14px;'>持有收益</span>", unsafe_allow_html=True)
                profit_class = "profit-positive" if total_profit >= 0 else "profit-negative"
                st.markdown(f"<span class='{profit_class}'>¥{total_profit:,.2f}</span>", unsafe_allow_html=True)
            
            with col5:
                st.markdown("<span style='color: #6b7280; font-size: 14px;'>收益率</span>", unsafe_allow_html=True)
                rate_class = "profit-positive" if profit_rate >= 0 else "profit-negative"
                st.markdown(f"<span class='{rate_class}'>{profit_rate:.2f}%</span>", unsafe_allow_html=True)
            
            with col6:
                # 操作按钮区域
                st.markdown("<span style='color: #6b7280; font-size: 14px;'>操作</span>", unsafe_allow_html=True)
                
                # 使用更小的按钮
                btn_col1, btn_col2, btn_col3 = st.columns(3)
                
                with btn_col1:
                    # 加仓按钮 - Call dialog
                    if st.button("➕", key=f"add_{fund_code}", help="加仓", use_container_width=True):
                        add_position_dialog(int(selected_user_id), fund_code, fund_name, shares, amount, total_profit)
                
                with btn_col2:
                    # 减仓按钮 - Call dialog
                    if st.button("➖", key=f"reduce_{fund_code}", help="减仓", use_container_width=True):
                        reduce_position_dialog(int(selected_user_id), fund_code, fund_name, shares, amount, total_profit)
                
                with btn_col3:
                    # 详情按钮
                    if st.button("📊", key=f"detail_{fund_code}", help="查看详情", use_container_width=True):
                        st.session_state.selected_fund_code = fund_code
                        st.session_state.selected_fund_name = fund_name
                        st.switch_page("pages/fund_detail.py")
        
        # 添加分隔线，但更美观
        st.markdown("<hr style='margin: 20px 0; border: none; border-top: 1px solid #e0e0e0;'>", unsafe_allow_html=True)
    
    # 页面加载时自动检查基金更新情况
    if selected_user_id:
        check_fund_updates(int(selected_user_id))