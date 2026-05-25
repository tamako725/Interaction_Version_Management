# RPG-Voice 优化工作计划

## 一、现状分析

### 1.1 已完成功能
- 三层架构（规划层/演化层/执行层）
- 双分支XP系统（情感分支+认知分支）
- 动态语法破碎器
- 双内核音频调度（Pygame/Soundvoice）
- 涌现句子生成

### 1.2 已知性能问题

| 问题 | 位置 | 影响 |
|-----|------|------|
| 记忆库频繁磁盘IO | memory_matrix.py | 每次交互3-5次磁盘写 |
| XP配置频繁读写 | xp_system.py | 每次XP分配都保存 |
| jieba重复导入 | syntactic_fragmenter.py | 实例化时重复导入 |
| 涌现检查调用LLM | emergence_scheduler.py | 高延迟、高费用 |
| 真机兼容性 | 全局 | 路径、依赖问题 |

---

## 二、优化方案

### 2.1 Day 1: 内存+IO优化

#### 优化1: 记忆库批量写入机制
**文件**: `utils/memory_matrix.py`

**问题**: 每次添加记忆都立即保存到磁盘，高频交互时性能差

**方案**:
```python
# 添加批量写入标志
self._dirty = False
self._save_interval = 5  # 累积5次修改才保存

# 修改方法，标记dirty
def add_explicit_word(self, word: str, weight: int = 1):
    # ... 原逻辑 ...
    self._dirty = True
    if self._dirty_count >= self._save_interval:
        self._save_memory()
        self._dirty = False
        self._dirty_count = 0

# 添加强制保存方法
def force_save(self):
    if self._dirty:
        self._save_memory()
        self._dirty = False
        self._dirty_count = 0
```

**预期效果**: 磁盘写入次数减少80%

---

#### 优化2: XP配置脏标志机制
**文件**: `utils/xp_system.py`

**问题**: 每次XP分配都调用`_save_config()`，频繁磁盘IO

**方案**:
```python
# 添加脏标志
self._dirty = False

def allocate_xp(self, tool_type: str, text: str):
    # ... 原逻辑 ...
    self._dirty = True  # 标记脏

# 添加批量保存方法
def batch_save(self):
    if self._dirty:
        self._save_config(self.config)
        self._dirty = False

# 修改调用点，在交互结束后统一保存
def handle_interaction_end(self):
    self.batch_save()
```

**预期效果**: 磁盘写入次数减少70%

---

#### 优化3: jieba模块级导入
**文件**: `syntactic_fragmenter.py`

**问题**: 每次实例化都执行`import jieba`

**方案**:
```python
# 模块级导入（只执行一次）
try:
    import jieba
    JIEBA_AVAILABLE = True
except ImportError:
    JIEBA_AVAILABLE = False
    print("⚠️ jieba未安装")

class SyntacticFragmenter:
    def __init__(self, memory_matrix=None, xp_system=None):
        # 使用模块级标志
        self.use_jieba = JIEBA_AVAILABLE
```

**预期效果**: 实例化时间减少50ms

---

### 2.2 Day 2: 延迟+缓存优化

#### 优化4: 涌现结果本地缓存
**文件**: `utils/emergence_scheduler.py`

**问题**: 每次检查都调用LLM API

**方案**:
```python
# 添加缓存
self._emergence_cache = {}
self._cache_max_size = 100
self._cache_ttl = 300  # 5分钟过期

def _generate_epiphany_with_llm(self, words):
    # 检查缓存
    cache_key = tuple(sorted(words))
    if cache_key in self._emergence_cache:
        cached = self._emergence_cache[cache_key]
        if time.time() - cached['time'] < self._cache_ttl:
            return cached['sentence']
    
    # 调用LLM...
    result = self._call_llm(words)
    
    # 写入缓存
    if len(self._emergence_cache) >= self._cache_max_size:
        # LRU淘汰
        oldest = min(self._emergence_cache.items(), key=lambda x: x[1]['time'])
        del self._emergence_cache[oldest[0]]
    
    self._emergence_cache[cache_key] = {
        'sentence': result,
        'time': time.time()
    }
    return result
```

**预期效果**: API调用减少60%，延迟降低200-500ms

---

#### 优化5: 延迟监控统计
**新增**: `utils/performance_monitor.py`

**功能**:
```python
class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.latencies = defaultdict(list)
        self.counters = defaultdict(int)
    
    def record_latency(self, operation: str, latency_ms: float):
        self.latencies[operation].append(latency_ms)
    
    def record_event(self, event: str):
        self.counters[event] += 1
    
    def get_stats(self) -> dict:
        stats = {}
        for op, times in self.latencies.items():
            stats[op] = {
                'count': len(times),
                'avg': sum(times) / len(times),
                'min': min(times),
                'max': max(times),
                'p95': sorted(times)[int(len(times) * 0.95)]
            }
        return stats
    
    def print_report(self):
        # 打印性能报告
        pass
    
    def export_csv(self, filepath: str):
        # 导出CSV
        pass
```

