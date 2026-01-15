import streamlit as st
from modules.data_fetcher import DataFetcher

# 页面配置
st.set_page_config(page_title="系统设置", layout="wide")

# 初始化模块
fetcher = DataFetcher()

st.title("⚙️ 系统设置")

# API密钥设置 - 使用下拉选择框选择API类型
st.header("API密钥配置")

# 定义API类型选项
api_options = {
    "OpenAI": "openai_api_key",
    "DeepSeek": "deepseek_api_key",
    "通义千问(Qwen)": "qwen_api_key",
    "SiliconFlow": "siliconflow_api_key"
}

# 用户通过下拉框选择API类型
selected_api_name = st.selectbox("选择API类型", list(api_options.keys()))
selected_api_key = api_options[selected_api_name]

# 获取当前选中API的密钥值
current_key = fetcher.get_secret(selected_api_key) or ""
new_api_key = st.text_input(f"API Key", value=current_key, type="password", 
                           help=f"输入您的{selected_api_name} API Key以启用AI功能")

if st.button("保存"):
    if new_api_key != current_key:
        fetcher.save_secret(selected_api_key, new_api_key)
        st.success(f"{selected_api_name} API Key已保存！")
    else:
        st.info("未检测到更改")

# 其他设置项可以在这里添加
st.header("其他设置")
st.info("更多设置选项将在后续版本中添加...")