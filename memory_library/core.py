#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
火山引擎 RTC 语音聊天应用 - 独立版（文件路径基于脚本所在目录）
"""

import json
import os #操作系统接口，用于文件路径操作、环境变量读取、文件存在性检查
import sys #系统相关参数和函数，用于获取脚本路径、判断是否打包成 exe(sys.frozen、sys._MEIPASS)
import time #时间戳生成
import uuid #生成唯一用户 ID
import tempfile #临时文件管理（如果需要），用于存放 WebView 的临时 HTML 文件
import shutil #高级文件操作（如果需要），用于清理临时文件，高级文件操作，用于复制 SDK 文件、删除临时目录
import threading #多线程支持，用于启动后台 HTTP 服务器而不阻塞主线程
import http.server #简易 HTTP 服务器，用于本地托管 HTML 页面供 WebView 加载
import socketserver #TCP/UDP 服务器框架，与 http.server 配合创建 Web 服务器
import requests #HTTP 请求库（第三方但常被视为标准），用于调用火山引擎 API、记忆库 API
import webview #pywebview 库，用于创建桌面应用窗口，嵌入 HTML/JavaScript 前端
import hashlib #哈希算法库，用于 SHA256 签名计算
import hmac #HMAC 算法，用于火山引擎 API V4 签名认证
import struct #二进制数据打包/解包，用于解析 RTC 字幕消息的 TLV（Type-Length-Value）格式
import base64 #Base64 编解码，用于处理签名中的二进制数据
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from collections import defaultdict
"""import jieba
from rank_bm25 import BM25Okapi
"""
# ==================== 情感词汇过滤机制 ====================
# 尝试导入jieba进行分词
try:
    import jieba
    USE_JIEBA = True
except ImportError:
    USE_JIEBA = False
    print("⚠️ jieba未安装，使用简单分词方案")

# 冷词黑名单（缺乏情感温度的背景词）
COLD_WORDS = {
    "天气", "论文", "作业", "会议", "代码", "文档", "项目", 
    "报告", "考试", "deadline", "工作", "任务", "时间", "地点"
}

# 热词白名单（带有高度情感属性和具身行为的实词）
WARM_WORDS = {
    "抱抱", "糖糖", "痛痛", "睡觉", "吃吃", "玩玩", "亲亲", 
    "暖暖", "软软", "香香", "哭哭", "笑笑", "走走", "跑跑",
    "看看", "听听", "说说", "问问", "想想", "要要", "怕怕"
}

# 人物关系词
RELATION_WORDS = {
    "姐姐", "哥哥", "妈妈", "爸爸", "圆宝", "宝宝", "宝贝", "乖乖"
}

# 常用中文词汇字典（用于简单分词方案）
COMMON_CHINESE_WORDS = set([
    # 人物关系
    '妈妈', '爸爸', '哥哥', '姐姐', '妹妹', '弟弟', '爷爷', '奶奶', '外公', '外婆',
    '宝宝', '宝贝', '孩子', '小朋友', '圆宝',
    
    # 生日相关
    '生日', '蛋糕', '蜡烛', '礼物', '气球', '派对', '许愿', '吹蜡烛', '切蛋糕', '唱生日歌',
    '生日帽', '生日蛋糕', '生日礼物',
    
    # 日常物品
    '巧克力', '牛奶', '饼干', '糖果', '水果', '水', '饭', '菜', '汤',
    
    # 常见动物
    '狗狗', '猫猫', '小鸟', '小鱼', '兔子', '熊猫', '老虎', '大象',
    
    # 自然现象
    '太阳', '月亮', '星星', '雨', '云', '风', '雪',
    
    # 动作词汇
    '抱抱', '亲亲', '吃吃', '玩玩', '睡觉', '走走', '看看', '听听', '说说',
    '唱歌', '跳舞', '画画', '写字', '看书', '玩耍', '散步', '跑步',
    
    # 情感表达
    '开心', '快乐', '高兴', '难过', '伤心', '喜欢', '爱', '谢谢', '对不起',
    
    # 时间相关
    '今天', '明天', '昨天', '现在', '刚才', '马上', '一会儿',
    
    # 其他常用词
    '什么', '怎么', '为什么', '哪里', '谁', '多少', '哪个',
    '这', '那', '这里', '那里', '这些', '那些',
    '是', '有', '在', '要', '会', '能', '想', '知道', '看见',
    '一起', '我们', '你们', '他们', '大家',
    '漂亮', '可爱', '好看', '好吃', '好玩',
    '大', '小', '多', '少', '长', '短', '高', '矮', '胖', '瘦',
    '上', '下', '左', '右', '前', '后', '里', '外',
    '一', '二', '三', '四', '五', '六', '七', '八', '九', '十',
    '岁', '天', '月', '年', '个', '只', '条', '本', '件',
])

def _simple_tokenize(text: str) -> List[str]:
    """
    使用大模型进行中文分词（词元级分词）
    优先调用大模型，失败时回退到简单分词方案
    """
    # 先尝试使用大模型分词
    try:
        return _tokenize_with_llm(text)
    except Exception as e:
        print(f"⚠️ 大模型分词失败，使用简单分词方案: {e}")
        return _simple_tokenize_fallback(text)

def _tokenize_with_llm(text: str) -> List[str]:
    """
    使用大模型进行分词
    """
    import dashscope
    from config import QIANWEN_API_KEY
    
    if not QIANWEN_API_KEY:
        raise ValueError("未配置QIANWEN_API_KEY")
    
    dashscope.api_key = QIANWEN_API_KEY
    
    # 构建分词请求
    messages = [
        {"role": "system", "content": "你是一个中文分词专家。请将给定的中文文本分词为词元级词汇（以词为最小单位，不是单个字）。请用空格分隔词汇，不要添加任何其他解释。"},
        {"role": "user", "content": f"请分词：{text}"}
    ]
    
    response = dashscope.Generation.call(
        model="qwen-plus",
        messages=messages,
        result_format='message'
    )
    
    content = response['output']['choices'][0]['message']['content']
    words = [w.strip() for w in content.split() if w.strip()]
    
    # 过滤噪声词
    noise_words = {'周', '午', '上', '关', '键', '词', '的', '是', '在', '有', '和', '了', '我', '你', '他', '她', '它', '这', '那', '个', '些', '么', '都', '就', '也', '很', '还', '要', '会', '可以', '能', '应该', '因为', '所以', '但是', '如果', '虽然', '还是', '或者', '以及', '等等', '显性', '隐性', '记忆', '已保存', '对话', '写入', '库'}
    
    filtered_words = [w for w in words if w not in noise_words and len(w) >= 1]
    
    return filtered_words

def _simple_tokenize_fallback(text: str) -> List[str]:
    """
    改进的简单分词方案（词元级分词）- 作为大模型分词的回退方案
    优先识别完整词汇，而不是拆分成单个字
    """
    # 先清理文本中的结构化噪声
    import re
    cleaned_text = text
    
    # 移除日期时间格式
    cleaned_text = re.sub(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', '', cleaned_text)
    cleaned_text = re.sub(r'\d{4}/\d{2}/\d{2}', '', cleaned_text)
    cleaned_text = re.sub(r'\d{2}:\d{2}:\d{2}', '', cleaned_text)
    
    # 移除结构化标记
    cleaned_text = re.sub(r'关键词:.*?(\||$)', '', cleaned_text)
    cleaned_text = re.sub(r'\[explicit\]', '', cleaned_text)
    cleaned_text = re.sub(r'\[implicit\]', '', cleaned_text)
    cleaned_text = re.sub(r'user_id:.*?(\s|$)', '', cleaned_text)
    cleaned_text = re.sub(r'memory_type:.*?(\s|$)', '', cleaned_text)
    
    # 移除英文字母和纯数字
    cleaned_text = re.sub(r'[a-zA-Z]+', '', cleaned_text)
    cleaned_text = re.sub(r'\d+', '', cleaned_text)
    
    words = []
    i = 0
    text_len = len(cleaned_text)
    
    # 噪声词汇列表（需要过滤）
    noise_words = {'周', '午', '上', '关', '键', '词', '的', '是', '在', '有', '和', '了', '我', '你', '他', '她', '它', '这', '那', '个', '些', '么', '都', '就', '也', '很', '还', '要', '会', '可以', '能', '应该', '因为', '所以', '但是', '如果', '虽然', '还是', '或者', '以及', '等等', '显性', '隐性', '记忆', '已保存', '对话', '写入', '库'}
    
    while i < text_len:
        matched = False
        
        # 优先尝试匹配3字词
        if i + 3 <= text_len:
            candidate = cleaned_text[i:i+3]
            if candidate in COMMON_CHINESE_WORDS:
                if candidate not in noise_words:
                    words.append(candidate)
                i += 3
                matched = True
        
        # 尝试匹配2字词
        if not matched and i + 2 <= text_len:
            candidate = cleaned_text[i:i+2]
            if candidate in COMMON_CHINESE_WORDS:
                if candidate not in noise_words:
                    words.append(candidate)
                i += 2
                matched = True
        
        # 尝试匹配1字（仅当不是中文字符或不在常用词表中）
        if not matched:
            char = cleaned_text[i]
            if '\u4e00' <= char <= '\u9fff':  # 中文字符
                # 过滤掉单字噪声
                if char not in noise_words:
                    words.append(char)
            i += 1
    
    return words

def tokenize_with_filter(text: str, filter_cold: bool = True) -> List[str]:
    """
    分词并过滤词汇
    Args:
        text: 输入文本
        filter_cold: 是否过滤冷词
    Returns:
        过滤后的词汇列表
    """
    if USE_JIEBA:
        words = list(jieba.cut(text))
    else:
        words = _simple_tokenize(text)
    
    # 过滤空字符和空格
    words = [w.strip() for w in words if w.strip()]
    
    # 过滤冷词
    if filter_cold:
        words = [w for w in words if w not in COLD_WORDS]
    
    return words

def extract_emotional_words(words: List[str]) -> List[str]:
    """
    提取情感词汇（热词 + 关系词）
    Args:
        words: 词汇列表
    Returns:
        情感词汇列表
    """
    emotional = []
    for word in words:
        if word in WARM_WORDS or word in RELATION_WORDS:
            emotional.append(word)
    return emotional
# ==================== 路径辅助函数 ====================
def get_basepath_fullfilename(filename: str) -> str:
    """返回脚本所在目录下文件的绝对路径"""
    if getattr(sys, 'frozen', False):
       base = sys._MEIPASS 
    else:
       base = os.path.dirname(__file__) # os.path.abspath(__file__)
    return os.path.join(base, filename)
def load_config():
    default_config = {
        "volcano": {
            "access_key": "",
            "secret_key": "",
            "app_id": "",
            "app_key": "",
            "region": "cn-north-1",
            "service": "rtc"
        },
        "scene": {
            "id": "Custom",
            "welcome_message": "你好！"
        }
    }
    config_path = get_basepath_fullfilename("config.json")
    if not os.path.exists(config_path):
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, ensure_ascii=False, indent=2)
        print(f"✅ 创建默认配置文件: {config_path}")
        print("⚠️ 请编辑配置文件，填写您的火山引擎凭证")
        return default_config
    
    try:
        with open(config_path, 'r', encoding='utf-8-sig') as f:
            config = json.load(f)
        print(f"✅ 加载配置文件: {config_path}")
        return config
    except Exception as e:
        print(f"❌ 加载配置文件失败: {e}，使用默认配置")
        return default_config
CONFIG = load_config()
# ==================== 配置区域 ====================
# 火山引擎账户配置
VOLCANO_CONFIG = CONFIG["volcano"]
SCENE_CONFIG = CONFIG["scene"]
LLM_CONFIG = CONFIG["llm"]
MEMORY_CONFIG= CONFIG["memory"]
# 记忆文件路径（使用绝对路径）
MEMORY_FILE = get_basepath_fullfilename("MEMORY.md")
SOUL_FILE = get_basepath_fullfilename("SOUL.md")
AGENTS_FILE = get_basepath_fullfilename("AGENTS.md")
RTC_SDK_PATH = get_basepath_fullfilename("Web_4.68.1.min.js")

# 音频配置
RATE = 16000
CHANNELS = 1
CHUNK = 1600
User_id = f"user_A"  #{timestamp}_{uuid.uuid4().hex[:8]}
Agent_id = f"agent_A" #{timestamp}
Room_id = f"room_A"  #{timestamp}_{uuid.uuid4().hex[:8]}
Task_id = f"task_A"  #{timestamp}

# 记忆库配置
CONVERSATION_ID = "conversation_001"
# ==================== 火山引擎签名工具 ====================
def hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()

def sha256_hash(msg: str) -> str:
    return hashlib.sha256(msg.encode('utf-8')).hexdigest()

def get_canonical_request(method: str, uri: str, query: str, headers: Dict, body: str) -> str:
    canonical_uri = uri if uri else '/'
    canonical_querystring = query
    signed_headers_list = ['content-type', 'host', 'x-date']
    signed_headers = ';'.join(signed_headers_list)
    canonical_headers = ''
    for header in signed_headers_list:
        if header == 'content-type':
            canonical_headers += f'content-type:{headers["Content-Type"]}\n'
        elif header == 'host':
            canonical_headers += f'host:{headers["Host"]}\n'
        elif header == 'x-date':
            canonical_headers += f'x-date:{headers["X-Date"]}\n'
    payload_hash = sha256_hash(body)
    canonical_request = f"{method}\n{canonical_uri}\n{canonical_querystring}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    return canonical_request

def build_volcano_signature_v4(
    method: str, url: str, headers: Dict[str, str], body: str,
    access_key: str, secret_key: str, region: str, service: str
) -> Dict[str, str]:
    from urllib.parse import urlparse
    parsed_url = urlparse(url)
    host = parsed_url.netloc
    path = parsed_url.path if parsed_url.path else '/'
    query = parsed_url.query
    canonical_request = get_canonical_request(method, path, query, headers, body)
    amz_date = headers['X-Date']
    date_stamp = amz_date[:8]
    credential_scope = f"{date_stamp}/{region}/{service}/request"
    hashed_canonical_request = sha256_hash(canonical_request)
    string_to_sign = f"HMAC-SHA256\n{amz_date}\n{credential_scope}\n{hashed_canonical_request}"
    def sign(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()
    k_date = sign(secret_key.encode('utf-8'), date_stamp)
    k_region = sign(k_date, region)
    k_service = sign(k_region, service)
    k_signing = sign(k_service, "request")
    signature = hmac.new(k_signing, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    authorization = f"HMAC-SHA256 Credential={access_key}/{credential_scope}, SignedHeaders=content-type;host;x-date, Signature={signature}"
    return {'Authorization': authorization}

def call_rtc_api(action: str, version: str, body: Dict[str, Any]) -> Dict[str, Any]:
    method = "POST"
    endpoint = "https://rtc.volcengineapi.com"
    query_params = {"Action": action, "Version": version}
    query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
    url = f"{endpoint}/?{query_string}"
    body_json = json.dumps(body, ensure_ascii=False)
    now = datetime.now(timezone.utc)
    amz_date = now.strftime('%Y%m%dT%H%M%SZ')
    headers = {
        'Content-Type': 'application/json',
        'Host': endpoint.replace('https://', ''),
        'X-Date': amz_date,
    }
    auth_headers = build_volcano_signature_v4(
        method, url, headers, body_json,
        VOLCANO_CONFIG["access_key"], VOLCANO_CONFIG["secret_key"],
        VOLCANO_CONFIG["region"], VOLCANO_CONFIG["service"]
    )
    headers.update(auth_headers)
    print(f"\n🔐 请求信息: URL={url}, Action={action}, Body={body_json[:800]}...")
    try:
        response = requests.post(url, headers=headers, data=body_json.encode('utf-8'), timeout=30)
        print(f"   Response Status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"   Response: {json.dumps(result, ensure_ascii=False)[:800]}...")
            return result
        else:
            print(f"   Error Response: {response.text}")
            return {"error": response.text, "status_code": response.status_code}
    except Exception as e:
        print(f"❌ API调用异常: {e}")
        return {"error": str(e)}

def send_to_long_memory_api(user_text: str, memory_type: str = "implicit"): # 会话记忆
    """发送对话记录到记忆库 API（以分词形式存储）
    
    Args:
        user_text: 文本内容
        memory_type: 记忆类型（"explicit" | "implicit"）
    """
    if not MEMORY_CONFIG["Enable"]:
        return
    
    # 分词处理（以词为单位存储）
    words = tokenize_with_filter(user_text)
    emotional_words = extract_emotional_words(words)
    
    # 如果有情感词汇，优先发送情感词汇
    if emotional_words:
        # 将情感词汇组合成句子，便于记忆库检索
        enhanced_content = f"[{memory_type}] {user_text} | 关键词: {'、'.join(words)} | 情感词: {'、'.join(emotional_words)}"
    else:
        enhanced_content = f"[{memory_type}] {user_text} | 关键词: {'、'.join(words)}"
    
    now_ts = int(time.time() * 1000)
    api_key = MEMORY_CONFIG["api_key"]
    headers = {
        "Authorization": f"Bearer { api_key }",
        "Content-Type": "application/json"
    }
    data = {
             "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'], #需跟火山的记忆库名称一致
             "project_name": "default", #默认
             "conversation_id": CONVERSATION_ID, # 获取Context(检索)时也需要用到
             "messages":[
                {
                   "role": "user",
                   "role_name": "user",
                   "role_id": User_id,
                   "content": enhanced_content, #使用分词增强后的内容
                   "time": now_ts
                },
                # {
                #    "role": "assistant",
                #    "role_name": "assistant",
                #    "role_id": "assistant1",
                #    "content": "",
                #    "time": now_ts
                # }
             ],
             "extract_trigger": {
               "token_count": 1000, # 触发长期记忆抽取的token阈值，默认1000，最大不超过50000
               "wait_timeout": 86400, # 抽取等待超时时间（秒），同一对话未达阈值时超时触发抽取，默认86400秒（1天），最大不超过7天
               "message_count": 1 # 设置为1表示每次都触发长期记忆  #火山Help：当同一个对话ID（conversation_id）：触发长期记忆抽取的消息条数阈值,默认50，最大不超过500
             }
           }
    
    try:
        response = requests.post("https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/session/streaming_write", headers=headers, json=data, timeout=5)
        if response.status_code == 200:
            print(f"✅ 对话已写入记忆库 [{memory_type}]: {user_text[:50]}...")
            print(f"   分词结果: {words}")
            if emotional_words:
                print(f"   情感词汇: {emotional_words}")
        else:
            print(f"❌ 记忆库写入失败: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ 记忆库请求异常: {e}")

def get_event_memory_api(user_text: str): # 检索事件记忆
    if not MEMORY_CONFIG["Enable"]:
        return
    api_key = MEMORY_CONFIG["api_key"]
    headers = {
        "Authorization": f"Bearer { api_key }",
        "Content-Type": "application/json"
    }
    data = {
             "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'], #需跟火山的记忆库名称一致
             "project_name": "default", #默认
             "query": user_text, # 检索关键词：天气、性格、喜好 等
             "filter": 
             {
                "user_id": User_id,
                "memory_type": MEMORY_CONFIG['ProviderParams']['filter']['memory_type'],                  
             },
             "limit": 100, # limit是分页查询参数，含义是本次查询请求最多返回的结果条数
             "time_decay_config":{
               "weight":0.5, # 权重
               "no_decay_period":1 #在设置的时长范围内，所有记忆的时间权重相同，不会随时间推移而衰减；超出该时长的记忆才会按照time_decay_config.weight设置的权重系数进行时间衰减计算
             }   
           }
    
    try:
        response = requests.post("https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/event/search", headers=headers, json=data, timeout=5)
        if response.status_code == 200:
            count = json.loads(response.content.decode('utf-8'))['data']['count']
            result_list = json.loads(response.content.decode('utf-8'))['data']['result_list']  # json.dumps(json.loads(response.content.decode('utf-8'))['data']['result_list'])
            print(f"Viking事件共{count}条")
            for idx, item in enumerate(result_list[:count]):
                original_messages = item['memory_info']['original_messages']
                print(f"Viking事件 {idx+1}: {original_messages}")
            # print(f"✅ 检索记忆库结果({count_str}个): {result_list_str}")
        else:
            #json.loads(response.content.decode('utf-8'))["message"]
            print(f"❌ 检索记忆库失败: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ 记忆库请求异常: {e}")
def get_profile_memory_api(user_text: str): # 检索画像记忆
    if not MEMORY_CONFIG["Enable"]:
        return
    api_key = MEMORY_CONFIG["api_key"]
    headers = {
        "Authorization": f"Bearer { api_key }",
        "Content-Type": "application/json"
    }
    data = {
             "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'], #需跟火山的记忆库名称一致
             "project_name": "default", #默认
             "query": user_text, # 检索关键词：天气、性格、喜好 等
             "filter": 
             {
                "user_id": User_id,
                "memory_type":  ["profile_v1"],                  
             },
             "limit": 100, # limit是分页查询参数，含义是本次查询请求最多返回的结果条数
           }
  
    try:
        response = requests.post("https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/profile/search", headers=headers, json=data, timeout=5)
        if response.status_code == 200:
            count = json.loads(response.content.decode('utf-8'))['data']['count']
            result_list = json.loads(response.content.decode('utf-8'))['data']['result_list']  # json.dumps(json.loads(response.content.decode('utf-8'))['data']['result_list'])
            print(f"Viking画像共{count}条")
            for idx, item in enumerate(result_list[:count]):
                original_messages = item['memory_info']['user_profile']
                print(f"Viking画像 {idx+1}: {original_messages}")
            # print(f"✅ 检索记忆库结果({count_str}个): {result_list_str}")
        else:
            #json.loads(response.content.decode('utf-8'))["message"]
            print(f"❌ 检索记忆库失败: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ 记忆库请求异常: {e}")

# ==================== 云端记忆检索 API（用于自主涌现和模拟说话） ====================

def search_long_memory_api(query: str, top_k: int = 10) -> List[str]:
    """
    搜索云端长期记忆（用于自主涌现）
    
    Args:
        query: 搜索关键词
        top_k: 返回结果数量
        
    Returns:
        相关记忆内容列表
    """
    if not MEMORY_CONFIG["Enable"]:
        print("⚠️ 云端同步未启用")
        return []
    
    api_key = MEMORY_CONFIG["api_key"]
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    data = {
        "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'],
        "project_name": "default",
        "query": query,
        "filter": {
            "user_id": User_id,
            "memory_type": ["event_v1"]
        },
        "limit": top_k,
        "time_decay_config": {
            "weight": 0.5,
            "no_decay_period": 1
        }
    }
    
    try:
        response = requests.post(
            "https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/event/search",
            headers=headers,
            json=data,
            timeout=5
        )
        if response.status_code == 200:
            result = json.loads(response.content.decode('utf-8'))
            count = result['data']['count']
            result_list = result['data']['result_list']
            
            memories = []
            for item in result_list[:count]:
                original_messages = item['memory_info']['original_messages']
                if original_messages:
                    memories.append(original_messages)
            print(f"☁️ 云端搜索完成: 找到 {len(memories)} 条相关记忆")
            return memories
        else:
            print(f"❌ 云端搜索失败: {response.status_code} - {response.text}")
            return []
    except Exception as e:
        print(f"❌ 云端搜索异常: {e}")
        return []

def get_mature_words_from_cloud(min_occurrences: int = 3) -> List[str]:
    """
    从云端获取成熟词汇（用于自主涌现）
    
    Args:
        min_occurrences: 最小出现次数
        
    Returns:
        成熟词汇列表（词元级，非字元级）
    """
    if not MEMORY_CONFIG["Enable"]:
        print("⚠️ 云端同步未启用")
        return []
    
    try:
        # 搜索所有记忆来提取词汇
        api_key = MEMORY_CONFIG["api_key"]
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'],
            "project_name": "default",
            "query": "",  # 空查询获取所有记忆
            "filter": {
                "user_id": User_id,
                "memory_type": ["event_v1"]
            },
            "limit": 200
        }
        
        response = requests.post(
            "https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/event/search",
            headers=headers,
            json=data,
            timeout=5
        )
        
        if response.status_code == 200:
            result = json.loads(response.content.decode('utf-8'))
            result_list = result['data']['result_list']
            
            # 收集所有原始文本
            all_text = ""
            for item in result_list:
                original_messages = item['memory_info']['original_messages']
                if original_messages:
                    all_text += original_messages + " "
            
            # 使用改进的分词方案对所有文本进行分词（词元级）
            tokenized_words = _simple_tokenize(all_text)
            
            # 统计词汇频次
            word_counts = defaultdict(int)
            for word in tokenized_words:
                word_counts[word] += 1
            
            # 筛选成熟词汇
            mature_words = [word for word, count in word_counts.items() if count >= min_occurrences]
            print(f"☁️ 从云端提取成熟词汇: {len(mature_words)} 个")
            return mature_words
        else:
            print(f"❌ 获取成熟词汇失败: {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ 获取成熟词汇异常: {e}")
        return []

def get_cooccurrence_from_cloud(word: str, top_k: int = 5) -> List[tuple]:
    """
    从云端获取词汇的共现词（用于自主涌现）
    
    Args:
        word: 查询词
        top_k: 返回前k个共现词
        
    Returns:
        共现词列表 [(词, 权重), ...]
    """
    if not MEMORY_CONFIG["Enable"]:
        print("⚠️ 云端同步未启用")
        return []
    
    try:
        # 搜索包含该词的记忆
        api_key = MEMORY_CONFIG["api_key"]
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'],
            "project_name": "default",
            "query": word,
            "filter": {
                "user_id": User_id,
                "memory_type": ["event_v1"]
            },
            "limit": 50
        }
        
        response = requests.post(
            "https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/event/search",
            headers=headers,
            json=data,
            timeout=5
        )
        
        if response.status_code == 200:
            result = json.loads(response.content.decode('utf-8'))
            result_list = result['data']['result_list']
            
            # 收集所有包含该词的文本
            all_text = ""
            for item in result_list:
                original_messages = item['memory_info']['original_messages']
                if original_messages:
                    all_text += original_messages + " "
            
            # 使用改进的分词方案进行词元级分词
            tokenized_words = _simple_tokenize(all_text)
            
            # 统计共现词（排除查询词本身和常见噪声词）
            noise_words = {
                # 结构化噪声
                'user_A', 'user', 'user_id', 'memory_type', 'explicit', 'implicit',
                '关键词', '时间', '类型', '内容', 'event_v1', 'collection', 'project',
                # 时间相关
                '周', '午', '上', '下', '今天', '明天', '昨天', '现在', '刚才',
                # 标点符号和格式
                ':', '|', '、', '-', '_', '.', ',', '，', '。', '！', '？', '：', '；',
                # 停用词
                '的', '是', '在', '有', '和', '了', '我', '你', '他', '她', '它', 
                '这', '那', '个', '些', '么', '都', '就', '也', '很', '还', '要', 
                '会', '可以', '能', '应该', '因为', '所以', '但是', '如果', '虽然', 
                '还是', '或者', '以及', '等等',
                # 时间戳格式
                '2026-06-18', '16:55', '16:56', '下午', '周四'
            }
            cooccurrence_counts = defaultdict(int)
            for w in tokenized_words:
                # 过滤噪声词、查询词本身、以及长度为1的单字（除非是重要词汇）
                if w != word and w not in noise_words and (len(w) >= 2 or w in {'圆宝', '哥', '姐', '爸', '妈'}):
                    cooccurrence_counts[w] += 1
            
            # 排序并返回
            cooccurrences = sorted(cooccurrence_counts.items(), key=lambda x: x[1], reverse=True)[:top_k]
            print(f"☁️ '{word}' 的共现词: {cooccurrences}")
            return cooccurrences
        else:
            print(f"❌ 获取共现词失败: {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ 获取共现词异常: {e}")
        return []

def get_recent_words_from_cloud(seconds: int = 300) -> List[str]:
    """
    从云端获取最近使用的词汇（用于自主涌现）
    
    Args:
        seconds: 时间窗口（秒）
        
    Returns:
        最近使用的词汇列表
    """
    if not MEMORY_CONFIG["Enable"]:
        print("⚠️ 云端同步未启用")
        return []
    
    try:
        api_key = MEMORY_CONFIG["api_key"]
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "collection_name": MEMORY_CONFIG['ProviderParams']['collection_name'],
            "project_name": "default",
            "query": "",
            "filter": {
                "user_id": User_id,
                "memory_type": ["event_v1"]
            },
            "limit": 50
        }
        
        # 只有当时间窗口大于1小时时才添加时间衰减配置
        # 避免no_decay_period为0导致API报错
        hours = seconds / 3600
        if hours >= 1:
            data["time_decay_config"] = {
                "weight": 1.0,
                "no_decay_period": int(hours)  # 转换为小时
            }
        
        response = requests.post(
            "https://api-knowledgebase.mlp.cn-beijing.volces.com/api/memory/event/search",
            headers=headers,
            json=data,
            timeout=5
        )
        
        if response.status_code == 200:
            result = json.loads(response.content.decode('utf-8'))
            result_list = result['data']['result_list']
            
            # 收集所有原始文本
            all_text = ""
            for item in result_list:
                original_messages = item['memory_info']['original_messages']
                if original_messages:
                    all_text += original_messages + " "
            
            # 使用改进的分词方案进行词元级分词
            tokenized_words = _simple_tokenize(all_text)
            
            # 过滤噪声词
            noise_words = {
                # 结构化噪声
                'user_A', 'user', 'user_id', 'memory_type', 'explicit', 'implicit',
                '关键词', '时间', '类型', '内容', 'event_v1', 'collection', 'project',
                # 时间相关
                '周', '午', '上', '下', '今天', '明天', '昨天', '现在', '刚才',
                # 标点符号和格式
                ':', '|', '、', '-', '_', '.', ',', '，', '。', '！', '？', '：', '；',
                # 停用词
                '的', '是', '在', '有', '和', '了', '我', '你', '他', '她', '它', 
                '这', '那', '个', '些', '么', '都', '就', '也', '很', '还', '要', 
                '会', '可以', '能', '应该', '因为', '所以', '但是', '如果', '虽然', 
                '还是', '或者', '以及', '等等',
                # 时间戳格式
                '2026-06-18', '16:55', '16:56', '下午'
            }
            
            # 统计词汇频次（过滤噪声词和单字）
            word_counts = defaultdict(int)
            for word in tokenized_words:
                # 过滤噪声词和长度为1的单字（除非是重要词汇）
                if word not in noise_words and (len(word) >= 2 or word in {'圆宝', '哥', '姐', '爸', '妈'}):
                    word_counts[word] += 1
            
            # 按频次排序并返回
            recent_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
            print(f"☁️ 从云端获取最近词汇: {len(recent_words)} 个")
            return [word for word, count in recent_words[:20]]
        else:
            print(f"❌ 获取最近词汇失败: {response.status_code}")
            print(f"   响应内容: {response.content[:200]}")
            # 失败时回退到获取成熟词汇的方法
            print("   回退到获取成熟词汇...")
            return get_mature_words_from_cloud(min_occurrences=1)[:20]
    except Exception as e:
        print(f"❌ 获取最近词汇异常: {e}")
        return []

# ==================== AccessToken 生成 ====================
try:
    from .auth import AccessToken as RTC_Token, PrivSubscribeStream, PrivPublishStream
    RTC_AVAILABLE = True
except ImportError:
    RTC_AVAILABLE = False
    print("⚠️ RTC Token 模块不可用")

def generate_rtc_token(app_id: str, app_key: str, room_id: str, user_id: str) -> str:
    token_obj = RTC_Token(app_id, app_key, room_id, user_id)
    token_obj.add_privilege(PrivSubscribeStream, 0)
    token_obj.add_privilege(PrivPublishStream, int(time.time()) + 3600)
    token_obj.expire_time(int(time.time()) + 24 * 3600)
    return token_obj.serialize()

# ==================== 记忆系统 ====================
def load_markdown_file(filepath: str) -> str:
    """加载 markdown 文件（已传入绝对路径）"""
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                print(f"✅ 加载 {os.path.basename(filepath)}: {len(content)} 字符")
                return content
        except Exception as e:
            print(f"⚠️ 读取 {filepath} 失败: {e}")
    else:
        print(f"⚠️ 未找到 {filepath}")
    return ""
# query = "你知道我最喜欢吃的是什么吗?"  可自定义，或从近期对话中提取
def build_system_prompt(max_chars: int = 8000,query: str = "") -> List[str]:
    sections = []
    soul = load_markdown_file(SOUL_FILE)
    if soul:
        sections.append(f"【核心人格】\n{soul}")
    agents = load_markdown_file(AGENTS_FILE)
    if agents:
        sections.append(f"【智能体能力】\n{agents}")

    sections.append(f"【声纹识别】\n请根据对话中系统自动识别的标签判断身份。\
    如果是 user_me，请用傲娇的语气；如果是 user_xuejie，\
    请用活泼的语气；如果没有身份标签，则使用通用、中立的语气。")
    #memory = load_markdown_file(MEMORY_FILE)
    #memory="";
 
    # entries = load_memory_entries()
    # relevant = retrieve_relevant_memories(query, entries, top_k=8)

    # if relevant:
    #     sections.append(f"【主人喜好等相关记忆】\n" + "\n".join(relevant))

    if not sections:
        return ["你是一个全能的超级助手"]
    full_prompt = "\n\n".join(sections)
    if len(full_prompt) > max_chars:
        print(f"⚠️ Prompt 超长 ({len(full_prompt)} 字符)，截断记忆部分")
        core = "\n\n".join(sections[:10])
        return [core[:max_chars]]
    return [full_prompt]

def save_memory(text: str, category: str = "记忆", memory_type: str = "implicit") -> Dict[str, Any]:
    """
    保存记忆（支持显性/隐性双轨）
    
    Args:
        text: 记忆内容
        category: 记忆类别
        memory_type: 记忆类型（"explicit" 显性记忆 | "implicit" 隐性记忆）
    
    Returns:
        保存结果字典
    """
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        clean_content = text.replace('\n', ' ').replace('\r', '').strip()
        
        # 添加记忆类型标记
        entry = f"- [{timestamp}] [{memory_type}] [{category}] {clean_content}\n"

        with open(MEMORY_FILE, "a", encoding="utf-8") as f:
            f.write(entry)
        
        # 根据记忆类型发送到云端
        send_to_long_memory_api(clean_content, memory_type=memory_type)

        print(f"💾 记忆已保存 [{memory_type}]: {entry[:500]}...")
        return {"success": True, "message": "记忆已保存", "memory_type": memory_type}
    except Exception as e:
        return {"success": False, "message": str(e)}

#用于读取Memory 进行BM25 权重计算做准备
def load_memory_entries():
    entries = []
    with open(MEMORY_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and line.startswith('-'):
                # 提取内容部分（去掉 - [时间] [类别]）
                content = line.split(']', 2)[-1].strip()
                entries.append(content)
    return entries
# 结合问句做权重处理
def retrieve_relevant_memories(query, entries, top_k=5):
    tokenized_corpus = [list(jieba.cut(entry)) for entry in entries]
    bm25 = BM25Okapi(tokenized_corpus)
    tokenized_query = list(jieba.cut(query))
    scores = bm25.get_scores(tokenized_query)
    # 获取 top_k 索引
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
    return [entries[i] for i in top_indices]
# ==================== LLM 客户端（用于结束总结）====================
class LLMClient:
    def __init__(self, config: Dict):
        self.api_key = config.get("api_key", "")
        self.model = config.get("model", "claude-3-5-sonnet-20241022")
        self.max_tokens = config.get("max_tokens", 500)
        self.temperature = config.get("temperature", 0.3)
        raw_url = config.get("base_url", "https://api.anthropic.com")
        self.base_url = raw_url.rstrip('/').rstrip('/v1')
        self.is_anthropic = "anthropic" in self.base_url.lower()
        self.summary_message = config.get("message", "请根据以下完整对话历史，生成一句简洁的总结。要求：总结用户的核心需求、偏好或重要信息；只输出一句话，不超过50字；格式：用户[做了什么/喜欢什么/需要什么]；如果没有值得总结的内容，不输出")
        if self.api_key:
            print(f"✅ LLM 总结客户端已初始化")

    def generate_final_summary(self, conversation_history: List[Dict[str, str]]) -> str:
        if not self.api_key or not conversation_history:
            return ""
        lines = []
        for msg in conversation_history:
            if msg.get('user'):
                lines.append(f"用户: {msg['user']}")
            if msg.get('ai'):
                lines.append(f"AI: {msg['ai']}")
        conversation_text = "\n".join(lines)
        user_prompt = f"请总结以下对话：\n\n{conversation_text}"
        try:
            if self.is_anthropic:
                return self._call_anthropic(self.summary_message, user_prompt)
            else:
                return self._call_openai_compatible(self.summary_message, user_prompt)
        except Exception as e:
            print(f"❌ LLM 总结失败: {e}")
            return ""

    def _call_anthropic(self, system: str, user: str) -> str:
        url = f"{self.base_url}/v1/messages"
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        payload = {"model": self.model, "max_tokens": self.max_tokens, "temperature": self.temperature, "system": system, "messages": [{"role": "user", "content": user}]}
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        content = data.get("content", [])
        if content and len(content) > 0:
            result = content[0].get("text", "").strip()
            return "" if result in ["无", "None", "null", ""] else result
        return ""

    def _call_openai_compatible(self, system: str, user: str) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {"model": self.model, "max_tokens": self.max_tokens, "temperature": self.temperature, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices", [])
        if choices and len(choices) > 0:
            result = choices[0].get("message", {}).get("content", "").strip()
            return "" if result in ["无", "None", "null", ""] else result
        return ""

# ==================== 记忆管理器（实时关键词 + 结束总结）====================
class MemoryManager:
    REALTIME_KEYWORDS = ["喜欢", "爱", "讨厌", "不喜欢", "想", "需要", "是", "在", "工作", "职业", "叫", "名字是", "爱好", "擅长", "害怕", "希望", "记住这", "记住这个"]
    def __init__(self, llm_config: Optional[Dict] = None):
        # self.llm = LLMClient(llm_config) if llm_config and llm_config.get("api_key") else None
        # if self.llm:
        #     print("✅ 结束总结功能已启用")
        print(f"💾 实时记忆已启用，关键词: {self.REALTIME_KEYWORDS[:5]}...")

    def append_memory(self, content: str, category: str = "记忆") -> bool:
        if not content or len(content.strip()) < 3:
            return False
        result = save_memory(content, category)
        return result.get("success", False)

    def check_and_save_realtime(self, user_text: str) -> bool:
        if not user_text:
            return False
        matched = None
        for keyword in self.REALTIME_KEYWORDS:
            if keyword in user_text:
                matched = keyword
                break
        if not matched:
            return False
        idx = user_text.find(matched)
        start = 0
        for i in range(idx - 1, -1, -1):
            if user_text[i] in '。！？，；.!?;,':
                start = i + 1
                break
        end = len(user_text)
        for i in range(idx + len(matched), len(user_text)):
            if user_text[i] in '。！？，；.!?;,':
                end = i
                break
        phrase = user_text[start:end].strip()
        if len(phrase) < 5:
            return False
        return self.append_memory(phrase, "实时记忆")

    def generate_final_summary(self, conversation_history: List[Dict[str, str]]) -> str:
        print("ℹ️ LLM 未配置，跳过结束总结")
        # if not self.llm:
        #     print("ℹ️ LLM 未配置，跳过结束总结")
        #     return ""
        # if not conversation_history:
        #     print("ℹ️ 对话历史为空，跳过总结")
        #     return ""
        # print("🤖 正在生成对话总结...")
        # summary = self.llm.generate_final_summary(conversation_history)
        # if summary:
        #     saved = self.append_memory(summary, "会话总结")
        #     if saved:
        #         print(f"✅ 总结已保存: {summary}")
        #         return summary
        #     else:
        #         print("❌ 总结生成成功但保存失败")
        #         return ""
        # else:
        #     print("ℹ️ 无有效总结生成")
        #     return ""

# ==================== 核心业务类 ====================
class VoiceChatCore:
 
    def __init__(self):
        self.conversation_history = []
        self.is_agent_started = False
        self.start_time = None
        self.app_id = VOLCANO_CONFIG["app_id"]
        self.app_key = VOLCANO_CONFIG["app_key"]
        self.welcome_message = SCENE_CONFIG["welcome_message"]
        llm_config = LLM_CONFIG # 如需总结，请在外部设置
        self.memory = MemoryManager(llm_config)
        # 测试用代码
        # summary_message = llm_config.get("message", "请根据以下完整对话历史，生成一句简洁的总结。要求：总结用户的核心需求、偏好或重要信息；只输出一句话，不超过50字；格式：用户[做了什么/喜欢什么/需要什么]；如果没有值得总结的内容，不输出")
        # user_prompt = f"请总结以下对话：\n\n我喜欢喝咖啡\n我喜欢喝茶"
        # textllm = LLMClient(llm_config)
        # textllm._call_openai_compatible(summary_message,user_prompt)

    def start_agent(self) -> Dict[str, Any]:
        print("启动AI Agent...")
        timestamp = int(time.time())



 

        # # "MCP": [{
        # #     "URL": "填入获取的 MCP Server 地址",
        # #     "Name": "Web_Search",
        # #     "ComfortWords": "正在为您搜索，请稍等。",
        # #     "InterestedTools": ["web_search"]
        # # }],
        # # "SystemMessages": [
        # #     "## 工具调用规则\n `Web_Search`（查询互联网的热点信息）：仅当用户表达了需要查询互联网热点信息的时候调用，你可以通过工具 `web_search` 查询热点信息，且你必须需要从用户的问题中提取 `query`（用户原始问题，必填）作为参数"
        # # ],

        # # "MemoryConfig": {
        # #   "Enable": true, // 必填：设置为 true                            
        # #   "Provider": "volc", // 必填：固定值
        # #   "ProviderParams": {
        # #     "collection_name": "customer_service_memory", // 必填：步骤 1 创建的记忆库名称
        # #     "limit": 3,
        # #     "filter": {
        # #       "user_id": ["current_user_id"], // user_id 和 assistant_id 至少填一个
        # #       // "assistant_id": ["assistant_123"],     
        # #       "memory_type": MEMORY_CONFIG['ProviderParams']['filter']['memory_type'] // 步骤 1 在 Viking 的事件规则定义
        # #     },
        # #     "transition_words": "根据您的历史记录：" // 可选：拼接在记忆前的引导语
        # #   },
        # #   "Score": 0.7 // 置信度阈值：低于该分数的记忆将被丢弃
        # # }

        # # 对话内容：
        # # // 存入 messages 字段的内容示例
        # # [
        # #   {"role": "user", "content": "我想学习如何制作正宗的意大利面。"},
        # #   {"role": "assistant", "content": "没问题！制作意面首先要煮沸一锅水并加入适量的盐。"}
        # # ]

        ## 【在 StartVoiceChat 中注册 MCP 工具】【调用 StartVoiceChat 接口时，在 Config.MemoryConfig 中开启记忆能力。】
        body = {
            "AppId": self.app_id,
            "RoomId": Room_id,
            "TaskId": Task_id,
            "Config": {
                "ASRConfig": {
                    "Provider": "volcano",
                    "ProviderParams": {"Mode": "bigmodel", "StreamMode": 2, "VolcanoASRParameters": "{\"request\":{\"enable_nonstream\":true}}"},
                    "VADConfig": {"SilenceTime": 600},
                    "InterruptConfig": {}
                },
                "LLMConfig": {
                    "Mode": "ArkV3",
                    "ModelName": "deepseek-v3-1-terminus",
                    "MaxTokens": 1024,
                    "Temperature": 0.1,
                    "TopP": 0.3,
                    "SystemMessages": build_system_prompt(),
                    "HistoryLength": 10,
                    "ThinkingType": "disabled",
                    "VisionConfig": {"SnapshotConfig": {}, "StorageConfig": {"TosConfig": {}}},
                },
                "TTSConfig": {
                    "Provider": "volcano_bidirection",
                    "ProviderParams": {"Credential": {"ResourceId": "seed-tts-1.0"}, "VolcanoTTSParameters": "{\"req_params\":{\"speaker\":\"ICL_zh_female_kailangtingting_cs_tob\",\"audio_params\":{\"speech_rate\":0,\"loudness_rate\":0},\"additions\":{\"post_process\":{\"pitch\":0}}}}"}
                },
                "SubtitleConfig": {"DisableRTSSubtitle": False, "SubtitleMode": 0},
                "InterruptMode": 0,
                "FunctionCallingConfig": {},
                "WebSearchAgentConfig": {},
                "MemoryConfig": {
                        "Enable": True,
                        "Provider": "volc",
                        "ProviderParams": {
                            "collection_name": "forget2d",
                            "limit": 8,
                            "filter": {
                                "user_id": ["user_A"],
                                "memory_type": ["event_v1"] 
                            },
                            "transition_words": "根据您的历史记录："
                        }
                   
                },
                "MusicAgentConfig": {}
            },
            "AgentConfig": {
                "TargetUserId": [User_id],
                "UserId": Agent_id,
                "WelcomeMessage": self.welcome_message,
                "Burst": {"Enable": False, "BufferSize": 0, "Interval": 0},
                        "VoicePrint": {
                            "Mode": 2,
                            "IdList": ["20250826****-****da54", "20250826****-****aa61"],
                            "Score": 50
                        }
            }
        }

        body["Config"]["MemoryConfig"]["Enable"] = MEMORY_CONFIG["Enable"]
        body["Config"]["MemoryConfig"]["Provider"] = MEMORY_CONFIG["Provider"]
        body["Config"]["MemoryConfig"]["ProviderParams"]["collection_name"] = MEMORY_CONFIG["ProviderParams"]["collection_name"]
        body["Config"]["MemoryConfig"]["ProviderParams"]["limit"] = MEMORY_CONFIG["ProviderParams"]["limit"]
        body["Config"]["MemoryConfig"]["ProviderParams"]["filter"]["memory_type"] = MEMORY_CONFIG["ProviderParams"]["filter"]["memory_type"]

        body["Config"]["MemoryConfig"]["ProviderParams"]["filter"]["user_id"] = [User_id]
        # body["Config"]["MemoryConfig"]["ProviderParams"]["filter"]["assistant_id"] = Agent_id

        token = generate_rtc_token(self.app_id, self.app_key, Room_id, User_id)

        result = call_rtc_api("StartVoiceChat", "2025-06-01", body)
        if "ResponseMetadata" in result and result["ResponseMetadata"].get("Error"):
            error = result["ResponseMetadata"]["Error"]
            print(f"❌ 启动失败: {error.get('Message')}")
            return {"success": False, "message": error.get("Message")}

        self.is_agent_started = True
        self.start_time = time.time()
        self.conversation_history = []
        return {
            "success": True,
            "message": "AI Agent已启动",
            "welcome_message": self.welcome_message,
            "room_id": Room_id,
            "user_id": User_id,
            "token": token
        }

    def stop_agent(self) -> Dict[str, Any]:
        print("停止AI Agent...")
        summary = ""
        if self.conversation_history:
            summary = self.memory.generate_final_summary(self.conversation_history)
        self.is_agent_started = False

        dismissbody={
            "AppId" : VOLCANO_CONFIG["app_id"],
            "RoomId" : Room_id 
        }
        result = call_rtc_api("DismissRoom", "2020-12-01", dismissbody)
        stopvoicebody = {
               "AppId": VOLCANO_CONFIG["app_id"],
               "RoomId": Room_id,
               "TaskId": Task_id
           }
        result = call_rtc_api("StopVoiceChat", "2025-06-01", stopvoicebody)

        return {"success": True, "message": "AI Agent已停止"}

    def save_conversation(self, user_text: str, ai_text: str) -> Dict[str, Any]:
        if user_text or ai_text:
            self.conversation_history.append({
                "user": user_text,
                "ai": ai_text,
                "time": datetime.now().strftime("%H:%M:%S")
            })
            if len(self.conversation_history) > 50:
                self.conversation_history = self.conversation_history[-30:]
            if user_text:
                self.memory.check_and_save_realtime(user_text)
        return {"success": True, "history_count": len(self.conversation_history)}

    def clear_history(self) -> Dict[str, Any]:
        self.conversation_history = []
        return {"success": True, "message": "本轮对话已清空"}

# ==================== Python 后端 API 封装（供 WebView 调用）====================
class VoiceChatAPI:
    def __init__(self):
        self.core = VoiceChatCore()
        self.current_room_id = ""
        self.current_user_id = ""
        self.current_token = ""

    def get_config(self, *args, **kwargs) -> Dict[str, Any]:
        return {
            "app_id": self.core.app_id,
            "scene_id": SCENE_CONFIG["id"],
            "server_available": True,
            "welcome_message": self.core.welcome_message
        }

    def get_scene_config(self, *args, **kwargs) -> Dict[str, Any]:
        return {"success": True, "config": {
            "app_id": self.core.app_id,
            "room_id": "",
            "user_id": "",
            "token": ""
        }}

    def start_agent(self, *args, **kwargs) -> Dict[str, Any]:
        params = kwargs.get('params', {})
        scene_id = params.get('scene_id', SCENE_CONFIG["id"])
        result = self.core.start_agent()
        if result.get("success"):
            self.current_room_id = result.get("room_id", "")
            self.current_user_id = result.get("user_id", "")
            self.current_token = result.get("token", "")
        return result

    def stop_agent(self, *args, **kwargs) -> Dict[str, Any]:
        return self.core.stop_agent()

    def save_conversation(self, *args, **kwargs) -> Dict[str, Any]:
        user_text = args[0].get('user_text', '')
        ai_text = args[0].get('ai_text', '')
        return self.core.save_conversation(user_text, ai_text)

    def clear_history(self, *args, **kwargs) -> Dict[str, Any]:
        return self.core.clear_history()

    def get_room_info(self, *args, **kwargs) -> Dict[str, Any]:
        return {
            "room_id": self.current_room_id,
            "user_id": self.current_user_id,
            "token": self.current_token
        }

# ==================== SDK 文件检查与 HTML 生成 ====================
def validate_sdk_file(filepath: str) -> tuple:
    if not os.path.exists(filepath):
        return False, f"文件不存在: {filepath}"
    try:
        size = os.path.getsize(filepath)
        if size < 1000:
            return False, f"文件太小 ({size} bytes)"
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        if 'VERTC' not in content:
            return False, "文件内容无效（未找到 VERTC 对象）"
        return True, f"有效 ({size} bytes)"
    except Exception as e:
        return False, f"读取失败: {e}"

def get_html_content() -> str:
    sdk_content = ""
    if os.path.exists(RTC_SDK_PATH):
        with open(RTC_SDK_PATH, 'r', encoding='utf-8') as f:
            sdk_content = f.read()
        print(f"✅ 已读取本地 SDK: {RTC_SDK_PATH}")
    else:
        print(f"❌ SDK文件不存在: {RTC_SDK_PATH}")

    sdk_tag = f"""
    <script>
        window.__VERTC_LOADING__ = true;
        console.log("开始加载本地 SDK...");
    </script>
    <script>{sdk_content}</script>
    <script>
        window.__VERTC_LOADING__ = false;
        if (typeof VERTC !== 'undefined') {{
            console.log("✅ VERTC 已定义，版本:", VERTC.getSdkVersion());
        }} else {{
            console.error("❌ VERTC 未定义");
        }}
    </script>
    """

    window_title = "火山引擎 RTC 语音聊天"
    scene_id = SCENE_CONFIG["id"]

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{window_title}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
        }}
        .container {{
            width: 100%;
            height: 100vh;
            background: white;
            border-radius: 24px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow-y: auto;
            display: flex;
            flex-direction: column;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            text-align: center;
            flex-shrink: 0;
        }}
        .header h1 {{ font-size: 1.5rem; margin-bottom: 8px; }}
        .status {{ font-size: 0.85rem; display: flex; align-items: center; justify-content: center; gap: 8px; }}
        .status-dot {{
            width: 10px; height: 10px; border-radius: 50%;
            background: #94a3b8; transition: all 0.3s;
        }}
        .status-dot.active {{ background: #4ade80; animation: pulse 2s infinite; }}
        @keyframes pulse {{ 0%,100%{{opacity:1}} 50%{{opacity:0.5}} }}
        .server-status {{ font-size: 0.7rem; margin-top: 8px; padding: 4px 8px; background: rgba(0,0,0,0.2); border-radius: 20px; display: inline-block; }}
        .video-area {{
            background: #1e293b;
            height: 180px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .video-placeholder {{ color: #94a3b8; text-align: center; }}
        .chat-area {{
            flex: 1;
            overflow-y: auto;
            padding: 10px;
            background: #385a7c;
        }}
        .message {{ margin-bottom: 16px; display: flex; animation: fadeIn 0.3s ease; }}
        @keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        .message.user {{ justify-content: flex-end; }}
        .message.ai {{ justify-content: flex-start; }}
        .message-content {{
            max-width: 75%;
            padding: 12px 16px;
            border-radius: 18px;
            word-wrap: break-word;
            line-height: 1.5;
        }}
        .user .message-content {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-bottom-right-radius: 4px;
        }}
        .ai .message-content {{
            background: white;
            color: #1e293b;
            border: 1px solid #e2e8f0;
            border-bottom-left-radius: 4px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        }}
        .message-time {{
            font-size: 0.7rem;
            color: #94a3b8;
            margin-top: 4px;
            text-align: center;
        }}
        .control-area {{
            padding: 20px;
            background: white;
            border-top: 1px solid #e2e8f0;
            display: flex;
            gap: 12px;
            flex-shrink: 0;
        }}
        .btn {{
            flex: 1;
            padding: 12px 20px;
            border: none;
            border-radius: 40px;
            font-size: 0.9rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .btn-primary {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }}
        .btn-primary:hover:not(:disabled) {{ transform: translateY(-2px); box-shadow: 0 4px 12px rgba(102,126,234,0.4); }}
        .btn-danger {{ background: #ef4444; color: white; }}
        .btn-danger:hover:not(:disabled) {{ background: #dc2626; }}
        .btn-secondary {{ background: #f1f5f9; color: #475569; }}
        .btn-secondary:hover:not(:disabled) {{ background: #e2e8f0; }}
        .btn:disabled {{ opacity: 0.5; cursor: not-allowed; }}
        .thinking {{ display: inline-flex; gap: 4px; align-items: center; }}
        .thinking span {{
            width: 8px; height: 8px; background: #94a3b8; border-radius: 50%;
            animation: bounce 1.4s infinite;
        }}
        .thinking span:nth-child(2) {{ animation-delay: 0.2s; }}
        .thinking span:nth-child(3) {{ animation-delay: 0.4s; }}
        @keyframes bounce {{ 0%,60%,100%{{transform:translateY(0)}} 30%{{transform:translateY(-10px)}} }}
        .chat-area::-webkit-scrollbar {{ width: 6px; }}
        .chat-area::-webkit-scrollbar-track {{ background: #e2e8f0; border-radius: 3px; }}
        .chat-area::-webkit-scrollbar-thumb {{ background: #94a3b8; border-radius: 3px; }}
        .chat-area::-webkit-scrollbar-thumb:hover {{ background: #667eea; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h3>{window_title}</h3>
            <div class="status">
                <span class="status-dot" id="statusDot"></span>
                <span id="statusText">初始化中...</span>
            </div>
            <div class="server-status" id="serverStatus">检查服务端...</div>
        </div>
        <div class="video-area" style="display:none">
            <div id="localVideo" class="video-placeholder">📹 等待加入房间...</div>
        </div>
        <div class="chat-area" id="chatArea">
            <div class="message ai">
                <div class="message-content">🚀 点击「启动AI助手」开始对话</div>
            </div>
        </div>
        <div class="control-area">
            <button class="btn btn-primary" id="startBtn">🚀 启动AI助手</button>
            <button class="btn btn-danger" id="stopBtn" disabled>⏹️ 停止AI助手</button>
            <button class="btn btn-secondary" id="clearBtn">🗑️ 清空对话</button>
        </div>
    </div>
    {sdk_tag}
    <script>
        let rtcEngine = null, isJoined = false, isAgentStarted = false;
        let roomId = "";
        let userId = "";
        let token = "";
        let currentUserId = "";

        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const clearBtn = document.getElementById('clearBtn');
        const statusText = document.getElementById('statusText');
        const statusDot = document.getElementById('statusDot');
        const serverStatus = document.getElementById('serverStatus');
        const chatArea = document.getElementById('chatArea');
        
        function tlv2String(buffer) {{
            const view = new DataView(buffer);
            let type = '';
            for (let i = 0; i < 4; i++) {{
                const code = view.getUint8(i);
                if (code === 0) break;
                type += String.fromCharCode(code);
            }}
            const length = view.getUint32(4, false);
            const valueBytes = new Uint8Array(buffer, 8, length);
            const value = new TextDecoder('utf-8').decode(valueBytes);
            return {{ type, value }};
        }}

        function addMessage(text, isUser, isThinking = false) {{
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${{isUser ? 'user' : 'ai'}}`;
            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';
            if (isThinking) {{
                contentDiv.innerHTML = '<div class="thinking"><span></span><span></span><span></span></div>';
            }} else {{
                contentDiv.textContent = text;
            }}
            messageDiv.appendChild(contentDiv);
            const timeDiv = document.createElement('div');
            timeDiv.className = 'message-time';
            timeDiv.textContent = new Date().toLocaleTimeString();
            messageDiv.appendChild(timeDiv);
            chatArea.appendChild(messageDiv);
            messageDiv.scrollIntoView({{ behavior: 'smooth', block: 'end' }});
            return messageDiv;
        }}
        
        function updateStatus(text, isActive = false) {{
            statusText.textContent = text;
            if (isActive) statusDot.classList.add('active');
            else statusDot.classList.remove('active');
        }}
        
        async function callPythonAPI(apiName, params = {{}}) {{
            if (window.pywebview && window.pywebview.api) {{
                try {{
                    return await window.pywebview.api[apiName](params);
                }} catch(e) {{
                    console.error('API调用失败:', e);
                    return {{ success: false, message: e.message }};
                }}
            }}
            return {{ success: false, message: "无法调用Python API" }};
        }}
        let activeMessages = {{}};
        async function initRTC() {{
            try {{
                const config = await callPythonAPI('get_config');
                serverStatus.textContent = config.server_available ? '✅ 服务端已连接' : '❌ 服务端未连接';
                let vertc = null;
                for (let i = 0; i < 10; i++) {{
                    if (typeof VERTC !== 'undefined') {{
                        vertc = VERTC;
                        break;
                    }}
                    await new Promise(r => setTimeout(r, 10));
                }}
                if (!vertc) {{
                    addMessage("❌ RTC SDK 加载失败（VERTC 未定义）", false);
                    return false;
                }}
                console.log("VERTC 已定义", Object.keys(vertc));
                if (typeof vertc.createEngine === 'function') {{
                    rtcEngine = vertc.createEngine(config.app_id);
                }} else if (vertc.default && typeof vertc.default.createEngine === 'function') {{
                    rtcEngine = vertc.default.createEngine(config.app_id);
                }} else {{
                    addMessage("❌ 无法找到 createEngine 方法", false);
                    return false;
                }}
                
                rtcEngine.on(VERTC.events.onRoomBinaryMessageReceived, (event) => {{
                    const {{ userId: speakerId, message }} = event;
                    try {{
                        const {{ type, value }} = tlv2String(message);
                        if (type === 'subv') {{
                            const data = JSON.parse(value);
                            const subtitle = data?.data?.[0];
                            if (!subtitle) return;
                            const {{ text, definite, paragraph }} = subtitle;
                            const isSelf = (subtitle.userId === currentUserId);
                            const isAi = !isSelf;
                            let active = activeMessages[speakerId];
                            if (!active) {{
                                const element = addMessage(text, isSelf);
                                active = {{ element, currentText: text, isUser: isSelf }};
                                activeMessages[speakerId] = active;
                            }} else {{
                                    active.element.querySelector('.message-content').textContent = text;
                                    active.currentText = text;
                            }}

                            const isFinal = (definite || paragraph);
                            if (isFinal) {{
                                const memoryKeyword = "记住这个";
                                const idx = text.indexOf(memoryKeyword);
                                callPythonAPI('save_conversation', {{
                                    user_text: isSelf ? active.currentText : '',
                                    ai_text: isSelf ? '' : active.currentText,
                                    is_final: true
                                }});
                                if (idx !== -1 && isSelf) {{
                                    let content = text.substring(idx + memoryKeyword.length).trim();
                                    if (content) addMessage("📝 已记住：" + content, false);
                                }}
                                delete activeMessages[speakerId];
                            }}
                        }}
                    }} catch (err) {{
                        console.error('解析字幕失败', err);
                    }}
                }});
                return true;
            }} catch (error) {{
                console.error('RTC初始化失败:', error);
                addMessage(`❌ RTC初始化失败: ${{error.message}}`, false);
                return false;
            }}
        }}
        
        async function getSceneConfig() {{
            const result = await callPythonAPI('get_scene_config');
            if (result && result.success) {{
                return result.config;
            }}
            return null;
        }}
        
        async function joinRoom() {{
            if (!rtcEngine) await initRTC();
            if (isJoined) return true;
            if (!token) {{
                addMessage("❌ Token 为空，无法加入房间", false);
                return false;
            }}
            try {{
                await rtcEngine.joinRoom(token, roomId, {{ userId: userId }}, {{ isAutoPublish: true, isAutoSubscribeAudio: true }});
                isJoined = true;
                currentUserId = userId;
                updateStatus(`已加入房间`, true);
                addMessage(`✅ 已加入房间: ${{roomId}}`, false);
                await rtcEngine.startAudioCapture();
                addMessage("🎤 麦克风已启用，请说话", false);
                return true;
            }} catch (error) {{
                console.error('加入房间失败:', error);
                addMessage(`❌ 加入房间失败: ${{error.message}}`, false);
                return false;
            }}
        }}
        
        async function startAgent() {{
            if (isAgentStarted) return;
            addMessage("🤖 正在启动AI助手...", false);
            const result = await callPythonAPI('start_agent', {{ scene_id: '{scene_id}' }});
            if (!result || !result.success) {{
                addMessage(`❌ 启动失败: ${{result.message}}`, false);
                return;
            }}
            const roomInfo = await callPythonAPI('get_room_info');
            if (roomInfo && roomInfo.room_id) {{
                roomId = roomInfo.room_id;
                userId = roomInfo.user_id;
                token = roomInfo.token;
            }} else {{
                addMessage("❌ 获取房间信息失败", false);
                return;
            }}
            const joined = await joinRoom();
            if (!joined) {{
                addMessage("❌ 加入房间失败", false);
                return;
            }}
            isAgentStarted = true;
            startBtn.disabled = true;
            stopBtn.disabled = false;
            updateStatus("AI助手运行中", true);
            addMessage(result.welcome_message, false);
        }}
        
        async function stopAgent() {{
            if (!isAgentStarted) return;
            if (!rtcEngine || !isJoined) return;
            try {{
                await rtcEngine.stopAudioCapture();
                addMessage("🎤 麦克风已关闭", false);
            }} catch (e) {{
                addMessage("停止音频采集失败", false);
            }}
            await rtcEngine.unpublishStream(VERTC.MediaType.AUDIO);
            const result = await callPythonAPI('stop_agent');
            if (result && result.success) {{
                isAgentStarted = false;
                startBtn.disabled = false;
                stopBtn.disabled = true;
                updateStatus("已停止", false);
                addMessage("AI助手已停止", false);
            }}
            await rtcEngine.leaveRoom();
            isJoined = false;
            updateStatus("已离开房间", false);
            addMessage("👋 已退出房间", false);
        }}
        
        async function clearChat() {{
            chatArea.innerHTML = '';
            addMessage("对话已清空", false);
            await callPythonAPI('clear_history');
        }}
        
        startBtn.onclick = startAgent;
        stopBtn.onclick = stopAgent;
        clearBtn.onclick = clearChat;
    </script>
</body>
</html>
"""

