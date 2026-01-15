import streamlit as st
from modules.data_fetcher import DataFetcher
from modules.database_manager import DatabaseManager
import pandas as pd
from datetime import datetime, timedelta
# 新增plotly导入
import plotly.graph_objects as go
import plotly.express as px

# 页面配置
st.set_page_config(page_title="基金详情", layout="wide")

# 初始化模块
fetcher = DataFetcher()
db_manager = DatabaseManager()

st.title("🧬 基金量化交易系统")

# 获取选中的基金信息
if 'selected_fund_code' in st.session_state:
    fund_code = st.session_state.selected_fund_code
    fund_name = st.session_state.selected_fund_name
    
    st.header(f"基金详情 - {fund_name} ({fund_code})")
    
    # 返回持仓页面的按钮
    if st.button("⬅️ 返回持仓页面"):
        st.switch_page("pages/portfolio.py")
    
    # 基本信息展示
    try:
        fund_info = fetcher.get_fund_basic_info(fund_code)
        if 'error' not in fund_info:
            st.subheader("基本信息")
            st.write(f"基金名称: {fund_info.get('fund_name', 'N/A')}")
            st.write(f"基金代码: {fund_info.get('fund_code', 'N/A')}")
            st.write(f"基金类型: {fund_info.get('fund_type', 'N/A')}")
        else:
            st.warning("暂无基金基本信息")
    except Exception as e:
        st.error(f"获取基金信息时出错: {str(e)}")
    
    # 实时数据展示
    st.subheader("实时数据")
    try:
        # 从数据库获取实时数据
        realtime_data_list = db_manager.get_fund_intraday_data(fund_code)
        if realtime_data_list:
            # 将数据库返回的字典列表转换为DataFrame
            realtime_data = pd.DataFrame(realtime_data_list)
            if not realtime_data.empty:
                # 获取最新一条数据
                latest_data = realtime_data.iloc[-1]
                update_time = latest_data['record_time']
                st.write(f"数据截止时间: {update_time}")
                
                # 显示实时涨跌幅
                real_time_change = float(latest_data['estimated_return'])
                change_text = f"+{real_time_change}%" if real_time_change > 0 else f"{real_time_change}%"
                st.write(f"实时涨跌幅: {change_text}")
                
                # 计算今日收益 (需要从持仓中获取持仓金额)
                positions = db_manager.get_portfolio_positions()  # 获取所有持仓
                fund_position = None
                for position in positions:
                    if position['fund_code'] == fund_code:
                        fund_position = position
                        break
                
                if fund_position:
                    invested_amount = fund_position['amount']
                    today_profit = invested_amount * real_time_change / 100
                    st.write(f"今日收益: ¥{today_profit:.2f}")
                else:
                    st.write("今日收益: 请先添加到持仓以计算收益")
                
                # 绘制实时数据折线图
                if len(realtime_data) > 1:
                    # 准备数据
                    times = []
                    values = []
                    for _, row in realtime_data.iterrows():
                        gz_time = row['record_time']
                        time_part = gz_time.split(' ')[1] if ' ' in gz_time else gz_time
                        times.append(time_part)
                        # 使用估算增长率
                        values.append(float(row['estimated_return']))
                    
                    # 处理休市时间段(11:30-13:00)的数据填充
                    # 创建完整的时间序列
                    full_times = []
                    current_time = datetime.strptime('09:30', '%H:%M')
                    end_time = datetime.strptime('15:00', '%H:%M')
                    
                    while current_time <= end_time:
                        time_str = current_time.strftime('%H:%M')
                        full_times.append(time_str)
                        current_time += timedelta(minutes=1)
                    
                    # 创建时间到值的映射
                    time_value_map = dict(zip(times, values))
                    
                    # 填充缺失值
                    filled_times = []
                    filled_values = []
                    last_valid_value = None
                    
                    for t in full_times:
                        if t in time_value_map:
                            last_valid_value = time_value_map[t]
                            filled_times.append(t)
                            filled_values.append(last_valid_value)
                        else:
                            # 特殊处理11:30-13:00之间的休市时间
                            if '11:30' <= t <= '13:00' and last_valid_value is not None:
                                # 用11:30的值填充休市时段
                                filled_times.append(t)
                                filled_values.append(last_valid_value)
                            elif last_valid_value is not None:
                                filled_times.append(t)
                                filled_values.append(last_valid_value)
                    
                    # 使用Plotly创建交互式图表
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=filled_times,  # 使用填充后的时间作为x轴
                        y=filled_values,
                        mode='lines',
                        line=dict(width=2),
                        name='估算增长率'
                    ))
                    
                    # 设置图表标题和轴标签
                    fig.update_layout(
                        title=f'{fund_name}（{fund_code}）实时估算增长率变化',
                        xaxis_title='时间',
                        yaxis_title='估算增长率 (%)',
                        font=dict(size=14),
                        hovermode='x unified'
                    )
                    
                    # 设置x轴标签显示格式，解决11:30和13:00重叠问题
                    # 定义需要显示的主要时间点
                    major_ticks = ['09:30', '11:30', '13:00', '15:00']
                    
                    fig.update_xaxes(
                        type='category',
                        tickangle=-45,
                        tickmode='array',
                        tickvals=major_ticks,  # 只显示主要时间点避免重叠
                    )
                    
                    # 设置y轴格式为百分比
                    fig.update_yaxes(tickformat=".2f", ticksuffix="%")
                    
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.warning("暂无实时数据")
        else:
            st.warning("暂无实时数据")
    except Exception as e:
        st.error(f"获取实时数据时出错: {str(e)}")
    
    # 历史数据展示
    st.subheader("历史数据")
    try:
        # 从数据库获取历史数据
        history_data_list = db_manager.get_historical_data(fund_code)
        if history_data_list:
            # 将数据库返回的字典列表转换为DataFrame
            history_data = pd.DataFrame(history_data_list)
            if not history_data.empty:
                # 重命名列以匹配现有代码
                history_data = history_data.rename(columns={
                    'date': '净值日期',
                    'nav': '单位净值', 
                    'daily_return': '日增长率'
                })
                
                # 显示全部历史数据表格（日期、单位净值、日增长率）
                st.write("全部历史数据:")
                display_data = history_data[['净值日期', '单位净值', '日增长率']].copy()
                display_data['净值日期'] = display_data['净值日期'].dt.strftime('%Y-%m-%d') if isinstance(display_data['净值日期'].iloc[0], pd.Timestamp) else display_data['净值日期']
                st.dataframe(display_data, height=300)
                
                # 使用Plotly绘制历史单位净值折线图（使用按钮切换时间范围）
                if '净值日期' in history_data.columns:
                    history_data['净值日期'] = pd.to_datetime(history_data['净值日期'])
                    # 排序确保数据按时间顺序
                    history_data = history_data.sort_values('净值日期')
                    
                    # 1. 添加时间范围选择器
                    time_range_options = ["近1月", "近3月", "近6月", "近1年", "近3年", "所有"]
                    selected_range = st.radio(
                        "选择时间范围:",
                        options=time_range_options,
                        index=1,  # 默认选择"近3月"
                        horizontal=True
                    )
                    
                    # 2. 数据筛选逻辑
                    max_date = history_data['净值日期'].max()
                    
                    # 根据选择的选项计算起始日期
                    if selected_range == "近1月":
                        start_date = max_date - timedelta(days=30)
                    elif selected_range == "近3月":
                        start_date = max_date - timedelta(days=90)
                    elif selected_range == "近6月":
                        start_date = max_date - timedelta(days=180)
                    elif selected_range == "近1年":
                        start_date = max_date - timedelta(days=365)
                    elif selected_range == "近3年":
                        start_date = max_date - timedelta(days=1095)
                    else:  # "所有"
                        start_date = history_data['净值日期'].min()
                    
                    # 生成筛选后的数据
                    chart_data = history_data[history_data['净值日期'] >= start_date].copy()
                    
                    if chart_data.empty:
                        st.warning("所选时间范围内无数据")
                        # return
                    
                    # 3. 绘制动态图表
                    fig = go.Figure()
                    
                    # 添加单位净值折线
                    fig.add_trace(go.Scatter(
                        x=chart_data['净值日期'],
                        y=chart_data['单位净值'],
                        mode='lines',
                        line=dict(width=2, color='#1f77b4'),  # 专业蓝色
                        name='单位净值',
                        # 在hover信息中包含日增长率
                        hovertemplate=
                            '<b>单位净值:</b> %{y:.4f}<br>' +
                            '<b>日增长率:</b> %{customdata:.2f}%<br>' +
                            '<b>日期:</b> %{x}<extra></extra>',
                        customdata=chart_data['日增长率']  # 将日增长率作为自定义数据传入
                    ))
                    
                    # 添加最新日期的标注
                    latest_date = chart_data['净值日期'].max()
                    latest_value = chart_data[chart_data['净值日期'] == latest_date]['单位净值'].iloc[0]
                    fig.add_annotation(
                        x=latest_date,
                        y=latest_value,
                        text=f"最新: {latest_date.strftime('%Y-%m-%d')}",
                        showarrow=True,
                        arrowhead=1,
                        ax=0,
                        ay=-40,
                        bgcolor="white",
                        bordercolor="black",
                        font=dict(size=10)
                    )
                    
                    # 设置图表标题和轴标签
                    fig.update_layout(
                        title=f'{fund_name}({fund_code}) 历史单位净值 - {selected_range}',
                        xaxis_title='日期',
                        yaxis_title='单位净值',
                        font=dict(size=12),
                        hovermode='x unified',
                        showlegend=False
                    )
                    
                    # 设置x轴格式（隐藏滑块，使用自动缩放）
                    fig.update_xaxes(
                        tickangle=-45,
                        rangeslider_visible=False,  # 隐藏滑块
                        type='date'  # 让Plotly自动处理日期格式
                    )
                    
                    # 设置y轴格式（自动根据数据范围调整）
                    fig.update_yaxes(
                        tickformat=".4f"
                        # 不设置range，让Plotly自动根据数据范围调整Y轴
                    )
                    
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.warning("数据格式不正确，缺少净值日期列")
            else:
                st.warning("暂无历史数据")
        else:
            st.warning("暂无历史数据")
    except Exception as e:
        st.error(f"获取历史数据时出错: {str(e)}")
        
else:
    st.warning("未选择基金，请从持仓页面选择基金查看详情")
    if st.button("⬅️ 返回持仓页面"):
        st.switch_page("pages/portfolio.py")