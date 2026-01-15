import streamlit as st
import os
import sqlite3
from modules.database_manager import DatabaseManager

# 设置页面配置，不再隐藏默认的导航
st.set_page_config(
    page_title="基金量化交易系统",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        'Get Help': None,
        'Report a bug': None,
        'About': None
    }
)

# 初始化数据库
@st.cache_resource
def init_database():
    """初始化SQLite数据库"""
    db_manager = DatabaseManager()
    db_manager.initialize_database()
    return db_manager

# 初始化各模块
if not os.path.exists('data'):
    os.makedirs('data/historical')
    os.makedirs('data/realtime')
    os.makedirs('data/transactions')
    os.makedirs('data/system')
    os.makedirs('data/database')

# 初始化数据库
db_manager = init_database()

# 使用st.navigation来实现原设导航
pages = [
    st.Page("pages/home.py", title="主页"),
    st.Page("pages/fund_analysis.py", title="基金分析"),
    st.Page("pages/portfolio.py", title="持仓管理"),
    st.Page("pages/fund_detail.py", title="基金详情"),
    st.Page("pages/database.py", title="数据库管理"),
    st.Page("pages/settings.py", title="设置"),
    # st.Page("pages/test.py", title="----测试页面----"),
]

pg = st.navigation(pages)
pg.run()