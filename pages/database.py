import streamlit as st
from modules.database_manager import DatabaseManager
import pandas as pd
import os

# 页面配置
st.set_page_config(page_title="数据库管理", layout="wide")

st.title("🗃️ 数据库管理")

# 初始化数据库管理器
db_manager = DatabaseManager()

# 侧边栏操作
st.sidebar.header("数据库操作")

# 数据库初始化
if st.sidebar.button("🔄 初始化数据库"):
    with st.spinner("正在初始化数据库..."):
        if db_manager.initialize_database():
            st.sidebar.success("✅ 数据库初始化成功")
        else:
            st.sidebar.error("❌ 数据库初始化失败")

# 数据库备份
if st.sidebar.button("💾 备份数据库"):
    with st.spinner("正在备份数据库..."):
        backup_path = db_manager.backup_database()
        if backup_path:
            st.sidebar.success(f"✅ 数据库备份成功: {backup_path}")
        else:
            st.sidebar.error("❌ 数据库备份失败")

# 主界面
col1, col2 = st.columns([2, 1])

with col1:
    st.header("数据库信息")
    
    # 获取数据库信息
    db_info = db_manager.get_database_info()
    
    if db_info:
        st.subheader("基本信息")
        
        # 显示数据库路径和大小
        db_size_mb = db_info['database_size'] / (1024 * 1024)
        st.write(f"**数据库路径:** {db_info['database_path']}")
        st.write(f"**数据库大小:** {db_size_mb:.2f} MB")
        
        st.subheader("数据表统计")
        
        # 创建表格显示各表记录数
        table_data = []
        for table, count in db_info['table_counts'].items():
            table_data.append({
                '表名': table,
                '记录数': count
            })
        
        if table_data:
            st.dataframe(pd.DataFrame(table_data))
        else:
            st.info("暂无数据表信息")
        
        # 显示各表详情
        st.subheader("数据表详情")
        
        selected_table = st.selectbox("选择数据表查看详情", db_info['tables'])
        
        if selected_table:
            try:
                # 获取表结构
                conn = db_manager.get_connection()
                cursor = conn.cursor()
                cursor.execute(f"PRAGMA table_info({selected_table})")
                columns_info = cursor.fetchall()
                
                st.write(f"**{selected_table} 表结构:**")
                columns_data = []
                for col in columns_info:
                    columns_data.append({
                        '列名': col[1],
                        '类型': col[2],
                        '是否为主键': '是' if col[5] else '否',
                        '是否可为空': '否' if col[3] else '是'
                    })
                st.dataframe(pd.DataFrame(columns_data))
                
                # 显示表数据预览
                st.write(f"**{selected_table} 数据预览 (前10条):**")
                cursor.execute(f"SELECT * FROM {selected_table} LIMIT 10")
                preview_data = cursor.fetchall()
                
                if preview_data:
                    # 转换为DataFrame
                    columns = [desc[0] for desc in cursor.description]
                    preview_df = pd.DataFrame(preview_data, columns=columns)
                    st.dataframe(preview_df)
                else:
                    st.info("该表暂无数据")
                    
            except Exception as e:
                st.error(f"获取表信息失败: {e}")
    else:
        st.error("无法获取数据库信息")

with col2:
    st.header("数据操作")
    
    # 数据清理操作
    st.subheader("数据维护")
    
    if st.button("🧹 清理历史数据", type="secondary"):
        with st.spinner("正在清理历史数据..."):
            try:
                # 删除超过1年的历史数据
                conn = db_manager.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    DELETE FROM fund_historical_data 
                    WHERE date < date('now', '-1 year')
                """)
                deleted_count = cursor.rowcount
                conn.commit()
                st.success(f"✅ 已清理 {deleted_count} 条历史数据")
            except Exception as e:
                st.error(f"清理失败: {e}")
    
    # 数据统计操作
    st.subheader("数据统计")
    
    if st.button("📊 生成统计报告", type="secondary"):
        with st.spinner("正在生成统计报告..."):
            try:
                conn = db_manager.get_connection()
                
                # 基金数量统计
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM fund_basic_info")
                fund_count = cursor.fetchone()[0]
                
                # 历史数据统计
                cursor.execute("SELECT COUNT(*) FROM fund_historical_data")
                history_count = cursor.fetchone()[0]
                
                # 持仓统计
                cursor.execute("SELECT COUNT(*) FROM portfolio_positions")
                position_count = cursor.fetchone()[0]
                
                # 交易记录统计
                cursor.execute("SELECT COUNT(*) FROM transaction_records")
                transaction_count = cursor.fetchone()[0]
                
                st.success("📊 数据统计报告")
                st.write(f"- 基金数量: {fund_count} 只")
                st.write(f"- 历史数据记录: {history_count} 条")
                st.write(f"- 持仓记录: {position_count} 条")
                st.write(f"- 交易记录: {transaction_count} 条")
                
            except Exception as e:
                st.error(f"生成统计报告失败: {e}")

# 数据库健康检查
st.header("🔍 数据库健康检查")

if st.button("运行健康检查"):
    with st.spinner("正在进行健康检查..."):
        try:
            conn = db_manager.get_connection()
            cursor = conn.cursor()
            
            # 检查数据库完整性
            cursor.execute("PRAGMA integrity_check")
            integrity_result = cursor.fetchone()[0]
            
            # 检查外键约束
            cursor.execute("PRAGMA foreign_key_check")
            foreign_key_result = cursor.fetchall()
            
            # 检查索引
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
            indexes = [row[0] for row in cursor.fetchall()]
            
            st.subheader("健康检查结果")
            
            if integrity_result == "ok":
                st.success("✅ 数据库完整性检查通过")
            else:
                st.error(f"❌ 数据库完整性检查失败: {integrity_result}")
            
            if not foreign_key_result:
                st.success("✅ 外键约束检查通过")
            else:
                st.error(f"❌ 外键约束检查失败: {foreign_key_result}")
            
            st.success(f"✅ 发现 {len(indexes)} 个索引")
            
        except Exception as e:
            st.error(f"健康检查失败: {e}")

# 页面底部信息
st.markdown("---")
st.info("💡 提示: 定期备份数据库可以防止数据丢失。建议在重要操作前进行备份。")