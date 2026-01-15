import pandas as pd
import os
import csv
from datetime import datetime
from .data_fetcher import DataFetcher

class PortfolioManager:
    def __init__(self):
        self.transactions_file = 'data/transactions/user_ops.csv'
        self.positions_file = 'data/portfolio/positions.csv'
        self.fetcher = DataFetcher()
        
        # 确保目录存在
        os.makedirs(os.path.dirname(self.positions_file), exist_ok=True)
        
        # 初始化持仓文件
        if not os.path.exists(self.positions_file):
            self._initialize_positions_file()
    
    def _initialize_positions_file(self):
        """初始化持仓文件"""
        with open(self.positions_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([
                'fund_code', 'fund_name', 'amount', 'profit'
            ])
    
    def execute_trade(self, fund_code, fund_name, action, amount, nav):
        """
        执行交易操作
        
        Args:
            fund_code: 基金代码
            fund_name: 基金名称
            action: 操作类型 ('buy' 或 'sell')
            amount: 交易金额
            nav: 交易时的净值
            
        Returns:
            tuple: (success, message)
        """
        try:
            # 计算份额
            shares = amount / nav
            
            # 记录交易
            self._record_transaction(fund_code, action, amount, shares)
            
            # 更新持仓
            self._update_position(fund_code, fund_name, action, shares, nav)
            
            return True, f"{action}操作成功！份额: {shares:.2f}"
        except Exception as e:
            return False, f"交易执行失败: {str(e)}"
    
    def _record_transaction(self, fund_code, action, amount, shares):
        """记录交易"""
        # 创建交易记录目录
        os.makedirs(os.path.dirname(self.transactions_file), exist_ok=True)
        
        # 创建文件和写入表头（如果文件不存在）
        if not os.path.exists(self.transactions_file):
            with open(self.transactions_file, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['timestamp', 'fund_code', 'action', 'amount', 'shares'])
        
        # 添加新记录
        with open(self.transactions_file, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            writer.writerow([timestamp, fund_code, action, amount, shares])
    
    def _update_position(self, fund_code, fund_name, action, shares, nav):
        """更新持仓"""
        positions = []
        position_found = False
        
        # 读取现有持仓
        if os.path.exists(self.positions_file):
            with open(self.positions_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    if row['fund_code'] == fund_code:
                        position_found = True
                        current_shares = float(row['shares'])
                        
                        # 更新份额和成本
                        if action == 'buy':
                            # 买入：增加份额，重新计算平均成本
                            new_shares = current_shares + shares
                            new_cost = (current_shares * float(row['cost_price']) + shares * nav) / new_shares if new_shares > 0 else 0
                            row['shares'] = str(new_shares)
                            row['cost_price'] = str(new_cost)
                        else:
                            # 卖出：减少份额，成本价不变
                            new_shares = current_shares - shares
                            if new_shares < 0:
                                raise ValueError("卖出份额超过持有份额")
                            row['shares'] = str(new_shares)
                    
                    positions.append(row)
        
        # 如果没有找到持仓且是买入操作，则新增持仓
        if not position_found and action == 'buy':
            positions.append({
                'fund_code': fund_code,
                'fund_name': fund_name,
                'shares': str(shares),
                'cost_price': str(nav),
                'current_nav': str(nav),
                'estimated_nav': str(nav),
                'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
        elif not position_found and action == 'sell':
            raise ValueError("无法卖出未持有的基金")
        
        # 写回文件
        with open(self.positions_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['fund_code', 'fund_name', 'shares', 'cost_price', 'current_nav', 'estimated_nav', 'last_updated']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(positions)
    
    def update_positions(self, fund_code, fund_name, amount, profit):
        pass
    
    def get_positions(self):
        """获取所有持仓"""
        # 如果持仓文件不存在，返回空DataFrame
        if not os.path.exists(self.positions_file):
            return pd.DataFrame()
        
        # 读取持仓数据
        positions = pd.read_csv(self.positions_file, dtype={'fund_code': str})
        
        if positions.empty:
            return positions
        
        # 转换数据类型
        positions['amount'] = pd.to_numeric(positions['amount'], errors='coerce')
        positions['profit'] = pd.to_numeric(positions['profit'], errors='coerce')
        
        if positions.empty:
            return positions
        
        # 获取最新的净值数据
        for index, row in positions.iterrows():
            try:
                today_fund_data = self.fetcher.get_today_fund_info(row['fund_code'])
                if today_fund_data:
                    positions.at[index, 'today_rate'] = float(today_fund_data.get('gszzl', 0.0))
            except:
                pass  # 如果获取失败，使用原有数据
        
        # 计算各项指标
        positions['today_profit'] = positions['amount'] * positions['today_rate'] * 0.01  # 今日收益
        positions['total_profit'] = positions['profit']   # 持有收益（不含今日）
        positions['profit_rate'] = (positions['total_profit'] / (positions['amount'] - positions['total_profit']) * 100)  # 收益率
        
        return positions
    
    def add_position(self, fund_code, fund_name, invested_amount, total_profit):
        """
        添加新的基金持仓
        
        Args:
            fund_code (str): 基金代码
            fund_name (str): 基金名称
            invested_amount (float): 投资金额
            total_profit (float): 累积收益
        """
        positions = []
        position_exists = False
        
        # 如果持仓文件已存在，读取现有持仓
        if os.path.exists(self.positions_file):
            with open(self.positions_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    # 如果该基金已存在持仓，更新信息
                    if row['fund_code'] == fund_code:
                        position_exists = True
                        row['fund_name'] = fund_name
                        row['amount'] = str(invested_amount)
                        row['profit'] = str(total_profit)
                    positions.append(row)
        
        # 如果该基金持仓不存在，新增一条记录
        if not position_exists:
            positions.append({
                'fund_code': fund_code,
                'fund_name': fund_name,
                'amount': str(invested_amount),
                'profit': str(total_profit)
            })
        
        # 写回文件
        with open(self.positions_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['fund_code', 'fund_name', 'amount', 'profit']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(positions)

    # def get_position(self, fund_code):
    #     """获取特定基金的持仓"""
    #     positions = self.get_positions()
    #     if positions.empty:
    #         return None
        
    #     position = positions[positions['fund_code'] == fund_code]
    #     if position.empty:
    #         return None
        
    #     return position.iloc[0].to_dict()