#!/usr/bin/env python3
"""
分析不同语言的鸟类数据差异
"""

import json
import glob
import os
from collections import defaultdict

def analyze_language_files():
    """分析所有语言文件的差异"""
    
    # 找到所有非进度文件
    json_files = [f for f in glob.glob("bird_multilingual_*.json") if '.progress.' not in f]
    
    if not json_files:
        print("未找到任何语言文件")
        return
    
    print(f"找到 {len(json_files)} 个语言文件:")
    
    # 加载所有文件数据
    all_data = {}
    species_counts = {}
    
    for file_path in json_files:
        lang_code = os.path.basename(file_path).replace('bird_multilingual_', '').replace('.json', '')
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if isinstance(data, list):
                all_data[lang_code] = data
                species_counts[lang_code] = len(data)
                print(f"  {lang_code}: {len(data)} 条记录")
            else:
                print(f"  {lang_code}: 无效格式")
                
        except Exception as e:
            print(f"  {lang_code}: 读取失败 - {e}")
    
    if len(all_data) < 2:
        print("需要至少2个有效的语言文件进行比较")
        return
    
    # 分析差异
    print(f"\n📊 记录数统计:")
    max_count = max(species_counts.values())
    min_count = min(species_counts.values())
    
    print(f"  最多记录: {max_count}")
    print(f"  最少记录: {min_count}")
    print(f"  差异: {max_count - min_count}")
    
    # 按记录数分组
    count_groups = defaultdict(list)
    for lang, count in species_counts.items():
        count_groups[count].append(lang)
    
    print(f"\n📋 按记录数分组:")
    for count, langs in sorted(count_groups.items(), reverse=True):
        print(f"  {count} 条记录: {', '.join(langs)}")
    
    # 分析物种代码差异
    print(f"\n🔍 分析物种代码差异...")
    
    # 收集所有物种代码
    all_species_codes = {}
    for lang, data in all_data.items():
        species_codes = set()
        for item in data:
            if isinstance(item, dict) and 'species_code' in item:
                species_codes.add(item['species_code'])
        all_species_codes[lang] = species_codes
        print(f"  {lang}: {len(species_codes)} 个唯一物种代码")
    
    # 找出所有语言的交集和并集
    if all_species_codes:
        all_codes_union = set()
        all_codes_intersection = None
        
        for lang, codes in all_species_codes.items():
            all_codes_union.update(codes)
            if all_codes_intersection is None:
                all_codes_intersection = codes.copy()
            else:
                all_codes_intersection.intersection_update(codes)
        
        print(f"\n📈 物种代码统计:")
        print(f"  所有语言并集: {len(all_codes_union)} 个物种")
        print(f"  所有语言交集: {len(all_codes_intersection)} 个物种")
        print(f"  差异物种数: {len(all_codes_union) - len(all_codes_intersection)}")
    
    # 找出每种语言独有的物种
    print(f"\n🔎 各语言独有物种:")
    for lang, codes in all_species_codes.items():
        unique_codes = codes.copy()
        for other_lang, other_codes in all_species_codes.items():
            if other_lang != lang:
                unique_codes -= other_codes
        
        if unique_codes:
            print(f"  {lang} 独有: {len(unique_codes)} 个")
            if len(unique_codes) <= 10:  # 只显示少量独有物种的详情
                for code in sorted(list(unique_codes)[:5]):
                    # 找到对应的物种信息
                    for item in all_data[lang]:
                        if isinstance(item, dict) and item.get('species_code') == code:
                            scientific_name = item.get('scientific_name', '未知')
                            common_name_key = f'common_name_{lang}'
                            common_name = item.get(common_name_key, '未知')
                            print(f"    - {code}: {scientific_name} ({common_name})")
                            break
                if len(unique_codes) > 5:
                    print(f"    ... 还有 {len(unique_codes) - 5} 个")
        else:
            print(f"  {lang} 独有: 0 个")
    
    # 找出缺失的物种（在某些语言中存在，但在其他语言中不存在）
    print(f"\n❌ 各语言缺失物种:")
    for lang, codes in all_species_codes.items():
        missing_codes = all_codes_union - codes
        if missing_codes:
            print(f"  {lang} 缺失: {len(missing_codes)} 个")
            # 显示前几个缺失的物种
            for code in sorted(list(missing_codes)[:3]):
                # 从其他语言中找到这个物种的信息
                for other_lang, other_data in all_data.items():
                    if other_lang != lang:
                        for item in other_data:
                            if isinstance(item, dict) and item.get('species_code') == code:
                                scientific_name = item.get('scientific_name', '未知')
                                print(f"    - {code}: {scientific_name}")
                                break
                        else:
                            continue
                        break
            if len(missing_codes) > 3:
                print(f"    ... 还有 {len(missing_codes) - 3} 个")
        else:
            print(f"  {lang} 缺失: 0 个")
    
    # 分析可能的原因
    print(f"\n💡 可能的原因分析:")
    
    # 检查是否是API返回的差异
    if max_count - min_count > 0:
        print(f"  1. eBird API在不同语言下返回的物种数量不同")
        print(f"     - 某些物种可能在特定地区/语言下不可见")
        print(f"     - API的分类学数据可能因语言而异")
        
    # 检查是否是处理过程中的问题
    print(f"  2. 数据处理过程中的差异:")
    print(f"     - 网络请求失败导致部分数据丢失")
    print(f"     - 不同时间获取数据，eBird数据库可能有更新")
    print(f"     - 代理或网络问题导致部分请求失败")
    
    # 建议
    print(f"\n💡 建议:")
    print(f"  1. 检查获取数据的时间是否相同")
    print(f"  2. 重新获取记录数较少的语言数据")
    print(f"  3. 使用相同的网络环境和代理设置")
    print(f"  4. 检查eBird API是否对不同语言有不同的数据返回策略")

