import sqlite3
import os
import pandas as pd
from datetime import datetime
import akshare as ak

class DatabaseManager:
    def __init__(self, db_path="data/database/qfunds.db"):
        """
        数据库管理类
        
        Args:
            db_path: SQLite数据库文件路径
        """
        self.db_path = db_path
        self.connection = None
        
        # 确保数据库目录存在
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    def connect(self):
        """连接到数据库"""
        try:
            self.connection = sqlite3.connect(self.db_path)
            self.connection.row_factory = sqlite3.Row  # 使查询结果可以像字典一样访问
            return True
        except sqlite3.Error as e:
            print(f"数据库连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开数据库连接"""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def initialize_database(self):
        """初始化数据库表结构"""
        if not self.connect():
            return False
        
        try:
            cursor = self.connection.cursor()
            
            # 创建用户表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,     -- 用户ID
                    username TEXT UNIQUE NOT NULL,            -- 用户名
                    display_name TEXT,                        -- 显示名称
                    email TEXT,                              -- 邮箱
                    phone TEXT,                              -- 电话
                    created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 创建时间（本地时间）
                    updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 更新时间（本地时间）
                    extra_data TEXT                          -- 扩展数据（JSON字符串）
                )
            ''')
            
            # 创建基金基本信息表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS fund_basic_info (
                    fund_code TEXT PRIMARY KEY,        -- 基金代码
                    fund_name TEXT NOT NULL,           -- 基金名称
                    fund_type TEXT,                    -- 基金类型
                    fund_company TEXT,                 -- 基金公司
                    establishment_date TEXT,           -- 成立日期
                    fund_scale REAL,                   -- 基金规模（亿元）
                    management_fee REAL,               -- 管理费率
                    custodian_fee REAL,                -- 托管费率
                    fee_rate REAL,                     -- 用户交易费率
                    extra_data TEXT,                   -- 扩展数据（JSON字符串）
                    created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 创建时间（本地时间）
                    updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))   -- 更新时间（本地时间）
                )
            ''')
            
            # 创建基金历史净值表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS fund_historical_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fund_code TEXT NOT NULL,
                    date DATE NOT NULL,
                    nav REAL NOT NULL,  -- 单位净值
                    acc_nav REAL,       -- 累计净值
                    daily_return REAL,  -- 日增长率
                    volume REAL,        -- 成交量
                    extra_data TEXT,    -- 扩展数据（JSON字符串）
                    FOREIGN KEY (fund_code) REFERENCES fund_basic_info (fund_code),
                    UNIQUE(fund_code, date)
                )
            ''')
            
            # 创建持仓信息表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS portfolio_positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,     -- 主键ID
                    user_id INTEGER NOT NULL,                 -- 用户ID
                    fund_code TEXT NOT NULL,                  -- 基金代码
                    fund_name TEXT NOT NULL,                  -- 基金名称
                    amount REAL NOT NULL,                     -- 当前市值
                    shares REAL,                              -- 当前总份额
                    total_profit REAL DEFAULT 0,              -- 累计收益
                    cost_price REAL,                          -- 持仓成本价
                    last_settled_date DATE,                   -- 收益已结算到的日期
                    extra_data TEXT,                          -- 扩展数据（JSON字符串）
                    created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 创建时间（本地时间）
                    updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 更新时间（本地时间）
                    FOREIGN KEY (user_id) REFERENCES users (id),
                    FOREIGN KEY (fund_code) REFERENCES fund_basic_info (fund_code),
                    UNIQUE(user_id, fund_code)
                )
            ''')
            
            # 创建交易记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transaction_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,     -- 主键ID
                    user_id INTEGER NOT NULL,                 -- 用户ID
                    fund_code TEXT NOT NULL,                  -- 基金代码
                    operation_type TEXT NOT NULL,             -- 操作类型：'buy' 或 'sell'
                    amount REAL,                              -- 买入金额（买入时必填）
                    shares REAL,                              -- 卖出份额（卖出时必填）
                    price REAL,                               -- 确认时的净值
                    apply_date DATE NOT NULL,                 -- 用户发起操作的日期
                    status TEXT DEFAULT 'pending',            -- 状态：'pending' 待处理, 'processed' 已处理
                    confirmed_shares REAL,                    -- 确认份额（买入时计算得出）
                    confirmed_amount REAL,                    -- 确认金额（卖出时计算得出）
                    transaction_fee REAL DEFAULT 0,           -- 交易手续费（元）
                    extra_data TEXT,                          -- 扩展数据（JSON字符串）
                    created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),        -- 创建时间（本地时间）
                    FOREIGN KEY (user_id) REFERENCES users (id),
                    FOREIGN KEY (fund_code) REFERENCES fund_basic_info (fund_code)
                )
            ''')
            
            # 检查并添加缺失的列 (Schema Migration)
            try:
                cursor.execute("ALTER TABLE transaction_records ADD COLUMN apply_date DATE DEFAULT (date('now', 'localtime'))")
            except sqlite3.OperationalError:
                pass
                
            try:
                cursor.execute("ALTER TABLE transaction_records ADD COLUMN confirmed_shares REAL")
            except sqlite3.OperationalError:
                pass

            try:
                cursor.execute("ALTER TABLE transaction_records ADD COLUMN confirmed_amount REAL")
            except sqlite3.OperationalError:
                pass
                
            try:
                cursor.execute("ALTER TABLE portfolio_positions ADD COLUMN cost_price REAL")
            except sqlite3.OperationalError:
                pass
                
            try:
                cursor.execute("ALTER TABLE portfolio_positions DROP COLUMN nav")
            except sqlite3.OperationalError:
                pass
                
            try:
                cursor.execute("ALTER TABLE portfolio_positions DROP COLUMN profit_rate")
            except sqlite3.OperationalError:
                pass
            
            # 基金费率表已弃用，不再创建
            # fund_fees table is deprecated and removed from initialization
            
            # 创建实时数据表（支持分时数据存储）
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS fund_realtime_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,     -- 主键ID
                    fund_code TEXT NOT NULL,                  -- 基金代码
                    record_date DATE DEFAULT (date('now', 'localtime')),  -- 记录日期（本地时间）
                    record_time TEXT,                         -- 记录时间（格式：HH:MM）
                    estimated_nav REAL,                       -- 预估净值
                    estimated_return REAL,                    -- 预估收益率（%）
                    extra_data TEXT,                          -- 扩展数据（JSON字符串）
                    update_time TIMESTAMP DEFAULT (datetime('now', 'localtime')),  -- 更新时间（本地时间）
                    FOREIGN KEY (fund_code) REFERENCES fund_basic_info (fund_code),
                    UNIQUE(fund_code, record_date, record_time)  -- 允许每个基金每天存储多条记录
                )
            ''')
            
            # 创建系统配置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_config (
                    config_key TEXT PRIMARY KEY,               -- 配置键名
                    config_value TEXT,                         -- 配置值
                    description TEXT,                          -- 配置描述
                    extra_data TEXT,                           -- 扩展数据（JSON字符串）
                    updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))  -- 更新时间（本地时间）
                )
            ''')
            
            # 初始化基金基础数据
            print("正在从 Akshare 获取基金数据...")
            try:
                df = ak.fund_name_em()
                
                # 数据清洗与转换
                # 只需要：基金代码、基金简称、基金类型
                # 对应表结构：fund_code, fund_name, fund_type
                df_filtered = df[['基金代码', '基金简称', '基金类型']].copy()
                
                # 将 DataFrame 转换为 Python 列表，方便传给 SQL
                data_to_insert = df_filtered.values.tolist()
                
                # 插入基金基础数据
                insert_sql = '''
                    INSERT OR IGNORE INTO fund_basic_info (fund_code, fund_name, fund_type)
                    VALUES (?, ?, ?)
                '''
                
                cursor.executemany(insert_sql, data_to_insert)
                print(f"✅ 成功插入 {len(data_to_insert)} 条基金基础数据")
                
            except Exception as e:
                print(f"⚠️ 基金数据获取失败: {e}")
            
            self.connection.commit()
            print("✅ 数据库初始化成功")
            return True
            
        except sqlite3.Error as e:
            print(f"数据库初始化失败: {e}")
            return False
        finally:
            self.disconnect()
    
    def get_connection(self):
        """获取数据库连接"""
        if not self.connection:
            self.connect()
        return self.connection
    
    def execute_query(self, query, params=None):
        """执行SQL查询"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith('SELECT'):
                return cursor.fetchall()
            else:
                conn.commit()
                return cursor.lastrowid
        except sqlite3.Error as e:
            print(f"SQL执行错误: {e}")
            return None
    
    def insert_fund_basic_info(self, fund_data, extra_data=None):
        """插入基金基本信息
        
        Args:
            fund_data: 基金数据元组 (fund_code, fund_name, fund_type, fund_company, establishment_date, fund_scale, management_fee, custodian_fee)
            extra_data: 扩展数据（字典格式，会自动转换为JSON字符串）
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        query = '''
            INSERT OR REPLACE INTO fund_basic_info 
            (fund_code, fund_name, fund_type, fund_company, establishment_date, fund_scale, management_fee, custodian_fee, extra_data, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, (datetime('now', 'localtime')))
        '''
        return self.execute_query(query, fund_data + (extra_data_json,))
    
    def get_fund_basic_info(self, fund_code):
        """获取基金基本信息"""
        query = "SELECT * FROM fund_basic_info WHERE fund_code = ?"
        result = self.execute_query(query, (fund_code,))
        if result:
            return dict(result[0])
        return None
    
    def create_user(self, username, display_name=None, email=None, phone=None, extra_data=None):
        """创建新用户
        
        Args:
            username: 用户名（唯一）
            display_name: 显示名称
            email: 邮箱（可选，默认为空）
            phone: 电话（可选，默认为空）
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        # 设置默认值
        email = email or ""
        phone = phone or ""
        
        query = '''
            INSERT INTO users (username, display_name, email, phone, extra_data)
            VALUES (?, ?, ?, ?, ?)
        '''
        return self.execute_query(query, (username, display_name, email, phone, extra_data_json))
    
    def get_all_users(self):
        """获取所有用户列表"""
        query = "SELECT * FROM users ORDER BY created_at DESC"
        result = self.execute_query(query)
        if result:
            return [dict(row) for row in result]
        return []
    
    def get_user_by_id(self, user_id):
        """根据ID获取用户信息"""
        query = "SELECT * FROM users WHERE id = ?"
        result = self.execute_query(query, (user_id,))
        if result:
            return dict(result[0])
        return None
    
    def get_user_by_username(self, username):
        """根据用户名获取用户信息"""
        query = "SELECT * FROM users WHERE username = ?"
        result = self.execute_query(query, (username,))
        if result:
            return dict(result[0])
        return None
    
    def update_user(self, user_id, display_name=None, email=None, phone=None, extra_data=None):
        """更新用户信息
        
        Args:
            user_id: 用户ID
            display_name: 显示名称
            email: 邮箱
            phone: 电话
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        query = '''
            UPDATE users 
            SET display_name = ?, email = ?, phone = ?, extra_data = ?, updated_at = (datetime('now', 'localtime'))
            WHERE id = ?
        '''
        return self.execute_query(query, (display_name, email, phone, extra_data_json, user_id))
    
    def delete_user(self, user_id):
        """删除用户（同时删除相关持仓记录）"""
        try:
            # 先删除用户的持仓记录
            delete_positions_query = "DELETE FROM portfolio_positions WHERE user_id = ?"
            self.execute_query(delete_positions_query, (user_id,))
            
            # 再删除用户
            delete_user_query = "DELETE FROM users WHERE id = ?"
            result = self.execute_query(delete_user_query, (user_id,))
            
            # 对于DELETE操作，只要没有异常就认为成功
            return True
        except Exception as e:
            print(f"删除用户失败: {e}")
            return False
    
    def insert_historical_data(self, fund_code, historical_data):
        """插入历史净值数据
        
        Args:
            fund_code: 基金代码
            historical_data: 历史数据列表，每个元素包含 date, nav, acc_nav, daily_return, volume, extra_data 等字段
        """
        query = '''
            INSERT OR REPLACE INTO fund_historical_data 
            (fund_code, date, nav, acc_nav, daily_return, volume, extra_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        
        inserted_count = 0
        for data in historical_data:
            params = (fund_code, data['date'], data['nav'], data.get('acc_nav'), 
                     data.get('daily_return'), data.get('volume'), data.get('extra_data'))
            if self.execute_query(query, params) is not None:
                inserted_count += 1
        
        return inserted_count
    
    def get_historical_data(self, fund_code, limit=None):
        """获取历史净值数据"""
        if limit:
            query = "SELECT * FROM fund_historical_data WHERE fund_code = ? ORDER BY date DESC LIMIT ?"
            result = self.execute_query(query, (fund_code, limit))
        else:
            query = "SELECT * FROM fund_historical_data WHERE fund_code = ? ORDER BY date DESC"
            result = self.execute_query(query, (fund_code,))
        
        if result:
            return [dict(row) for row in result]
        return []
    
    def insert_portfolio_position(self, user_id, fund_code, fund_name, amount, shares=None, total_profit=0, cost_price=None, last_settled_date=None, extra_data=None):
        """插入持仓信息
        
        Args:
            user_id: 用户ID
            fund_code: 基金代码
            fund_name: 基金名称
            amount: 当前市值
            shares: 当前总份额
            total_profit: 累计收益
            cost_price: 持仓成本价
            last_settled_date: 收益已结算到的日期
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        # 精度控制：金额保留2位小数，份额保留4位小数，收益保留2位小数
        amount = round(amount, 2) if amount is not None else None
        shares = round(shares, 4) if shares is not None else None
        total_profit = round(total_profit, 2) if total_profit is not None else None
        cost_price = round(cost_price, 4) if cost_price is not None else None
        
        # 计算成本价（如果未提供）
        if cost_price is None and shares and shares > 0:
            cost_price = (amount - total_profit) / shares
            cost_price = round(cost_price, 4)  # 成本价保留4位小数
        
        query = '''
            INSERT OR REPLACE INTO portfolio_positions 
            (user_id, fund_code, fund_name, amount, shares, total_profit, cost_price, last_settled_date, extra_data, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, (datetime('now', 'localtime')))
        '''
        return self.execute_query(query, (user_id, fund_code, fund_name, amount, shares, total_profit, cost_price, last_settled_date, extra_data_json))
    
    def insert_transaction_record(self, user_id, fund_code, operation_type, amount=None, shares=None, apply_date=None, extra_data=None):
        """插入交易记录
        
        Args:
            user_id: 用户ID
            fund_code: 基金代码
            operation_type: 操作类型 ('buy' 或 'sell')
            amount: 买入金额（买入时必填）
            shares: 卖出份额（卖出时必填）
            apply_date: 申请日期（格式：'YYYY-MM-DD'）
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        # 设置默认申请日期
        if apply_date is None:
            apply_date = datetime.now().strftime('%Y-%m-%d')
        
        query = '''
            INSERT INTO transaction_records 
            (user_id, fund_code, operation_type, amount, shares, apply_date, extra_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        return self.execute_query(query, (user_id, fund_code, operation_type, amount, shares, apply_date, extra_data_json))
    
    def get_portfolio_positions(self, user_id=None):
        """获取持仓信息
        
        Args:
            user_id: 用户ID，如果为None则获取所有用户的持仓
        """
        if user_id:
            query = """
                SELECT p.*, u.username, u.display_name 
                FROM portfolio_positions p
                LEFT JOIN users u ON p.user_id = u.id
                WHERE p.user_id = ?
                ORDER BY p.amount DESC
            """
            result = self.execute_query(query, (user_id,))
        else:
            query = """
                SELECT p.*, u.username, u.display_name 
                FROM portfolio_positions p
                LEFT JOIN users u ON p.user_id = u.id
                ORDER BY p.user_id, p.amount DESC
            """
            result = self.execute_query(query)
        
        if result:
            return [dict(row) for row in result]
        return []
    
    def update_portfolio_position(self, user_id, fund_code, amount=None, shares=None, total_profit=None, profit_rate=None, last_settled_date=None):
        """更新持仓信息
        
        Args:
            user_id: 用户ID
            fund_code: 基金代码
            amount: 持仓金额
            shares: 持有份额
            total_profit: 总收益
            profit_rate: 收益率
            last_settled_date: 最后结算日期
        """
        # 构建动态更新语句
        update_fields = []
        update_values = []
        
        if amount is not None:
            update_fields.append("amount = ?")
            update_values.append(round(amount, 2))  # 金额保留2位小数
        
        if shares is not None:
            update_fields.append("shares = ?")
            update_values.append(round(shares, 4))  # 份额保留4位小数
        
        if total_profit is not None:
            update_fields.append("total_profit = ?")
            update_values.append(round(total_profit, 2))  # 收益保留2位小数
        
        if profit_rate is not None:
            update_fields.append("profit_rate = ?")
            update_values.append(round(profit_rate, 2))  # 收益率保留2位小数
        
        if last_settled_date is not None:
            update_fields.append("last_settled_date = ?")
            update_values.append(last_settled_date)
        
        # 如果没有要更新的字段，直接返回
        if not update_fields:
            return False
        
        # 添加更新时间
        update_fields.append("updated_at = (datetime('now', 'localtime'))")
        
        # 构建完整的SQL语句
        query = f"""
            UPDATE portfolio_positions 
            SET {', '.join(update_fields)}
            WHERE user_id = ? AND fund_code = ?
        """
        
        # 添加WHERE条件参数
        update_values.extend([user_id, fund_code])
        
        return self.execute_query(query, tuple(update_values))
    
    def update_portfolio_position_settled_date(self, user_id, fund_code, settled_date):
        """更新持仓的最后结算日期
        
        Args:
            user_id: 用户ID
            fund_code: 基金代码
            settled_date: 结算日期
        """
        query = '''
            UPDATE portfolio_positions 
            SET last_settled_date = ?, updated_at = (datetime('now', 'localtime'))
            WHERE user_id = ? AND fund_code = ?
        '''
        return self.execute_query(query, (settled_date, user_id, fund_code))
    
    def get_portfolio_summary(self, user_id=None):
        """获取持仓汇总信息
        
        Args:
            user_id: 用户ID，如果为None则获取所有用户的汇总
        """
        if user_id:
            query = """
                SELECT 
                    COUNT(*) as total_positions,
                    SUM(amount) as total_amount,
                    SUM(total_profit) as total_profit,
                    CASE 
                        WHEN SUM(amount) > 0 THEN (SUM(total_profit) / SUM(amount)) * 100 
                        ELSE 0 
                    END as total_profit_rate
                FROM portfolio_positions 
                WHERE user_id = ?
            """
            result = self.execute_query(query, (user_id,))
        else:
            query = """
                SELECT 
                    COUNT(DISTINCT user_id) as total_users,
                    COUNT(*) as total_positions,
                    SUM(amount) as total_amount,
                    SUM(total_profit) as total_profit,
                    CASE 
                        WHEN SUM(amount) > 0 THEN (SUM(total_profit) / SUM(amount)) * 100 
                        ELSE 0 
                    END as total_profit_rate
                FROM portfolio_positions
            """
            result = self.execute_query(query)
        
        if result:
            return dict(result[0])
        return None

    def get_fund_fee(self, fund_code):
        """获取基金费率"""
        query = "SELECT fee_rate FROM fund_basic_info WHERE fund_code = ?"
        result = self.execute_query(query, (fund_code,))
        if result and result[0]['fee_rate'] is not None:
            return result[0]['fee_rate']
        return None

    def set_fund_fee(self, fund_code, fee_rate):
        """设置基金费率"""
        # 更新fund_basic_info表中的fee_rate字段
        query = "UPDATE fund_basic_info SET fee_rate = ?, updated_at = (datetime('now', 'localtime')) WHERE fund_code = ?"
        return self.execute_query(query, (fee_rate, fund_code))

    def add_transaction_record(self, user_id, fund_code, operation_type, amount, shares=None, price=None, status='processed', date=None, transaction_fee=0):
        """添加交易记录"""
        # 如果date为空，使用当前日期
        if date is None:
            from datetime import datetime
            date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
        query = '''
            INSERT INTO transaction_records 
            (user_id, fund_code, operation_type, amount, shares, price, status, apply_date, transaction_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        return self.execute_query(query, (user_id, fund_code, operation_type, amount, shares, price, status, date, transaction_fee))

    def get_pending_transactions(self, user_id=None):
        """获取待处理的交易记录"""
        if user_id:
            query = "SELECT * FROM transaction_records WHERE status = 'pending' AND user_id = ?"
            result = self.execute_query(query, (user_id,))
        else:
            query = "SELECT * FROM transaction_records WHERE status = 'pending'"
            result = self.execute_query(query)
        
        if result:
            return [dict(row) for row in result]
        return []

    def update_transaction_status(self, transaction_id, status, price=None, shares=None):
        """更新交易记录状态"""
        update_fields = ["status = ?"]
        params = [status]
        
        if price is not None:
            update_fields.append("price = ?")
            params.append(price)
        
        if shares is not None:
            update_fields.append("shares = ?")
            params.append(shares)
            
        params.append(transaction_id)
        
        query = f"UPDATE transaction_records SET {', '.join(update_fields)} WHERE id = ?"
        return self.execute_query(query, tuple(params))
    
    def get_fund_nav(self, fund_code, date):
        """获取指定日期的基金净值"""
        query = "SELECT nav FROM fund_historical_data WHERE fund_code = ? AND date = ?"
        result = self.execute_query(query, (fund_code, date))
        if result:
            return result[0]['nav']
        return None

    def delete_portfolio_position(self, user_id, fund_code):
        """删除持仓记录"""
        query = "DELETE FROM portfolio_positions WHERE user_id = ? AND fund_code = ?"
        return self.execute_query(query, (user_id, fund_code))
    
    def insert_transaction_record(self, user_id, fund_code, operation_type, amount, shares=None, price=None, extra_data=None):
        """插入交易记录
        
        Args:
            user_id: 用户ID
            fund_code: 基金代码
            operation_type: 操作类型 ('buy' 或 'sell')
            amount: 交易金额
            shares: 交易份额
            price: 交易价格
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        query = '''
            INSERT INTO transaction_records 
            (user_id, fund_code, operation_type, amount, shares, price, extra_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        return self.execute_query(query, (user_id, fund_code, operation_type, amount, shares, price, extra_data_json))
    
    def get_transaction_records(self, user_id=None, fund_code=None, limit=None, order_by="apply_date DESC"):
        """获取交易记录
        
        Args:
            user_id: 用户ID，如果为None则获取所有用户的交易记录
            fund_code: 基金代码，如果为None则获取所有基金的交易记录
            limit: 限制返回的记录数
            order_by: 排序方式，默认为按交易时间倒序
        
        Returns:
            list: 交易记录列表
        """
        # 构建查询条件
        conditions = []
        params = []
        
        if user_id is not None:
            conditions.append("user_id = ?")
            params.append(user_id)
        
        if fund_code is not None:
            conditions.append("fund_code = ?")
            params.append(fund_code)
        
        # 构建WHERE子句
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        
        # 构建LIMIT子句
        limit_clause = ""
        if limit is not None:
            limit_clause = f"LIMIT {limit}"
        
        query = f"""
            SELECT * FROM transaction_records 
            {where_clause}
            ORDER BY {order_by}
            {limit_clause}
        """
        
        result = self.execute_query(query, tuple(params) if params else None)
        if result:
            return [dict(row) for row in result]
        return []
    
    def update_transaction_record(self, transaction_id, user_id=None, fund_code=None, operation_type=None, 
                                 amount=None, shares=None, price=None, extra_data=None):
        """更新交易记录
        
        Args:
            transaction_id: 交易记录ID
            user_id: 用户ID
            fund_code: 基金代码
            operation_type: 操作类型
            amount: 交易金额
            shares: 交易份额
            price: 交易价格
            extra_data: 扩展数据
        
        Returns:
            bool: 更新是否成功
        """
        # 构建更新字段和参数
        update_fields = []
        update_values = []
        
        if user_id is not None:
            update_fields.append("user_id = ?")
            update_values.append(user_id)
        
        if fund_code is not None:
            update_fields.append("fund_code = ?")
            update_values.append(fund_code)
        
        if operation_type is not None:
            update_fields.append("operation_type = ?")
            update_values.append(operation_type)
        
        if amount is not None:
            update_fields.append("amount = ?")
            update_values.append(amount)
        
        if shares is not None:
            update_fields.append("shares = ?")
            update_values.append(shares)
        
        if price is not None:
            update_fields.append("price = ?")
            update_values.append(price)
        
        if extra_data is not None:
            import json
            extra_data_json = json.dumps(extra_data)
            update_fields.append("extra_data = ?")
            update_values.append(extra_data_json)
        
        # 如果没有需要更新的字段，直接返回成功
        if not update_fields:
            return True
        
        # 添加更新时间
        update_fields.append("apply_date = (datetime('now', 'localtime'))")
        
        # 构建完整的SQL语句
        query = f"""
            UPDATE transaction_records 
            SET {', '.join(update_fields)}
            WHERE id = ?
        """
        
        # 添加WHERE条件参数
        update_values.append(transaction_id)
        
        return self.execute_query(query, tuple(update_values)) is not None
    
    def delete_transaction_record(self, transaction_id):
        """删除交易记录
        
        Args:
            transaction_id: 交易记录ID
        
        Returns:
            bool: 删除是否成功
        """
        query = "DELETE FROM transaction_records WHERE id = ?"
        return self.execute_query(query, (transaction_id,)) is not None
    
    def insert_realtime_data(self, fund_code, record_time, estimated_nav=None, estimated_return=None, extra_data=None):
        """插入实时数据
        
        Args:
            fund_code: 基金代码
            record_time: 记录时间（格式：HH:MM）
            estimated_nav: 预估净值
            estimated_return: 预估收益率
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        query = '''
            INSERT OR REPLACE INTO fund_realtime_data 
            (fund_code, record_date, record_time, estimated_nav, estimated_return, extra_data)
            VALUES (?, (date('now', 'localtime')), ?, ?, ?, ?)
        '''
        return self.execute_query(query, (fund_code, record_time, estimated_nav, estimated_return, extra_data_json))
    
    def get_fund_intraday_data(self, fund_code):
        """查询某只基金当天的所有分时记录，按record_time升序排列（用于前端画图）
        
        Args:
            fund_code: 基金代码
            
        Returns:
            list: 分时数据列表，按时间升序排列
        """
        query = '''
            SELECT record_time, estimated_nav, estimated_return, extra_data
            FROM fund_realtime_data 
            WHERE fund_code = ? AND record_date = (date('now', 'localtime'))
            ORDER BY record_time ASC
        '''
        result = self.execute_query(query, (fund_code,))
        if result:
            return [dict(row) for row in result]
        return []
    
    def clear_realtime_data(self):
        """清空实时数据表，用于每天开始时清空旧的分时数据"""
        query = "DELETE FROM fund_realtime_data"
        return self.execute_query(query)
    
    def set_system_config(self, config_key, config_value, description=None, extra_data=None):
        """设置系统配置
        
        Args:
            config_key: 配置键名
            config_value: 配置值
            description: 配置描述
            extra_data: 扩展数据
        """
        import json
        extra_data_json = json.dumps(extra_data) if extra_data else None
        
        query = '''
            INSERT OR REPLACE INTO system_config 
            (config_key, config_value, description, extra_data)
            VALUES (?, ?, ?, ?)
        '''
        return self.execute_query(query, (config_key, config_value, description, extra_data_json))
    
    def backup_database(self, backup_path=None):
        """备份数据库"""
        if not backup_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"data/database/qfunds_backup_{timestamp}.db"
        
        try:
            if self.connection:
                self.disconnect()
            
            # 复制数据库文件
            import shutil
            shutil.copy2(self.db_path, backup_path)
            print(f"✅ 数据库备份成功: {backup_path}")
            return backup_path
        except Exception as e:
            print(f"数据库备份失败: {e}")
            return None
    
    def get_database_info(self):
        """获取数据库信息"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # 获取表信息
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            # 获取各表记录数
            table_counts = {}
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                table_counts[table] = cursor.fetchone()[0]
            
            # 获取数据库文件大小
            db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            
            return {
                'tables': tables,
                'table_counts': table_counts,
                'database_size': db_size,
                'database_path': self.db_path
            }
        except Exception as e:
            print(f"获取数据库信息失败: {e}")
            return None

# 测试函数
if __name__ == "__main__":
    db_manager = DatabaseManager()
    if db_manager.initialize_database():
        print("数据库初始化测试成功")
        
        # 测试插入示例数据
        sample_fund = ('000001', '示例基金', '股票型', '示例基金公司', '2020-01-01', 1000000000, 0.015, 0.0025)
        db_manager.insert_fund_basic_info(sample_fund)
        
        # 测试查询
        fund_info = db_manager.get_fund_basic_info('000001')
        print(f"查询结果: {fund_info}")
        
        # 获取数据库信息
        db_info = db_manager.get_database_info()
        print(f"数据库信息: {db_info}")
    else:
        print("数据库初始化测试失败")