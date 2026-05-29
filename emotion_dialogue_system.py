import speech_recognition as sr
import dashscope
import pygame
import os
import random

# 导入配置文件
from config import QIANWEN_API_KEY, AUDIO_DIR

# 情绪到目录的映射
EMOTION_MAPPING = {
    "adoration": "Adoration",
    "amusement": "Amusement",
    "anger": "Anger",
    "awe": "Awe",
    "awkwardness": "Awkwardness",
    "boredom": "Boredom",
    "calmness": "Calmness",
    "confusion": "Confusion",
    "contemplation": "Contemplation",
    "contempt": "Contempt",
    "craving": "Craving",
    "desire": "Desire",
    "disappointment": "Disappointment",
    "disgust": "Disgust",
    "distress": "Distress",
    "excitement": "Excitement",
    "fear": "Fear",
    "horror": "Horror",
    "interest": "Interest",
    "pain": "Pain",
    "realization": "Realization",
    "relief": "Relief",
    "sadness": "Sadness",
    "satisfaction": "Satisfaction",
    "surprise": "Surprise",
    "sympathy": "Sympathy",
    "tiredness": "Tiredness",
    "triumph": "Triumph"
}

# 初始化pygame mixer
pygame.mixer.init()

def recognize_speech():
    """使用麦克风捕获语音并转换为文本"""
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("请说话...")
        audio = recognizer.listen(source)

        try:
            text = recognizer.recognize_google(audio, language="zh-CN")
            print(f"你说: {text}")
            return text
        except sr.UnknownValueError:
            print("抱歉，我没有听清楚，请再说一遍。")
            return None
        except sr.RequestError as e:
            print(f"语音识别服务出错: {e}")
            return None

def analyze_emotion(text):
    """使用千问API分析文本中的情绪"""
    response = None
    try:
        messages = [
            {"role": "system", "content": "你是一个情绪分析专家，能够根据用户的话语分析出系统作为回应应该表达的情绪。请注意：不是分析用户的情绪，而是分析系统应该用什么情绪来回应用户。请从以下情绪中选择一个最符合的：adoration, amusement, anger, awe, awkwardness, boredom, calmness, confusion, contemplation, contempt, craving, desire, disappointment, disgust, distress, excitement, fear, horror, interest, pain, realization, relief, sadness, satisfaction, surprise, sympathy, tiredness, triumph。请只返回情绪名称，不要返回其他内容。"},
            {"role": "user", "content": f"分析以下用户话语，系统作为回应应该表达什么情绪：{text}"}
        ]
        response = dashscope.Generation.call(
            api_key=QIANWEN_API_KEY,
            model="qwen-plus",
            messages=messages,
            result_format='message'
        )
        content = response['output']['choices'][0]['message']['content']
        emotion = content.strip().lower()
        emotion = emotion.split()[0]
        emotion = emotion.strip('.,!?()[]{}:;"\'')

        emotion_mapping = {
            "happiness": "Amusement",
            "joy": "Amusement",
            "sad": "Sadness",
            "happy": "Amusement",
            "excited": "Excitement",
            "angry": "Anger",
            "fearful": "Fear",
            "disgusted": "Disgust",
            "surprised": "Surprise",
            "calm": "Calmness",
            "tired": "Tiredness",
            "interested": "Interest",
            "relieved": "Relief",
            "disappointed": "Disappointment",
            "confused": "Confusion",
            "awe": "Awe",
            "contemplative": "Contemplation",
            "contemptuous": "Contempt",
            "craving": "Craving",
            "desirous": "Desire",
            "distressed": "Distress",
            "horrified": "Horror",
            "in pain": "Pain",
            "realized": "Realization",
            "satisfied": "Satisfaction",
            "sympathetic": "Sympathy",
            "triumphant": "Triumph",
            "adoration": "Adoration",
            "amusement": "Amusement",
            "awkwardness": "Awkwardness",
            "boredom": "Boredom"
        }

        if emotion in emotion_mapping:
            mapped_emotion = emotion_mapping[emotion]
            for key, value in EMOTION_MAPPING.items():
                if value == mapped_emotion:
                    emotion = key
                    break

        print(f"分析出的情绪: {emotion}")
        return emotion
    except Exception as e:
        print(f"情绪分析出错: {e}")
        if response:
            print(f"API响应: {response}")
        return None

def play_emotion_audio(emotion):
    """根据情绪播放对应音频（从DATA和generated_tones目录随机选择）"""
    if emotion not in EMOTION_MAPPING:
        print(f"未找到对应情绪 '{emotion}' 的音频，使用默认情绪 'calmness'")
        emotion = "calmness"

    emotion_name = EMOTION_MAPPING[emotion]
    
    # 定义两个音频目录（使用固定名称，便于重制）
    generated_dir = os.path.join(os.path.dirname(AUDIO_DIR), "generated_tones")
    data_dir = AUDIO_DIR
    
    # 收集所有可用的音频文件（两个目录合并，支持mp3和wav）
    all_audio_files = []
    
    # 从 generated_tones 目录收集（主要是mp3）
    emotion_dir = os.path.join(generated_dir, emotion_name)
    if os.path.exists(emotion_dir):
        audio_files = [os.path.join(emotion_dir, f) for f in os.listdir(emotion_dir) if f.endswith('.mp3') or f.endswith('.wav')]
        all_audio_files.extend(audio_files)
    
    # 从 DATA 目录收集（主要是wav）
    emotion_dir = os.path.join(data_dir, emotion_name)
    if os.path.exists(emotion_dir):
        audio_files = [os.path.join(emotion_dir, f) for f in os.listdir(emotion_dir) if f.endswith('.mp3') or f.endswith('.wav')]
        all_audio_files.extend(audio_files)
    
    # 如果没有找到音频，尝试默认情绪
    if not all_audio_files:
        print(f"未找到情绪 '{emotion_name}' 的音频，尝试默认情绪 'Calmness'")
        # 从两个目录的 Calmness 收集
        for base_dir in [generated_dir, data_dir]:
            calm_dir = os.path.join(base_dir, "Calmness")
            if os.path.exists(calm_dir):
                audio_files = [os.path.join(calm_dir, f) for f in os.listdir(calm_dir) if f.endswith('.mp3') or f.endswith('.wav')]
                all_audio_files.extend(audio_files)
    
    if not all_audio_files:
        print("所有目录中都没有找到音频文件")
        return
    
    # 随机选择一个音频（所有音频概率一致）
    selected_audio_path = random.choice(all_audio_files)

    try:
        pygame.mixer.music.load(selected_audio_path)
        print(f"正在播放: {selected_audio_path}")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
    except Exception as e:
        print(f"播放音频出错: {e}")

def main():
    """主函数"""
    print("情绪对话系统启动")
    print("请说出你的想法，系统将分析你的情绪并播放对应音频")
    print("输入 '退出' 结束对话")

    while True:
        text = recognize_speech()
        if text is None:
            continue

        if text == "退出":
            print("对话结束")
            break

        emotion = analyze_emotion(text)
        if emotion is None:
            continue

        play_emotion_audio(emotion)

if __name__ == "__main__":
    main()