def compare_two_languages(lang1, lang2):
    """比较两种语言的详细差异"""
    
    file1 = f"bird_multilingual_{lang1}.json"
    file2 = f"bird_multilingual_{lang2}.json"
    
    if not os.path.exists(file1) or not os.path.exists(file2):
        print(f"文件不存在: {file1} 或 {file2}")
        return
    
    try:
        with open(file1, 'r', encoding='utf-8') as f:
            data1 = json.load(f)
        with open(file2, 'r', encoding='utf-8') as f:
            data2 = json.load(f)
    except Exception as e:
        print(f"读取文件失败: {e}")
        return
    
    # 提取物种代码
    codes1 = {item['species_code'] for item in data1 if isinstance(item, dict) and 'species_code' in item}
    codes2 = {item['species_code'] for item in data2 if isinstance(item, dict) and 'species_code' in item}
    
    print(f"\n🔍 详细比较 {lang1} vs {lang2}:")
    print(f"  {lang1}: {len(codes1)} 个物种")
    print(f"  {lang2}: {len(codes2)} 个物种")
    print(f"  交集: {len(codes1 & codes2)} 个物种")
    print(f"  {lang1} 独有: {len(codes1 - codes2)} 个物种")
    print(f"  {lang2} 独有: {len(codes2 - codes1)} 个物种")
    
    # 显示独有物种的详情
    only_in_1 = codes1 - codes2
    only_in_2 = codes2 - codes1
    
    if only_in_1:
        print(f"\n只在 {lang1} 中存在的物种 (前10个):")
        count = 0
        for item in data1:
            if isinstance(item, dict) and item.get('species_code') in only_in_1:
                scientific_name = item.get('scientific_name', '未知')
                common_name = item.get(f'common_name_{lang1}', '未知')
                print(f"  - {item['species_code']}: {scientific_name} ({common_name})")
                count += 1
                if count >= 10:
                    break
    
    if only_in_2:
        print(f"\n只在 {lang2} 中存在的物种 (前10个):")
        count = 0
        for item in data2:
            if isinstance(item, dict) and item.get('species_code') in only_in_2:
                scientific_name = item.get('scientific_name', '未知')
                common_name = item.get(f'common_name_{lang2}', '未知')
                print(f"  - {item['species_code']}: {scientific_name} ({common_name})")
                count += 1
                if count >= 10:
                    break

if __name__ == "__main__":
    print("=== 鸟类多语言数据差异分析 ===\n")
    
    # 总体分析
    analyze_language_files()
    
    # 询问是否需要详细比较
    print(f"\n" + "="*50)
    choice = input("是否需要详细比较两种语言？(y/n): ").strip().lower()
    
    if choice == 'y':
        lang1 = input("请输入第一种语言代码 (如: zh): ").strip()
        lang2 = input("请输入第二种语言代码 (如: ja): ").strip()
        
        if lang1 and lang2:
            compare_two_languages(lang1, lang2)
        else:
            print("语言代码不能为空")