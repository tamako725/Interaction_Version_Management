# -*- coding: utf-8 -*-
import json
import sys

def convert_to_json(py_file, output_json):
    """将Python文件转换为emotion_tones.json格式"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("tones_module", py_file)
    tones_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tones_module)
    
    # 转换为JSON格式
    result = {
        "emotion_tones": {},
        "notes": {
            "description": f"从 {py_file} 转换的情绪语气词库",
            "count_per_emotion": 0,
            "total_count": 0
        }
    }
    
    total_count = 0
    count_per_emotion = 0
    
    for emotion_name, tones in tones_module.EMOTION_RAW_TOKENS.items():
        result["emotion_tones"][emotion_name] = {
            "description": f"{emotion_name} emotion tones",
            "tones": tones
        }
        total_count += len(tones)
        count_per_emotion = len(tones)
    
    result["notes"]["count_per_emotion"] = count_per_emotion
    result["notes"]["total_count"] = total_count
    
    # 保存JSON文件
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 已转换: {py_file} -> {output_json}")
    print(f"   情绪数量: {len(result['emotion_tones'])}")
    print(f"   语气词总数: {total_count}")

# 转换小黄人拟声词
convert_to_json("tts_28_list_minions.py", "emotion_tones_minions.json")

# 转换普通拟声词
convert_to_json("tts_28_list.py", "emotion_tones_normal.json")

print("\n🎉 转换完成！")