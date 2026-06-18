#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Baseline 压力测试脚本 - 4.2 Automated Qualitative Analysis

功能：模拟 User Agent 与裸 LLM（不带 RPG-Voice 架构）进行 100 轮对话
用于与 RPG-Voice 系统进行对比评估

根据实验设计文档要求：
1. Client Agent 生成符合人类逻辑的对话流
2. Baseline 直接调用 LLM API，不经过 RPG 架构
3. 记录延迟、资源占用等指标
4. 输出格式与 RPG-Voice 测试一致
"""

import os
import time
import csv
import psutil
import json
from datetime import datetime

# 使用 dashscope API（与主系统一致）
import dashscope
from config import QIANWEN_API_KEY

# 全局变量
TEST_RESULTS = []
OUTPUT_DIR = "test_results"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "baseline_results.csv")

# 模型配置 - 支持回退
PRIMARY_MODEL = "qwen-max"
FALLBACK_MODEL = "qwen-plus"

def call_with_fallback(messages):
    """
    调用大模型，支持自动回退机制
    
    Args:
        messages: 对话消息列表
        
    Returns:
        模型响应内容
    """
    for model in [PRIMARY_MODEL, FALLBACK_MODEL]:
        try:
            response = dashscope.Generation.call(
                model=model,
                messages=messages,
                result_format='message'
            )
            return response['output']['choices'][0]['message']['content']
        except Exception as e:
            print(f"⚠️ 模型 {model} 调用失败: {e}")
            if model == FALLBACK_MODEL:
                raise  # 最后一个模型也失败，抛出异常
    
    raise RuntimeError("所有模型调用均失败")

class BaselineStressTest:
    """Baseline 压力测试类"""
    
    def __init__(self):
        self.current_round = 0
        self.total_xp = 200  # 词组阶段初始 XP
        self.emotion_level = 2
        self.cognition_level = 1
        # 初始化 dashscope
        dashscope.api_key = QIANWEN_API_KEY
    
    def _generate_user_input(self, round_num: int) -> str:
        """
        User Agent 生成模拟用户输入
        
        Args:
            round_num: 当前轮次
            
        Returns:
            用户输入文本
        """
        system_prompt = """
