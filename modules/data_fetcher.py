import csv
import os
import random
import requests
import json
from datetime import datetime, timedelta
import pandas as pd
import akshare as ak
from modules.database_manager import DatabaseManager

class DataFetcher:
    def __init__(self):
        self.historical_dir = 'data/historical'
        self.realtime_dir = 'data/realtime'
        self.system_dir = 'data/system'
        self.secrets_file = 'data/secrets.csv'  # 新增secrets文件路径
        
        # 确保目录存在
        for directory in [self.historical_dir, self.realtime_dir, self.system_dir]:
            os.makedirs(directory, exist_ok=True)
        # 确保secrets文件所在目录存在
        os.makedirs(os.path.dirname(self.secrets_file), exist_ok=True)
        
        # 初始化数据库管理器（类变量）
        self.db_manager = DatabaseManager()
    
    
    def get_fund_basic_info(self, fund_code):
        """
        获取基金基本信息
        """
        try:
            # 从数据库获取基金基本信息
            fund_info = self.db_manager.get_fund_basic_info(fund_code)
            if fund_info:
                return {
                    'fund_code': fund_code,
                    'fund_name': fund_info.get('fund_name', ''),
                    'fund_type': fund_info.get('fund_type', ''),
                }
            else:
                return {
                    'error': f"基金 {fund_code} 的基本信息不存在",
                }
                
        except Exception as e:
            print(f"获取基金 {fund_code} 信息失败: {e}")
            
            # 失败时返回错误信息
            return {
                'error': f"获取基金 {fund_code} 信息失败: {e}",
            }


    def get_today_fund_info(self, fund_code):
        """
        根据基金代码获取实时估值
        """
        url = f"http://fundgz.1234567.com.cn/js/{fund_code}.js"
        try:
            response = requests.get(url)
            # 返回的是JSONP格式，需要处理一下
            data_json = response.text.replace("jsonpgz(", "").replace(");", "")
            data = json.loads(data_json)
            
            return {
                    'gsz' : data['gsz'], 
                    'gszzl' : data['gszzl'], 
                    'gztime' : data['gztime']
                }
        except Exception as e:
            print(f"获取数据失败: {e}")
            return None

    
    def get_historical_data(self, fund_code):
        """
        获取基金历史净值数据并存储到数据库
        
        Args:
            fund_code: 基金代码
        """
        try:
            # 从akshare获取基金历史净值数据
            history_data = ak.fund_open_fund_info_em(symbol=fund_code)
            
            if history_data is None or history_data.empty:
                print(f"从akshare获取基金 {fund_code} 历史数据失败: 返回空数据")
                return
            
            # 确保数据按日期倒序排列（最新的在前）
            history_data = history_data.iloc[::-1]
            
            # 获取数据库中已有的最新日期
            query = "SELECT MAX(date) as latest_date FROM fund_historical_data WHERE fund_code = ?"
            result = self.db_manager.execute_query(query, (fund_code,))
            latest_date_in_db = result[0]['latest_date'] if result and result[0]['latest_date'] else None
            
            # 提取符合时间要求的数据
            data_to_insert = []
            for _, row in history_data.iterrows():
                # 解析数据
                date_str = row['净值日期'] if '净值日期' in row else None
                nav = row['单位净值'] if '单位净值' in row else None
                daily_return = row['日增长率'] if '日增长率' in row else None
                
                if not date_str or pd.isna(nav):
                    continue
                
                # 检查是否需要插入（如果数据库中没有该日期或该日期比最新日期新）
                if not latest_date_in_db or str(date_str) > latest_date_in_db:
                    data_to_insert.append((fund_code, date_str, nav, daily_return))
            
            # 使用executemany进行批量插入
            if data_to_insert:
                try:
                    conn = self.db_manager.get_connection()
                    cursor = conn.cursor()
                    cursor.executemany(
                        """INSERT OR REPLACE INTO fund_historical_data 
                           (fund_code, date, nav, daily_return) 
                           VALUES (?, ?, ?, ?)""",
                        data_to_insert
                    )
                    conn.commit()
                    print(f"基金 {fund_code} 历史数据处理完成，新增/更新 {len(data_to_insert)} 条记录")
                except Exception as e:
                    print(f"批量插入基金 {fund_code} 历史数据失败: {e}")
            else:
                print(f"基金 {fund_code} 无需更新历史数据")
                
        except Exception as e:
            print(f"获取基金 {fund_code} 历史数据失败: {e}")
    
    
    def save_secret(self, key, value):
        """
        保存密钥信息到secrets.csv
        """
        # 读取现有secrets
        secrets_data = {}
        if os.path.exists(self.secrets_file):
            with open(self.secrets_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.reader(csvfile)
                next(reader)  # 跳过标题
                for row in reader:
                    secrets_data[row[0]] = row[1]
        
        # 更新密钥
        secrets_data[key] = value
        
        # 写入secrets文件
        with open(self.secrets_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['key', 'value'])
            for k, v in secrets_data.items():
                writer.writerow([k, v])
    
    def get_secret(self, key):
        """
        获取密钥信息
        """
        if not os.path.exists(self.secrets_file):
            return None
            
        with open(self.secrets_file, 'r', encoding='utf-8') as csvfile:
            reader = csv.reader(csvfile)
            next(reader)  # 跳过标题
            for row in reader:
                if row[0] == key:
                    return row[1]
        return None
