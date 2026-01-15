import statistics
import json

class RiskController:
    def assess_risk(self, fund_code, historical_data):
        """
        评估基金风险
        """
        if len(historical_data) < 2:
            return {"error": "数据不足，无法评估风险"}
        
        # 提取每日净值
        navs = [float(item['nav']) for item in historical_data]
        
        # 计算日收益率
        returns = []
        for i in range(1, len(navs)):
            daily_return = (navs[i] - navs[i-1]) / navs[i-1]
            returns.append(daily_return)
        
        # 计算风险指标
        avg_return = statistics.mean(returns) if returns else 0
        volatility = statistics.stdev(returns) if len(returns) > 1 else 0
        max_drawdown = self._calculate_max_drawdown(navs)
        
        # 风险评级
        if volatility < 0.01:
            risk_level = "低风险"
        elif volatility < 0.02:
            risk_level = "中低风险"
        elif volatility < 0.03:
            risk_level = "中等风险"
        else:
            risk_level = "高风险"
        
        return {
            "fund_code": fund_code,
            "average_daily_return": round(avg_return * 100, 4),
            "volatility": round(volatility, 6),
            "max_drawdown": round(max_drawdown * 100, 4),
            "risk_level": risk_level,
            "data_points": len(historical_data)
        }
    
    def _calculate_max_drawdown(self, navs):
        """
        计算最大回撤
        """
        peak = navs[0]
        max_dd = 0
        
        for nav in navs:
            if nav > peak:
                peak = nav
            drawdown = (peak - nav) / peak
            if drawdown > max_dd:
                max_dd = drawdown
                
        return max_dd