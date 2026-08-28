#!/usr/bin/env python3
"""
修复现有的中文文件命名，区分简体和繁体
"""

import os
import json
import shutil

def analyze_existing_chinese_file():
    """分析现有的中文文件，判断是简体还是繁体"""
    
    filename = 'bird_multilingual_zh.json'
    
    if not os.path.exists(filename):
        print(f"❌ 文件不存在: {filename}")
        return None
    
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print(f"📁 分析文件: {filename}")
        print(f"   记录数: {len(data)}")
        
        # 检查几个样本来判断是简体还是繁体
        sample_names = []
        for i, item in enumerate(data[:10]):  # 检查前10个
            if isinstance(item, dict) and 'common_name_zh' in item:
                name = item['common_name_zh']
                sample_names.append(name)
        
        print(f"   样本名称: {sample_names[:5]}")
        
        # 简单的启发式判断：检查是否包含繁体字特征
        # 这里只是一个简单的判断，实际情况可能更复杂
        traditional_indicators = ['鳥', '鴨', '鷹', '鶴', '鳳', '鵝', '鴿', '鷺', '鶯', '鵲']
        simplified_indicators = ['鸟', '鸭', '鹰', '鹤', '凤', '鹅', '鸽', '鹭', '莺', '鹊']
        
        traditional_count = 0
        simplified_count = 0
        
        all_text = ' '.join(sample_names)
        
        for char in traditional_indicators:
            traditional_count += all_text.count(char)
        
        for char in simplified_indicators:
            simplified_count += all_text.count(char)
        
        print(f"   繁体字符数: {traditional_count}")
        print(f"   简体字符数: {simplified_count}")
        
        # 判断类型
        if traditional_count > simplified_count:
            detected_type = 'traditional'
            suggested_name = 'bird_multilingual_zh_TW.json'
        elif simplified_count > traditional_count:
            detected_type = 'simplified'
            suggested_name = 'bird_multilingual_zh_CN.json'
        else:
            # 无法确定，可能是英文名称或者混合
            print("   ⚠️  无法确定是简体还是繁体，可能包含英文名称")
            
            # 检查是否大部分是英文
            english_count = 0
            for name in sample_names:
                if name and all(ord(c) < 128 for c in name):  # ASCII字符
                    english_count += 1
            
            if english_count > len(sample_names) * 0.8:
                print("   📝 检测到大部分是英文名称，可能是翻译未完成的文件")
                detected_type = 'unknown'
                suggested_name = 'bird_multilingual_zh_unknown.json'
            else:
                detected_type = 'mixed'
                suggested_name = 'bird_multilingual_zh_mixed.json'
        
        return {
            'filename': filename,
            'type': detected_type,
            'suggested_name': suggested_name,
            'record_count': len(data),
            'sample_names': sample_names[:5]
        }
        
    except Exception as e:
        print(f"❌ 分析文件失败: {e}")
        return None

def rename_file(analysis_result):
    """重命名文件"""
    
    if not analysis_result:
        return False
    
    old_name = analysis_result['filename']
    new_name = analysis_result['suggested_name']
    
    if old_name == new_name:
        print(f"✅ 文件名已经正确: {old_name}")
        return True
    
    if os.path.exists(new_name):
        print(f"⚠️  目标文件已存在: {new_name}")
        choice = input(f"是否覆盖？(y/n): ").strip().lower()
        if choice != 'y':
            print("❌ 操作已取消")
            return False
    
    try:
        shutil.move(old_name, new_name)
        print(f"✅ 文件已重命名: {old_name} -> {new_name}")
        
        # 同时处理相关的CSV和进度文件
        related_files = [
            ('bird_multilingual_zh.csv', new_name.replace('.json', '.csv')),
            ('bird_multilingual_zh.progress.json', new_name.replace('.json', '.progress.json'))
        ]
        
        for old_related, new_related in related_files:
            if os.path.exists(old_related):
                try:
                    shutil.move(old_related, new_related)
                    print(f"✅ 相关文件已重命名: {old_related} -> {new_related}")
                except Exception as e:
                    print(f"⚠️  重命名相关文件失败: {old_related} -> {new_related}: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 重命名失败: {e}")
        return False

def show_chinese_differences():
    """说明简体和繁体中文的区别"""
    
    print(f"\n📚 简体中文 vs 繁体中文的区别:")
    print(f"")
    print(f"🔤 字符差异:")
    print(f"   简体中文 (zh_CN): 使用简化汉字")
    print(f"   繁体中文 (zh_TW): 使用传统汉字")
    print(f"")
    print(f"📍 地区差异:")
    print(f"   zh_CN: 中国大陆使用的简体中文")
    print(f"   zh_TW: 台湾地区使用的繁体中文")
    print(f"   zh_HK: 香港地区使用的繁体中文")
    print(f"   zh:    通用繁体中文")
    print(f"")
    print(f"🐦 鸟类名称示例:")
    
    examples = [
        ("鸟类", "鳥類", "Birds"),
        ("鸭子", "鴨子", "Duck"),
        ("老鹰", "老鷹", "Eagle"),
        ("天鹅", "天鵝", "Swan"),
        ("鸽子", "鴿子", "Pigeon"),
        ("麻雀", "麻雀", "Sparrow"),  # 这个字简繁相同
    ]
    
    print(f"   {'简体':<8} {'繁体':<8} {'英文'}")
    print(f"   {'-'*8} {'-'*8} {'-'*15}")
    for simplified, traditional, english in examples:
        print(f"   {simplified:<8} {traditional:<8} {english}")

def main():
    """主函数"""
    print("=== 中文文件修复工具 ===\n")
    
    # 分析现有文件
    analysis = analyze_existing_chinese_file()
    
    if analysis:
        print(f"\n📊 分析结果:")
        print(f"   文件类型: {analysis['type']}")
        print(f"   建议文件名: {analysis['suggested_name']}")
        print(f"   记录数: {analysis['record_count']}")
        
        # 询问是否重命名
        if analysis['type'] != 'unknown':
            choice = input(f"\n是否重命名文件？(y/n): ").strip().lower()
            if choice == 'y':
                success = rename_file(analysis)
                if success:
                    print(f"\n🎉 文件重命名成功！")
                else:
                    print(f"\n❌ 文件重命名失败！")
        else:
            print(f"\n⚠️  由于无法确定文件类型，建议手动检查文件内容")
    
    # 显示区别说明
    show_chinese_differences()
    
    print(f"\n📝 下次使用建议:")
    print(f"   1. 如需获取简体中文: 选择语言 'zh_CN'")
    print(f"   2. 如需获取繁体中文: 选择语言 'zh_TW'")
    print(f"   3. 如需同时获取两种: 选择语言 'zh_CN,zh_TW'")

if __name__ == "__main__":
    main()