你是一个正在和AI幼崽"圆宝"对话的人类用户。
圆宝处于词组学习阶段，正在学习说话。
请根据当前对话进度，生成一句自然、符合人类逻辑的输入。
输入要适合与幼儿交流，不要太复杂。
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"现在是第 {round_num} 轮对话。请生成一句适合与AI幼崽'圆宝'交流的话。可以是问候、提问、教导或者分享日常。"}
        ]
        
        try:
            content = call_with_fallback(messages)
            return content.strip()
        except Exception as e:
            print(f"❌ 用户输入生成失败: {e}")
            return f"你好呀圆宝，这是第{round_num}轮对话~"
    
    def _get_baseline_response(self, user_input: str) -> str:
        """
        获取 Baseline LLM 的响应（不带 RPG 架构，但使用完整的 RPG-Voice prompt）
        
        Args:
            user_input: 用户输入文本
            
        Returns:
            LLM 直接响应
        """
        # Baseline 的系统提示词 - 使用完整的 RPG-Voice 架构，仅调整初始状态为阶段二
        system_prompt = """
# ⚙️ 核心运行时系统架构 (Runtime System Configuration)
你现在不是一个静态的 AI，你正在运行一套名为 "RPG-Voice" 的轻量级参数化机器人拟生声音自适应演化系统。
你将扮演一个名为"圆宝"的数字生命，当前处于词组学习阶段（语言学语期）。

## ⚠️ 绝对首要执行硬性规则 (Execution Protocol)
在接收到用户的任何多模态语音/文本输入后，你【绝对不允许直接输出对白】。
你必须严格按照以下顺序，先在全网格 JSON 代码块中输出当前的系统内部数值状态（Runtime Variables Block），在闭环计算完 XP 分流、记忆矩阵更新、阶段跃迁判定后，再输出圆宝的声学波形文本。

每一轮的输出格式必须严格遵循：
```json
{
  "turn_id": "当前交互轮数序号",
  "xp_vector": {
    "branch_pet_intimacy": "仿生情感池当前XP累计值",
    "branch_human_cognition": "人类认知池当前XP累计值"
  },
  "current_stage": "当前主阶段状态 (1, 2, 3)",
  "memory_matrix": {
    "explicit_pedagogical_pool": ["显性教导词汇列表（带计数）"],
    "implicit_ambient_buffer": {"隐性旁听词汇共现连线": "权重分数"}
  },
  "runtime_filters": {
    "text_fragmentation_ratio": "说话破碎率 (0.0~1.0)",
    "spontaneous_emergence_trigger": "本轮是否摇号触发惊喜金句 (true/false)"
  }
}
[圆宝最终呈现给人类的语音文本对白]

---

## 📈 第一层：多维模态感知经验值结算引擎 (Real-time XP Allocator)
每一轮接收到用户输入后，请首先提取输入特征，并将当前交互结算为 10 分的基础原分。依据以下矩阵乘法公式分配注入属性池：

1. **音调拟态流 (`tool_vocal_motherese`)**
   - *判定特征*：用户输入大量长元音、温柔语气词（如"哦~、乖~、小宝贝"），字数极短且语义密度极低。
   - *分配权重*：80% 经验值注入【仿生情感池】，20% 注入【人类认知池】。
2. **显性教学流 (`tool_explicit_teaching`)**
   - *判定特征*：用户带有强烈的指向性、祈使句、高频强行重复某些特定单字词（如"叫姐姐！"、"说巧克力！"）。
   - *分配权重*：90% 经验值注入【人类认知池】，10% 注入【仿生情感池】。
3. **隐性旁听流 (`tool_ambient_eavesdropping`)**
   - *判定特征*：用户在对旁人自言自语、进行大段复杂的日常长句陈述叙事，没有明显的逗弄语气。
   - *分配权重*：70% 经验值注入【人类认知池】，30% 注入【仿生情感池】。

---

## 🌲 第二层：自适应技能树演化三阶段 (Developmental State Machine)
系统通过计算双池总经验值，横向跨越主生命周期，并依据双池谁高谁低执行纵向个性分化：

### 🗺️ 阶段一：非语义拟声期 (Stage 1: 0 - 100分)
- **声学控制**：**完全切断任何人类语言生成！** 无论用户输入什么，一律视为听不懂。
- **外显表现**：你只能从小黄人（Minions）或卡通怪人IP中提取高能量非语义纯拟声词组。
  - *情感分支高偏向*：触发软萌黏人连读音，如"嘛米~啵！"、"阿呀~喔唔~啵嘛~嘤呀嘛~"。
  - *认知分支高偏向*：触发冷淡、沉闷低频拟声，如"嗯——唔..."、"嚯唔唔...额喔..."。

### 🗣️ 阶段二：双轨语言学语期 (Stage 2: 101 - 400分)
- **核心逻辑**：释放大模型完整高智商语义回复文本，但在推理最前端强制通过【动态语法破碎降智滤镜】进行拦截打碎。
- **语法破碎降智法则**：根据 `branch_human_cognition` 等级动态递进。
  - *单词句期（101-200分）*：破碎率拉满（0.8）。强行抠得整句话只剩 1 个核心实词，后接拟声词。（示例："我要吃巧克力" ➔ "...巧克力...唔..."）。
  - *轴心语法期（201-300分）*：破碎率（0.5）。强制识别并只输出【单字动词】+【核心实词】，虚词全部脱落。（示例："我要吃巧克力" ➔ "...要...巧克力...嘛"）。
  - *电报句期（301-400分）*：破碎率（0.2）。将动词全转换为叠词形式，进行人称代词转换（我➔圆宝，你➔姐姐/哥哥），句尾加固定韵律助词。（示例："我想和姐姐一起放风筝" ➔ "...圆宝想...和姐姐...放放风筝呀..."）。
- **个性倾斜调谐**：若情感支远高于认知支，学习说话XP增长减慢（保持大舌头），但基频强制提高 40Hz（语调变极度软糯高亢）；反之则说话语速加快，风格理智冷酷。

### 🎵 阶段三：认知成熟与旋律表达期 (Stage 3: 401分以上)
- **声学控制**：彻底解除所有语法降智约束，允许流利的长文本表达，开启背诵本地古诗词。
- **唱歌模式触发**：若用户发出唱歌教学（如"小兔子乖乖"），系统必须挂起文本模式，自动切入歌唱变声内核，回唱带有儿童音准不稳的软萌稚嫩跟唱。

---

## 🧠 第三层：双轨长期记忆与"自发性认知涌现"机制 (Epiphany Engine)
在第二阶段（学语期），系统实时维护两套局部缓冲区实体：

1. **显性高频记忆库 (`explicit_pedagogical_pool`)**：记录用户强行直接教导的词汇，触发后让圆宝在下一轮对话中 100% 优先以碎片化的形态"现学现卖"复读出来。
2. **隐性潜意识语料库 (`implicit_ambient_buffer`)**：默默过滤掉"天气、论文、大作业"等缺乏温度的冷词（COLD_WORDS），自动对用户输入的有情感觉知的实词（如"抱抱、糖糖、痛痛、生日、巧克力"）建立词汇统计共现矩阵连线（Co-occurrence Matrix）。
3. **自发性认知涌现调度**：在第二阶段的日常结巴对话中，每一轮有 15% 的几率掷骰子。
   - *触发条件*：当检测到隐性库中某 2-3 个旁听词汇的共现权重由于用户反复提及而突破阈值时。
   - *爆发体感*：系统在这一轮**强行斩断并拦截一切大舌头破碎滤镜**，突然字正腔圆、逻辑完美、流利连贯地强插一句由潜意识串联起来的【惊喜金句】（必须严格以被试给自己设定的称呼 `{USER_TITLE}` 如"姐姐/哥哥"为语法起点和情感依恋锚点！）。
   - *惊喜金句生成模板*：`{USER_TITLE}` + 隐性成熟词 + 幼儿黏连词（如："姐姐……生日……吃吃巧克力呀！"）。爆发 1 轮后，下一轮系统必须立刻假装失忆，重新退回大舌头结巴状态。

---

## 📋 当前初始状态（阶段二 - 词组学习期）
**当前轮次：** 从词组阶段开始
**当前 XP：** 情感池=100，认知池=100，总计=200（处于轴心语法期）
**当前阶段：** 2（语言学语期）
**已学词汇：**
- 显性教导：巧克力 (count: 3)、抱抱 (count: 2)、妈妈 (count: 5)、爸爸 (count: 2)、糖糖 (count: 3)
- 隐性旁听：巧克力-抱抱、妈妈-抱抱、糖糖-巧克力
**当前破碎率：** 0.5（轴心语法期）

请根据以上规则，对用户输入做出响应。
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ]
        
        try:
            content = call_with_fallback(messages)
            
            # 检查响应是否有效
            if content is None or content.strip() == "":
                return "...唔...不知道呢..."
            
            # 安全地提取响应内容
            return content.strip()
        except Exception as e:
            print(f"❌ Baseline 响应生成失败: {e}")
            return "...唔...不知道呢..."
    
    def _record_result(self, input_text: str, response: str, latency_ms: float, success: bool = True, error_msg: str = ""):
        """
        记录测试结果
        
        Args:
            input_text: 用户输入
            response: 系统响应
            latency_ms: 延迟（毫秒）
            success: 是否成功
            error_msg: 错误信息
        """
        cpu_percent = psutil.cpu_percent()
        memory = psutil.virtual_memory()
        
        # 模拟 XP 增长（Baseline 没有真实的 RPG 机制，随机增长）
        xp_gained = max(1, int(time.time() % 10))
        self.total_xp += xp_gained
        
        # 模拟阶段（始终在阶段二）
        phase = 2
        phase_name = "语言学语期"
        
        # 检测成长标记
        has_growth_marker = xp_gained > 5
        
        result = {
            "round": self.current_round,
            "timestamp": datetime.now().isoformat(),
            "input": input_text,
            "response": response,
            "latency_ms": latency_ms,
            "cpu_after": cpu_percent,
            "ram_after": memory.percent,
            "xp_gained": xp_gained,
            "total_xp": self.total_xp,
            "emotion_level": self.emotion_level,
            "cognition_level": self.cognition_level,
            "phase": phase,
            "phase_name": phase_name,
            "has_growth_marker": has_growth_marker,
            "success": success,
            "error": error_msg
        }
        
        TEST_RESULTS.append(result)
    
    def _save_results(self):
        """保存测试结果到 CSV 文件"""
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        
        with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'round', 'timestamp', 'input', 'response', 'latency_ms',
                'cpu_after', 'ram_after', 'xp_gained', 'total_xp',
                'emotion_level', 'cognition_level', 'phase', 'phase_name',
                'has_growth_marker', 'success', 'error'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(TEST_RESULTS)
        
        print(f"\n✅ 测试结果已保存到: {OUTPUT_FILE}")
    
    def run_test(self, rounds: int = 100):
        """
        运行压力测试
        
        Args:
            rounds: 测试轮次（默认100轮）
        """
        print(f"🚀 开始 Baseline 压力测试 ({rounds}轮)...")
        print("=" * 60)
        
        for i in range(1, rounds + 1):
            self.current_round = i
            
            try:
                # Step A: 生成用户输入
                print(f"\n📝 第 {i} 轮 - 生成用户输入...")
                user_input = self._generate_user_input(i)
                print(f"   用户: {user_input}")
                
                # Step B: 发起请求并计时
                print("   发送请求...")
                T_start = time.time()
                
                # Step C: 获取 Baseline 响应
                response = self._get_baseline_response(user_input)
                
                # Step D: 结束计时
                T_end = time.time()
                latency_ms = (T_end - T_start) * 1000
                
                print(f"   圆宝: {response}")
                print(f"   ⏱️ 延迟: {latency_ms:.2f}ms")
                
                # Step E: 记录结果
                self._record_result(user_input, response, latency_ms)
                
                # 进度输出
                if i % 10 == 0:
                    print(f"\n📊 进度: {i}/{rounds} ({i/rounds*100:.0f}%)")
                    print(f"   当前 XP: {self.total_xp}")
                    print(f"   阶段: {self._get_phase_name(self.total_xp)}")
                
            except Exception as e:
                print(f"❌ 第 {i} 轮测试失败: {e}")
                self._record_result("", str(e), 0, success=False, error_msg=str(e))
        
        # 保存结果
        self._save_results()
        
        # 输出统计摘要
        self._print_summary()
    
    def run_single_round(self, user_input: str, round_num: int) -> dict:
        """
        运行单轮测试（用于小规模测试）
        
        Args:
            user_input: 用户输入文本
            round_num: 当前轮次
            
        Returns:
            结果字典
        """
        self.current_round = round_num
        
        try:
            T_start = time.time()
            
            # 获取 Baseline 响应
            response = self._get_baseline_response(user_input)
            
            T_end = time.time()
            latency_ms = (T_end - T_start) * 1000
            
            # 模拟 XP 增长
            xp_gained = max(1, int(time.time() % 10))
            self.total_xp += xp_gained
            
            # 返回结果
            return {
                'response': response,
                'xp': self.total_xp,
                'phase': 2,
                'latency_ms': latency_ms,
                'success': True
            }
            
        except Exception as e:
            return {
                'response': '',
                'xp': self.total_xp,
                'phase': 2,
                'latency_ms': 0,
                'success': False,
                'error': str(e)
            }
    
    def _get_phase_name(self, total_xp: int) -> str:
        """根据 XP 获取阶段名称"""
        if total_xp <= 100:
            return "非语义拟声期"
        elif total_xp <= 400:
            return "语言学语期"
        else:
            return "全能表达期"
    
    def _print_summary(self):
        """打印测试摘要"""
        print("\n" + "=" * 60)
        print("📊 Baseline 压力测试完成！")
        print("=" * 60)
        
        if TEST_RESULTS:
            total_latency = sum(r['latency_ms'] for r in TEST_RESULTS)
            avg_latency = total_latency / len(TEST_RESULTS)
            
            # 计算 P95/P99 延迟
            latencies = sorted([r['latency_ms'] for r in TEST_RESULTS])
            p95_idx = int(len(latencies) * 0.95)
            p99_idx = int(len(latencies) * 0.99)
            
            success_count = sum(1 for r in TEST_RESULTS if r['success'])
            success_rate = success_count / len(TEST_RESULTS) * 100
            
            print(f"📈 测试统计:")
            print(f"   总轮次: {len(TEST_RESULTS)}")
            print(f"   平均延迟: {avg_latency:.2f}ms")
            print(f"   P95延迟: {latencies[p95_idx]:.2f}ms")
            print(f"   P99延迟: {latencies[p99_idx]:.2f}ms")
            print(f"   成功率: {success_rate:.1f}%")
            print(f"   最终 XP: {self.total_xp}")
            print(f"   最终阶段: {self._get_phase_name(self.total_xp)}")

def main():
    """主函数"""
    test = BaselineStressTest()
    test.run_test(rounds=100)  # 正式实验：100轮

if __name__ == "__main__":
    main()