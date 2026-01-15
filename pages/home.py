import streamlit as st

# 页面配置
st.set_page_config(page_title="基金量化交易系统", layout="wide")

st.title("🧬 基金量化交易系统")

# 添加欢迎页面内容
st.header("欢迎使用基金量化交易系统")
st.write("这是一个基于AI和风险管理的基金交易辅助系统。")
st.write("主要功能包括：")
st.markdown("""
- 📊 基金数据分析
- 🧠 AI投资建议
- ⚠️ 风险评估
- 💼 持仓管理
""")

st.subheader("使用说明")
st.markdown("""
1. 在左侧导航栏选择需要的功能页面
2. **主页** - 当前页面，项目介绍和使用说明
3. **基金分析** - 对单个基金进行详细分析
4. **持仓管理** - 查看和管理您的基金持仓
""")