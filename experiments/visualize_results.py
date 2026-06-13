#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
📊 压力测试结果可视化脚本
根据实验设计文档要求生成：
1. 延迟箱线图 (Boxplot)
2. 资源占用折线图 (Line Chart)
3. 成长逻辑一致性散点图 (Scatter Plot)
"""

import csv
import json
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False

class ResultVisualizer:
    """结果可视化器"""
    
    def __init__(self, results_dir="test_results"):
        self.results_dir = results_dir
        self.csv_path = os.path.join(results_dir, "stress_test_results.csv")
        self.summary_path = os.path.join(results_dir, "test_summary.json")
        
        # 加载数据
        self.results = self._load_csv()
        self.summary = self._load_summary()
    
    def _load_csv(self):
        """加载CSV数据"""
        results = []
        with open(self.csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # 转换数值类型
                results.append({
                    'round': int(row['round']),
                    'latency_ms': float(row['latency_ms']),
                    'cpu_after': float(row['cpu_after']),
                    'ram_after': float(row['ram_after']),
                    'xp_gained': int(row['xp_gained']),
                    'total_xp': int(row['total_xp']),
                    'has_growth_marker': row['has_growth_marker'] == 'True',
                    'success': row['success'] == 'True'
                })
        return results
    
    def _load_summary(self):
        """加载统计摘要"""
        with open(self.summary_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def plot_latency_boxplot(self):
        """绘制延迟箱线图"""
        latencies = [r['latency_ms'] for r in self.results]
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        # 箱线图
        box = ax.boxplot(latencies, vert=True, patch_artist=True, showfliers=True)
        
        # 美化箱线图
        colors = ['#1f77b4']
        for patch, color in zip(box['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
        
        # 添加统计标记
        ax.axhline(self.summary['latency_stats']['p95'], color='red', linestyle='--', 
                   label=f'P95: {self.summary["latency_stats"]["p95"]:.2f}ms')
        ax.axhline(self.summary['latency_stats']['p99'], color='orange', linestyle='--',
                   label=f'P99: {self.summary["latency_stats"]["p99"]:.2f}ms')
        
        ax.set_title('延迟分布箱线图 (100轮交互)', fontsize=14, pad=20)
        ax.set_xlabel('交互轮次', fontsize=12)
        ax.set_ylabel('响应时间 (ms)', fontsize=12)
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.savefig(os.path.join(self.results_dir, 'latency_boxplot.png'), 
                    dpi=300, bbox_inches='tight')
        print("✅ 延迟箱线图已保存: latency_boxplot.png")
    
    def plot_resource_usage(self):
        """绘制资源占用折线图"""
        rounds = [r['round'] for r in self.results]
        cpu = [r['cpu_after'] for r in self.results]
        ram = [r['ram_after'] for r in self.results]
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
        
        # CPU使用率
        ax1.plot(rounds, cpu, color='#ff7f0e', linewidth=2, alpha=0.8, label='CPU')
        ax1.fill_between(rounds, cpu, alpha=0.2, color='#ff7f0e')
        ax1.axhline(self.summary['resource_stats']['cpu_mean'], color='#ff7f0e', 
                    linestyle='--', label=f'平均值: {self.summary["resource_stats"]["cpu_mean"]:.1f}%')
        ax1.set_ylabel('CPU 使用率 (%)', fontsize=12)
        ax1.set_title('资源使用率趋势图', fontsize=14, pad=15)
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        ax1.set_ylim(0, 100)
        
        # RAM使用率
        ax2.plot(rounds, ram, color='#2ca02c', linewidth=2, alpha=0.8, label='RAM')
        ax2.fill_between(rounds, ram, alpha=0.2, color='#2ca02c')
        ax2.axhline(self.summary['resource_stats']['ram_mean'], color='#2ca02c', 
                    linestyle='--', label=f'平均值: {self.summary["resource_stats"]["ram_mean"]:.1f}%')
        ax2.set_xlabel('交互轮次', fontsize=12)
        ax2.set_ylabel('RAM 使用率 (%)', fontsize=12)
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        ax2.set_ylim(0, 100)
        
        plt.tight_layout()
        plt.savefig(os.path.join(self.results_dir, 'resource_usage.png'), 
                    dpi=300, bbox_inches='tight')
        print("✅ 资源占用图已保存: resource_usage.png")
    
    def plot_growth_consistency(self):
        """绘制成长逻辑一致性散点图"""
        rounds = [r['round'] for r in self.results]
        xp_gained = [r['xp_gained'] for r in self.results]
        total_xp = [r['total_xp'] for r in self.results]
        has_marker = [1 if r['has_growth_marker'] else 0 for r in self.results]
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
        
        # XP累积曲线
        ax1.plot(rounds, total_xp, color='#1f77b4', linewidth=3, alpha=0.8, 
                 label='累计经验值')
        ax1.scatter(rounds, xp_gained, color='#ff7f0e', alpha=0.6, 
                    label='每轮获得XP')
        ax1.set_ylabel('经验值 (XP)', fontsize=12)
        ax1.set_title('成长逻辑一致性分析', fontsize=14, pad=15)
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # 成长标记分布
        ax2.scatter(rounds, has_marker, color='#9467bd', alpha=0.7, 
                    label='成长标记触发')
        ax2.set_xlabel('交互轮次', fontsize=12)
        ax2.set_ylabel('成长标记 (0/1)', fontsize=12)
        ax2.set_yticks([0, 1])
        ax2.set_yticklabels(['无', '有'])
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(os.path.join(self.results_dir, 'growth_consistency.png'), 
                    dpi=300, bbox_inches='tight')
        print("✅ 成长一致性图已保存: growth_consistency.png")
    
    def plot_latency_trend(self):
        """绘制延迟趋势图（随轮次变化）"""
        rounds = [r['round'] for r in self.results]
        latencies = [r['latency_ms'] for r in self.results]
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        # 原始数据点
        ax.scatter(rounds, latencies, color='#1f77b4', alpha=0.5, label='每轮延迟')
        
        # 滑动平均趋势线
        window_size = 5
        smoothed = np.convolve(latencies, np.ones(window_size)/window_size, mode='valid')
        ax.plot(rounds[window_size-1:], smoothed, color='#ff7f0e', linewidth=2, 
                label=f'{window_size}轮滑动平均')
        
        # 基准线
        ax.axhline(self.summary['latency_stats']['mean'], color='green', linestyle='--',
                   label=f'平均延迟: {self.summary["latency_stats"]["mean"]:.2f}ms')
        
        ax.set_title('延迟趋势图 (随轮次变化)', fontsize=14, pad=20)
        ax.set_xlabel('交互轮次', fontsize=12)
        ax.set_ylabel('响应时间 (ms)', fontsize=12)
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.savefig(os.path.join(self.results_dir, 'latency_trend.png'), 
                    dpi=300, bbox_inches='tight')
        print("✅ 延迟趋势图已保存: latency_trend.png")
    
    def generate_all_plots(self):
        """生成所有图表"""
        print("📊 开始生成可视化图表...")
        
        self.plot_latency_boxplot()
        self.plot_resource_usage()
        self.plot_growth_consistency()
        self.plot_latency_trend()
        
        print("\n✅ 所有图表生成完成！")
    
    def print_summary(self):
        """打印统计摘要"""
        print("\n" + "="*60)
        print("📈 压力测试统计摘要")
        print("="*60)
        
        print(f"\n【测试信息】")
        print(f"  总轮次: {self.summary['test_info']['rounds']}")
        print(f"  总耗时: {self.summary['test_info']['duration']:.2f} 秒")
        print(f"  平均每轮: {self.summary['test_info']['duration']/self.summary['test_info']['rounds']*1000:.2f} ms")
        
        print(f"\n【延迟统计】")
        print(f"  平均延迟: {self.summary['latency_stats']['mean']:.2f} ms")
        print(f"  中位数: {self.summary['latency_stats']['median']:.2f} ms")
        print(f"  P95: {self.summary['latency_stats']['p95']:.2f} ms")
        print(f"  P99: {self.summary['latency_stats']['p99']:.2f} ms")
        print(f"  标准差: {self.summary['latency_stats']['std']:.2f} ms")
        
        print(f"\n【资源占用】")
        print(f"  CPU平均: {self.summary['resource_stats']['cpu_mean']:.1f}%")
        print(f"  CPU最大: {self.summary['resource_stats']['cpu_max']:.1f}%")
        print(f"  RAM平均: {self.summary['resource_stats']['ram_mean']:.1f}%")
        print(f"  RAM最大: {self.summary['resource_stats']['ram_max']:.1f}%")
        
        print(f"\n【成长指标】")
        print(f"  最终总XP: {self.summary['growth_stats']['final_total_xp']}")
        print(f"  总获得XP: {self.summary['growth_stats']['total_xp_gained']}")
        print(f"  成功率: {self.summary['growth_stats']['success_rate']:.1%}")
        print(f"  成长标记率: {self.summary['growth_stats']['growth_marker_rate']:.1%}")
        
        print("\n" + "="*60)

def main():
    """主函数"""
    visualizer = ResultVisualizer()
    visualizer.print_summary()
    visualizer.generate_all_plots()

if __name__ == "__main__":
    main()