**预期效果**: 可量化系统瓶颈

---

### 2.3 Day 3: 真机兼容性

#### 优化6: 路径规范化
**问题**: Windows/Linux路径分隔符不一致

**方案**:
```python
import os

# 所有路径使用os.path.join
save_dir = os.path.join(".", "saves")
config_path = os.path.join(".", "rpg_matrix_config.json")

# 或使用pathlib（Python 3.4+）
from pathlib import Path
BASE_DIR = Path(__file__).parent
save_dir = BASE_DIR / "saves"
```

**涉及文件**:
- memory_matrix.py
- xp_system.py
- emergence_scheduler.py
- ca.py

---

#### 优化7: 设备自检脚本
**新增**: `check_environment.py`

```python
def check_environment():
    """环境检测，返回兼容性报告"""
    issues = []
    
    # 检查Python版本
    if sys.version_info < (3, 8):
        issues.append("需要Python 3.8+")
    
    # 检查必需库
    required = ['numpy', 'speech_recognition', 'edge_tts']
    for lib in required:
        try:
            __import__(lib)
        except ImportError:
            issues.append(f"缺少库: {lib}")
    
    # 检查可选库
    optional = {
        'jieba': '语义分词',
        'sounddevice': '音频录制',
        'pygame': '音频播放'
    }
    
    missing_optional = []
    for lib, desc in optional.items():
        try:
            __import__(lib)
        except ImportError:
            missing_optional.append(f"{lib} ({desc})")
    
    return {
        'ok': len(issues) == 0,
        'errors': issues,
        'warnings': missing_optional
    }
```

---

#### 优化8: 依赖分离
**修改**: `requirements.txt`

```txt
# 核心依赖（必须）
numpy>=1.20.0
dashscope>=1.0.0
edge_tts>=6.0.0

# 可选依赖（真机必须）
jieba>=0.42.0
sounddevice>=0.4.0
pygame>=2.0.0
SpeechRecognition>=3.8.0

# 开发/测试依赖
psutil>=5.8.0
```

---

## 三、测试计划

### 3.1 基准测试脚本
**新增**: `tests/benchmark_runner.py`

#### Test 1: 端到端延迟
```python
def test_end_to_end_latency():
    """测试从输入到输出的完整延迟"""
    # 100轮对话，记录每次延迟
    # 输出: latency_boxplot.png
```

#### Test 2: 内核切换测试
```python
def test_kernel_switching():
    """测试唱歌<->说话模式切换"""
    # 50次连续切换
    # 记录: 切换延迟、死锁率
```

#### Test 3: 资源占用测试
```python
def test_resource_overhead():
    """测试不同配置的CPU/内存占用"""
    # 挂载3种沙盒配置
    # 输出: resource_bar_chart.png
```

---

## 四、工作时间表

| Day | 任务 | 交付物 |
|-----|------|--------|
| Day 1 | IO优化（memory/xp/jieba） | 优化后的memory_matrix.py, xp_system.py, syntactic_fragmenter.py |
| Day 2 | 缓存+监控 | emergence_scheduler.py缓存机制, performance_monitor.py |
| Day 3 | 真机兼容 | check_environment.py, requirements.txt, 路径规范化 |
| Day 4 | 基准测试脚本 | tests/benchmark_runner.py |
| Day 5 | 测试执行 | 3个CSV数据文件 + 原始图表 |
| Day 6 | 数据处理 | matplotlib图表（箱线图、折线图、柱状图） |
| Day 7 | 文档整理 | 最终测试报告 |

---

## 五、风险评估

| 风险 | 影响 | 应对 |
|-----|------|------|
| 缓存导致数据不一致 | 中 | 添加强制刷新接口 |
| jieba分词结果不稳定 | 低 | 添加fallback机制 |
| 真机环境差异 | 高 | 添加详细的环境检测报告 |
| 测试数据不足 | 中 | 使用随机生成测试用例 |

---

## 六、验收标准

### 优化完成标准
- [ ] memory_matrix.py: 磁盘写入次数减少70%以上
- [ ] xp_system.py: XP保存次数减少60%以上
- [ ] syntactic_fragmenter.py: 实例化时间<50ms
- [ ] emergence_scheduler.py: 缓存命中率>50%

### 测试完成标准
- [ ] 端到端延迟: 平均<300ms
- [ ] 内核切换: 死锁率=0%
- [ ] 内存占用: <200MB
- [ ] 自动化测试: 100轮无崩溃
