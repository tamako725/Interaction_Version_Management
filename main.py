#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rtcaudio 主入口
火山引擎 RTC + Viking 记忆库 整合系统
"""

import os
import sys
import json
import argparse
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from memory import VikingMemoryClient, XPSystem
from prompts import build_system_prompt, get_stage_prompt
from skills import SkillFactory


class RTCAudioSystem:
    """RTC Audio 主系统"""

    def __init__(self, config_path: Optional[str] = None, saves_dir: Optional[str] = None):
        self.config = config
        self.saves_dir = saves_dir
        self.viking = None
        self.xp_system = None
        self.skills = None
        self._init_system()

    def _init_system(self):
        """初始化系统"""
        print("=" * 50)
        print("🌟 rtcaudio 系统初始化")
        print("=" * 50)

        print("\n📋 加载配置...")
        self._print_config()

        print("\n🧠 初始化记忆库...")
        self._init_memory()

        print("\n⚡ 初始化经验值系统...")
        self._init_xp_system()

        print("\n🎭 初始化技能模块...")
        self._init_skills()

        print("\n📝 生成 System Prompt...")
        self._generate_prompt()

        print("\n✅ 系统初始化完成！")
        self._print_status()

    def _print_config(self):
        """打印配置（隐藏敏感信息）"""
        volcano_config = self.config.volcano
        print(f"  - App ID: {volcano_config.get('app_id', '未配置')}")
        print(f"  - Region: {volcano_config.get('region', 'cn-north-1')}")

        viking_enabled = bool(self.config.viking.get("api_key"))
        print(f"  - Viking 记忆库: {'已启用' if viking_enabled else '未启用（本地模式）'}")

    def _init_memory(self):
        """初始化记忆库"""
        viking_config = self.config.viking
        self.viking = VikingMemoryClient(viking_config)

        if self.viking.enabled:
            print("  ✓ Viking 云端记忆库已连接")
        else:
            print("  ⚠ Viking API Key 未配置，使用本地模式")

    def _init_xp_system(self):
        """初始化经验值系统"""
        xp_config = self.config.xp_system
        self.xp_system = XPSystem(xp_config, self.viking, self.saves_dir)

        if self.viking.enabled:
            self.xp_system.load_from_cloud()
            print("  ✓ 经验值系统已同步云端")
        else:
            print("  ✓ 经验值系统使用本地存储")

        self._print_speaking_status()

    def _print_speaking_status(self):
        """打印说话状态"""
        status = self.xp_system.get_status()
        speaking_xp = status.get('speaking_xp', 0)
        speaking_prob = status.get('speaking_probability', 0)

        print(f"\n🗣️ 说话能力:")
        print(f"   说话XP: {speaking_xp}")
        print(f"   说话等级: Lv.{status.get('speaking_level', 0)}")
        print(f"   说话概率: {speaking_prob:.0%}")

    def _init_skills(self):
        """初始化技能模块"""
        data_dir = self.config.data_dir
        self.skills = SkillFactory.get_all_skills(data_dir)
        print("  ✓ 技能模块已加载")
        print(f"    - 情绪对话: ✓")
        print(f"    - 鹦鹉学舌: ✓")
        print(f"    - 唱歌跟唱: ✓")

    def _generate_prompt(self):
        """生成 System Prompt"""
        xp_status = self.xp_system.get_status()

        memories = {}
        if self.viking and self.viking.enabled:
            explicit_words = self.viking.get_explicit_words("user_A")
            recent_memories = self.viking.get_recent_memories("user_A")
            memories = {
                "explicit_words": explicit_words,
                "implicit_memories": recent_memories
            }

        self.system_prompt = build_system_prompt(xp_status, memories)
        print("  ✓ System Prompt 已生成")

    def _print_status(self):
        """打印当前状态"""
        print("\n" + "=" * 50)
        print("📊 当前状态")
        print("=" * 50)

        status = self.xp_system.get_status()
        print(f"\n🎯 发育阶段: {status['stage_name']} (阶段{status['stage']})")
        print(f"📈 总经验值: {status['total_xp']} XP")

        for branch_id, branch_data in status['branches'].items():
            print(f"\n  {branch_data['name']}:")
            print(f"    等级: Lv.{branch_data['level']}")
            print(f"    经验: {branch_data['current_xp']} / {branch_data['next_threshold']} XP")

        print("\n" + "=" * 50)

    def allocate_xp(self, tool_type: str, text: str) -> dict:
        """分配经验值"""
        result = self.xp_system.allocate_xp(tool_type, text)

        stage, stage_name = self.xp_system.get_global_stage()
        speaking_prob = self.xp_system.get_speaking_probability()

        print(f"\n🔄 经验值分配完成:")
        print(f"   基础 XP: {result['base_xp']}")
        print(f"   情感分支: +{result['branch_pet_intimacy']}")
        print(f"   认知分支: +{result['branch_human_cognition']}")
        print(f"   当前阶段: {stage_name}")
        print(f"   说话概率: {speaking_prob:.0%}")

        return result

    def save_explicit_word(self, word: str, category: str = "general"):
        """保存显性词汇"""
        if self.viking and self.viking.enabled:
            success = self.viking.save_explicit_word("user_A", word, category)
            if success:
                print(f"✅ 显性词汇已保存: {word}")
            else:
                print(f"❌ 显性词汇保存失败: {word}")
            return success
        else:
            print(f"📝 本地模式 - 显性词汇: {word}")
            return True

    def save_implicit_text(self, text: str):
        """保存隐性文本"""
        if self.viking and self.viking.enabled:
            success = self.viking.save_implicit_text("user_A", text)
            if success:
                print(f"✅ 隐性文本已保存")
            return success
        else:
            print(f"📝 本地模式 - 隐性文本已记录")
            return True

    def search_memories(self, query: str) -> list:
        """搜索记忆"""
        if self.viking and self.viking.enabled:
            return self.viking.search_event(query, "user_A")
        else:
            print("⚠️ 云端记忆库未启用")
            return []

    def get_system_prompt(self) -> str:
        """获取 System Prompt"""
        return self.system_prompt

    def get_llm_config(self) -> dict:
        """获取 LLM 配置"""
        stage, _ = self.xp_system.get_global_stage()

        configs = {
            1: {"max_tokens": 50, "temperature": 0.5},
            2: {"max_tokens": 150, "temperature": 0.7},
            3: {"max_tokens": 500, "temperature": 0.8}
        }

        return configs.get(stage, configs[1])

    def should_parrot_speak(self) -> bool:
        """判断是否应该鹦鹉学舌"""
        speaking_prob = self.xp_system.get_speaking_probability()
        return self.skills["parrot"].should_speak(speaking_prob)

    def infantize_text(self, text: str) -> str:
        """婴儿化文本"""
        return self.skills["parrot"].infantize_text(text)

    def load_save(self, save_filename: str) -> bool:
        """加载指定存档"""
        return self.xp_system.load_save(save_filename)


def select_save_interactive(saves_dir: str) -> Optional[str]:
    """交互式选择存档"""
    save_files = XPSystem.list_save_files(saves_dir)

    if not save_files:
        print("⚠️ 没有找到存档文件")
        return None

    print("\n" + "=" * 50)
    print("📂 可用的测试存档:")
    print("=" * 50)

    for idx, (filename, speaking_xp) in enumerate(save_files):
        stage_desc = XPSystem._get_stage_description(speaking_xp)
        print(f"  {idx + 1}. {filename}")
        print(f"     说话XP: {speaking_xp} - {stage_desc}")
        print()

    print(f"  0. 继续使用当前存档（不切换）")
    print("=" * 50)

    while True:
        try:
            choice = input("请选择存档 (0-{}): ".format(len(save_files)))
            choice_num = int(choice)
            if 0 <= choice_num <= len(save_files):
                break
        except ValueError:
            pass
        print("无效选择，请重新输入")

    if choice_num == 0:
        return None
    return save_files[choice_num - 1][0]


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="rtcaudio - 火山引擎 RTC 整合系统")
    parser.add_argument("--config", type=str, help="配置文件路径")
    parser.add_argument("--saves-dir", type=str, default="config/saves", help="存档目录路径")
    parser.add_argument("--select-save", action="store_true", help="启动时选择存档")
    parser.add_argument("--test", action="store_true", help="运行测试模式")
    args = parser.parse_args()

    print("\n" + "=" * 50)
    print("🚀 启动 rtcaudio 系统")
    print("=" * 50 + "\n")

    saves_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), args.saves_dir)

    system = RTCAudioSystem(args.config, saves_dir)

    if args.select_save and system.saves_dir:
        selected_save = select_save_interactive(system.saves_dir)
        if selected_save:
            system.load_save(selected_save)
            system._print_status()
            system._print_speaking_status()

    if args.test:
        print("\n🧪 运行测试模式...")
        print("\n" + "=" * 50)
        print("📝 System Prompt:")
        print("=" * 50)
        print(system.get_system_prompt())

        print("\n" + "=" * 50)
        print("📊 LLM 配置:")
        print("=" * 50)
        print(json.dumps(system.get_llm_config(), ensure_ascii=False, indent=2))

        print("\n" + "=" * 50)
        print("🎯 测试经验值分配:")
        print("=" * 50)

        system.allocate_xp("tool_explicit_teaching", "爸爸")
        system.allocate_xp("tool_vocal_motherese", "啊~小宝贝真乖~")

    else:
        print("\n📌 系统已就绪")
        print("   - 使用 --test 参数运行测试模式")
        print("   - 使用 --select-save 参数启动时选择存档")
        print("   - 使用 --help 查看更多选项")


if __name__ == "__main__":
    main()
