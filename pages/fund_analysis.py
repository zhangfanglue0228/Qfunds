import streamlit as st
from modules.data_fetcher import DataFetcher
from modules.ai_strategy import AIStrategy
from modules.risk_control import RiskController
# 新增导入
import pandas as pd
import os
from datetime import datetime, timedelta
import plotly.graph_objects as go
import akshare as ak

# 页面配置
st.set_page_config(page_title="基金分析", layout="wide")

# 初始化模块
fetcher = DataFetcher()
strategy = AIStrategy()
risk_controller = RiskController()

st.title("🧬 基金分析")

# 侧边栏设置
# st.sidebar.header("基金分析设置")
# fund_code = st.sidebar.text_input("基金代码", value="000001")
fund_code = st.text_input("输入基金代码", value="000001")

# 获取基金历史数据
if st.button("获取数据"):
    st.header(f"基金 {fund_code} 分析")
    # 新增：显示基金基本信息（点击获取数据后显示）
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
    
    # 新增：历史数据展示功能（参考fund_detail.py的设计，点击获取数据后显示）
    st.subheader("历史数据")
    try:
        # 使用akshare获取基金历史数据
        history_data = ak.fund_open_fund_info_em(symbol=fund_code, indicator="单位净值走势")
        
        if not history_data.empty:
            # 重命名列名以匹配现有代码逻辑
            history_data = history_data.rename(columns={
                '净值日期': '净值日期',
                '单位净值': '单位净值',
                '日增长率': '日增长率'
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
                    title=f'基金 {fund_code} 历史单位净值 - {selected_range}',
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
    except Exception as e:
        st.error(f"获取基金历史数据时出错: {str(e)}")

# AI策略建议
if st.button("获取AI投资建议"):
    with st.spinner("正在获取AI投资建议..."):
        try:
            # 获取历史数据用于分析
            history_data = fetcher.get_historical_data(fund_code)
            # 获取API Key
            api_key = fetcher.get_config("openai_api_key") or ""
            advice = strategy.get_investment_advice(fund_code, history_data.to_dict('records'), api_key)
            st.subheader("AI投资建议")
            st.markdown(advice)
        except Exception as e:
            st.error(f"获取AI建议失败: {str(e)}")

# 风险控制检查
if st.button("风险评估"):
    with st.spinner("正在进行风险评估..."):
        try:
            history_data = fetcher.get_historical_data(fund_code)
            risk_report = risk_controller.assess_risk(fund_code, history_data.to_dict('records'))
            st.subheader("风险评估报告")
            st.json(risk_report)
        except Exception as e:
            st.error(f"风险评估失败: {str(e)}")


