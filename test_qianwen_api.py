#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单测试千问API是否正常工作
"""

import dashscope
from config import QIANWEN_API_KEY

# 初始化
dashscope.api_key = QIANWEN_API_KEY

def test_qianwen():
    """测试千问API"""
    try:
        print("🔍 测试千问API...")
        
        messages = [
            {"role": "system", "content": "你是一个可爱的助手。"},
            {"role": "user", "content": "你好，告诉我你是谁？"}
        ]
        
        # 测试多个模型
        models = ["qwen3.7-plus", "qwen-plus-2025-07-28", "qwen3.6-plus"]
        
        for model in models:
            print(f"\n📦 测试模型: {model}")
            try:
                response = dashscope.Generation.call(
                    model=model,
                    messages=messages,
                    result_format='message'
                )
                
                if response is None:
                    print(f"❌ {model} 返回 None")
                    continue
                    
                output = response.get('output', {})
                choices = output.get('choices', [])
                
                if not choices:
                    print(f"❌ {model} 没有返回 choices")
                    continue
                    
                message = choices[0].get('message', {})
                content = message.get('content', '')
                
                if content:
                    print(f"✅ {model} 响应成功: {content[:50]}...")
                else:
                    print(f"❌ {model} 返回空内容")
                    
            except Exception as e:
                print(f"❌ {model} 调用失败: {e}")
                
    except Exception as e:
        print(f"❌ 测试失败: {e}")

if __name__ == "__main__":
    test_qianwen()