# ==================== 启动 HTTP 服务器与 WebView ====================
class QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

def start_http_server(directory: str, port: int):
    os.chdir(directory)
    with socketserver.TCPServer(("", port), QuietHTTPHandler) as httpd:
        httpd.serve_forever()

class VoiceChatApp:
    def __init__(self):
        self.api = VoiceChatAPI()
        self.temp_dir = None
        self.server_thread = None

    def start(self):
        # send_to_long_memory_api("爱祖国，爱学习，自学的能力强，理解能力强")
        get_event_memory_api("")
        get_profile_memory_api("")
        print("=" * 60)
        print("🎙️ 火山引擎 RTC 语音聊天应用（独立版）")
        print("=" * 60)

        # 检查SDK文件
        valid, msg = validate_sdk_file(RTC_SDK_PATH)
        if not valid:
            print(f"❌ SDK文件无效: {msg}")
            print("请确保 SDK 文件存在且有效")
            return
        print(f"✅ SDK文件: {RTC_SDK_PATH} ({msg})")

        # 创建临时目录
        self.temp_dir = tempfile.mkdtemp(prefix="rtc_webview_")
        print(f"📁 临时目录: {self.temp_dir}")

        # 复制 SDK 文件
        dest_sdk = os.path.join(self.temp_dir, "Web_4.68.1_index.min.js")
        shutil.copy2(RTC_SDK_PATH, dest_sdk)

        # 生成 HTML 文件
        html_content = get_html_content()
        html_path = os.path.join(self.temp_dir, "index.html")
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        print(f"✅ HTML 文件已生成: {html_path}")

        # 启动 HTTP 服务器
        port = 9090
        self.server_thread = threading.Thread(
            target=start_http_server,
            args=(self.temp_dir, port),
            daemon=True
        )
        self.server_thread.start()
        time.sleep(1)

        url = f"http://localhost:{port}/index.html"
        print(f"🌐 加载页面: {url}")

        webview.create_window(
            title="火山引擎 RTC 语音聊天",
            url=url,
            width=1000,
            height=800,
            resizable=True,
            js_api=self.api
        )
        webview.start(debug=False)

        print("正在清理临时文件...")
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        print("✅ 清理完成")

if __name__ == "__main__":
    app = VoiceChatApp()
    app.start()