import requests
import json
import time
from datetime import datetime, time as dt_time
import re

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.database_manager import DatabaseManager

class FundRealTimeMonitor:
    def __init__(self):
        # 初始化数据库管理器
        self.db_manager = DatabaseManager()
        self.fund_codes = []
        
        # 交易时间范围
        self.start_time = dt_time(9, 30)  # 9:30
        self.end_time = dt_time(16, 0)    # 16:00
    
    def load_fund_positions(self):
        """从数据库加载基金持仓代码"""
        self.fund_codes = []
        try:
            # 获取所有用户的持仓
            positions = self.db_manager.get_portfolio_positions()
            if positions:
                # 提取所有持仓中的fund_code并进行去重
                fund_codes_set = set()
                for position in positions:
                    if position.get('fund_code'):
                        fund_codes_set.add(position['fund_code'])
                
                self.fund_codes = list(fund_codes_set)
                print(f"已加载 {len(self.fund_codes)} 只基金")
            else:
                print("数据库中没有持仓记录")
        except Exception as e:
            print(f"加载持仓数据出错: {e}")
    
    def fetch_fund_data(self, fund_code):
        """获取单个基金的实时估值数据"""
        url = f"http://fundgz.1234567.com.cn/js/{fund_code}.js"
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                # 解析返回的JavaScript对象
                content = response.text
                # 提取JSON部分
                match = re.search(r'^.*\((.*)\).*$', content)
                if match:
                    json_str = match.group(1)
                    data = json.loads(json_str)
                    return data
            else:
                print(f"获取基金 {fund_code} 数据失败，状态码: {response.status_code}")
        except Exception as e:
            print(f"获取基金 {fund_code} 数据异常: {e}")
        return None
    
    def save_realtime_data(self, fund_code, fund_data, record_time):
        """保存基金实时数据到数据库
        
        Args:
            fund_code: 基金代码
            fund_data: 基金数据字典
            record_time: 记录时间（格式：HH:MM）
        """
        try:
            # 解析API返回的数据
            estimated_nav = float(fund_data['gsz']) if fund_data.get('gsz') else None
            estimated_return = float(fund_data['gszzl']) if fund_data.get('gszzl') else None
            
            # 准备扩展数据
            extra_data = {
                'fund_name': fund_data.get('name'),
                'latest_nav': fund_data.get('dwjz'),
                'estimate_time': fund_data.get('gztime')
            }
            
            # 调用数据库方法插入数据
            result = self.db_manager.insert_realtime_data(
                fund_code=fund_code,
                record_time=record_time,
                estimated_nav=estimated_nav,
                estimated_return=estimated_return,
                extra_data=extra_data
            )
            
            if result is not None:
                print(f"已记录基金 {fund_code} 在 {record_time} 的估值数据")
                return True
            else:
                print(f"记录基金 {fund_code} 数据失败")
                return False
                
        except Exception as e:
            print(f"保存基金 {fund_code} 实时数据时出错: {e}")
            return False
    
    def is_trading_time(self):
        """判断是否在交易时间内"""
        now = datetime.now().time()
        return self.start_time <= now <= self.end_time
    
    def fetch_and_save_historical_data(self, fund_code):
        """获取并保存基金历史估值数据到数据库"""
        try:
            import akshare as ak
            
            # 获取基金历史估值数据
            df = ak.fund_open_fund_info_em(fund_code)
            
            # 按时间倒序排列（从近到远）
            df = df.iloc[::-1]
            
            # 将Akshare返回的中文列名映射为数据库字段名
            historical_data = []
            for _, row in df.iterrows():
                data_item = {
                    'date': row['净值日期'],  # 净值日期 -> date
                    'nav': row['单位净值'],   # 单位净值 -> nav
                    'acc_nav': row['累计净值'],  # 累计净值 -> acc_nav
                    'daily_return': row['日增长率'],  # 日增长率 -> daily_return
                    'extra_data': {
                        'purchase_status': row.get('申购状态', ''),
                        'redemption_status': row.get('赎回状态', '')
                    }
                }
                historical_data.append(data_item)
            
            # 调用数据库方法插入历史数据
            inserted_count = self.db_manager.insert_historical_data(fund_code, historical_data)
            print(f"基金 {fund_code} 的历史数据已保存到数据库，新增/更新 {inserted_count} 条记录")
            
        except ImportError:
            print("akshare库未安装，无法获取历史数据")
        except Exception as e:
            print(f"获取或保存基金 {fund_code} 历史数据时出错: {e}")
    
    def monitor_once(self):
        """执行一轮监控"""
        print(f"\n开始新一轮监控 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 获取当前记录时间，精确到分钟
        record_time = datetime.now().strftime('%H:%M')
        
        # 检查是否为整点，如果是则获取历史数据
        current_minute = datetime.now().minute
        if current_minute == 0:  # 整点时刻
            print("整点时刻，开始获取历史估值数据...")
            for fund_code in self.fund_codes:
                self.fetch_and_save_historical_data(fund_code)
        
        # 监控每只基金的实时数据
        for fund_code in self.fund_codes:
            fund_data = self.fetch_fund_data(fund_code)
            if fund_data and 'gztime' in fund_data:
                self.save_realtime_data(fund_code, fund_data, record_time)
            else:
                print(f"无法获取基金 {fund_code} 的有效数据")
    
    def run(self):
        """主运行函数"""
        print("基金实时估值监控程序启动")
        
        # 首先加载基金持仓
        self.load_fund_positions()
        if not self.fund_codes:
            print("没有可监控的基金")
            return
        
        # 在程序启动监控循环之前，先清空旧的分时数据
        print("清空旧的分时数据...")
        self.db_manager.clear_realtime_data()
        print("分时数据已清空，开始监控循环")
        
        while True:
            # 检查是否在交易时间内
            if self.is_trading_time():
                self.monitor_once()
            else:
                now = datetime.now()
                print(f"非交易时间 - {now.strftime('%Y-%m-%d %H:%M:%S')}")
            
            # 等待到下一分钟
            current_time = time.time()
            sleep_time = 60 - (current_time % 60)
            time.sleep(sleep_time)

if __name__ == "__main__":
    monitor = FundRealTimeMonitor()
    monitor.run()