import openai
import json

class AIStrategy:
    def get_investment_advice(self, fund_code, historical_data, api_key):
        """
        通过OpenAI API获取投资建议
        """
        if not api_key:
            return "请先在配置OpenAI API Key"
        
        # 准备提示词
        prompt = f"""
        你是一位专业的基金投资顾问。基于以下基金{fund_code}的历史净值数据，请提供投资建议。

        历史数据（最近10条）：
        {json.dumps(historical_data[-10:], ensure_ascii=False, indent=2)}

        请分析该基金的风险水平、近期表现，并给出明确的投资建议，包括：
        1. 是否适合投资
        2. 建议的投资金额区间
        3. 风险提示
        4. 投资时机判断

        回答请简洁明了，以Markdown格式输出。
        """
        
        try:
            openai.api_key = api_key
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是一位专业的基金投资顾问"},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            
            advice = response.choices[0].message.content
            return advice
        except Exception as e:
            return f"获取AI建议失败: {str(e)}"