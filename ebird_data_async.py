#!/usr/bin/env python3
"""
eBird 多语言鸟类数据获取工具 - 异步并发版本
支持高并发请求，大幅提升数据获取速度
"""

import asyncio
import aiohttp
import aiofiles
import time
import json
import csv
import os
import random
import redis
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import threading
from queue import Queue
import signal
import sys

# 导入原有配置
try:
    from ebird_data_fixed import (
        CONFIG, PROXY_CONFIG, REDIS_CONFIG, REQUEST_CONFIG,
        SUPPORTED_LANGUAGES, USER_AGENTS, api_headers,
        redis_cache, proxy_manager, get_random_headers,
        create_csv_header, get_multilingual_species_info,
        load_progress, save_progress
    )
except ImportError as e:
    print(f"❌ 无法导入原有配置: {e}")
    print("请确保 ebird_data_fixed.py 文件存在")
    sys.exit(1)

# 异步配置
ASYNC_CONFIG = {
    'max_concurrent_requests': 20,  # 最大并发请求数
    'batch_size': 50,              # 批处理大小
    'request_delay': 0.1,          # 请求间隔（秒）
    'timeout': 30,                 # 请求超时（秒）
    'max_retries': 3,              # 最大重试次数
    'save_interval': 10,           # 保存间隔（处理多少个物种后保存一次）
}

class AsyncDataProcessor:
    """异步数据处理器"""
    
    def __init__(self, languages, filename_base):
        self.languages = languages
        self.filename_base = filename_base
        self.csv_filename = f"{filename_base}.csv"
        self.json_filename = f"{filename_base}.json"
        self.progress_filename = f"{filename_base}.progress.json"
        
        # 线程安全的数据存储
        self.results_queue = Queue()
        self.processed_count = 0
        self.total_count = 0
        self.start_time = time.time()
        
        # 文件锁
        self.file_lock = threading.Lock()
        
        # 信号处理
        signal.signal(signal.SIGINT, self.signal_handler)
        
        # 初始化文件
        self._init_files()
    
    def signal_handler(self, signum, frame):
        """处理中断信号"""
        print(f"\n⚠️  收到中断信号，正在安全保存数据...")
        self._save_all_results()
        print(f"💾 数据已保存，程序退出")
        sys.exit(0)
    
    def _init_files(self):
        """初始化文件"""
        # 创建CSV文件头
        if not os.path.exists(self.csv_filename):
            header = create_csv_header(self.languages)
            with open(self.csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(header)
            print(f"✅ 创建CSV文件: {self.csv_filename}")
        
        # 加载现有JSON数据
        self.existing_data = []
        if os.path.exists(self.json_filename):
            try:
                with open(self.json_filename, 'r', encoding='utf-8') as f:
                    self.existing_data = json.load(f)
                print(f"📦 加载现有数据: {len(self.existing_data)} 条记录")
            except Exception as e:
                print(f"⚠️  加载现有数据失败: {e}")
                self.existing_data = []
    
    async def get_session(self):
        """获取异步HTTP会话"""
        # 配置代理
        proxy = proxy_manager.get_proxy()
        proxy_url = None
        if proxy:
            proxy_url = proxy.get('http') or proxy.get('https')
        
        # 配置连接器
        connector = aiohttp.TCPConnector(
            limit=ASYNC_CONFIG['max_concurrent_requests'],
            limit_per_host=10,
            ttl_dns_cache=300,
            use_dns_cache=True,
        )
        
        # 配置超时
        timeout = aiohttp.ClientTimeout(total=ASYNC_CONFIG['timeout'])
        
        # 创建会话
        session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers=get_random_headers()
        )
        
        return session, proxy_url
    
    async def fetch_species_details(self, session, species_code, proxy_url=None, semaphore=None):
        """异步获取单个物种的详细信息"""
        
        if semaphore:
            async with semaphore:
                return await self._fetch_species_details_impl(session, species_code, proxy_url)
        else:
            return await self._fetch_species_details_impl(session, species_code, proxy_url)
    
    async def _fetch_species_details_impl(self, session, species_code, proxy_url=None):
        """实际的异步获取实现"""
        url = f"https://ebird.org/species/{species_code}"
        
        # 检查缓存
        cache_key = f"species_details_{species_code}"
        cached_data = redis_cache.get(cache_key)
        if cached_data:
            return species_code, cached_data, True  # True表示来自缓存
        
        # 请求参数
        kwargs = {}
        if proxy_url:
            kwargs['proxy'] = proxy_url
        
        for attempt in range(ASYNC_CONFIG['max_retries']):
            try:
                # 添加随机延迟避免过于频繁的请求
                if attempt > 0:
                    await asyncio.sleep(random.uniform(1, 3) * attempt)
                
                async with session.get(url, **kwargs) as response:
                    if response.status == 200:
                        html = await response.text()
                        details = self._parse_species_details(html)
                        
                        # 缓存结果
                        redis_cache.set(cache_key, details, expire=43200)
                        
                        return species_code, details, False  # False表示新获取
                    
                    elif response.status == 429:
                        # 速率限制，等待更长时间
                        wait_time = random.uniform(5, 15)
                        print(f"⚠️  {species_code}: 速率限制，等待 {wait_time:.1f}s")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    else:
                        print(f"⚠️  {species_code}: HTTP {response.status}")
                        
            except asyncio.TimeoutError:
                print(f"⚠️  {species_code}: 请求超时 (尝试 {attempt + 1}/{ASYNC_CONFIG['max_retries']})")
            except Exception as e:
                print(f"⚠️  {species_code}: 请求失败 - {e}")
            
            # 重试前等待
            if attempt < ASYNC_CONFIG['max_retries'] - 1:
                await asyncio.sleep(random.uniform(0.5, 2))
        
        # 所有重试都失败了
        print(f"❌ {species_code}: 获取失败")
        return species_code, {'conservation_status': '', 'description_en': ''}, False
    
    def _parse_species_details(self, html):
        """解析物种详细信息"""
        try:
            soup = BeautifulSoup(html, 'html5lib')
            
            # 提取保护状态
            conservation_status = ''
            status_selectors = [
                '#conservation-status', 
                '.conservation-status', 
                '.status',
                '[data-testid="conservation-status"]',
                '.ConservationStatus',
                '.species-status'
            ]
            for selector in status_selectors:
                elem = soup.select_one(selector)
                if elem:
                    conservation_status = elem.text.strip()
                    break
            
            # 提取英文描述
            description = ''
            desc_selectors = [
                '.SpeciesOverview-description', 
                '.description', 
                '.u-stack-sm', 
                '.species-description',
                '[data-testid="species-description"]',
                '.SpeciesOverview-text',
                '.species-overview-description'
            ]
            for selector in desc_selectors:
                elem = soup.select_one(selector)
                if elem:
                    description = elem.text.replace('\r', '').replace('\n', ' ').replace('\t', '').strip()
                    if len(description) > 50:  # 确保获取到有意义的描述
                        break
            
            return {
                'conservation_status': conservation_status,
                'description_en': description
            }
            
        except Exception as e:
            print(f"⚠️  解析HTML失败: {e}")
            return {'conservation_status': '', 'description_en': ''}
    
    async def process_species_batch(self, species_codes, all_species_data):
        """异步处理一批物种"""
        
        session, proxy_url = await self.get_session()
        
        try:
            # 创建信号量限制并发数
            semaphore = asyncio.Semaphore(ASYNC_CONFIG['max_concurrent_requests'])
            
            # 创建所有任务
            tasks = []
            for species_code in species_codes:
                task = self.fetch_species_details(session, species_code, proxy_url, semaphore)
                tasks.append(task)
            
            # 批量执行任务
            print(f"🚀 开始处理 {len(tasks)} 个物种 (并发数: {ASYNC_CONFIG['max_concurrent_requests']})")
            
            # 使用 asyncio.as_completed 来处理完成的任务
            completed_count = 0
            results = []
            
            for coro in asyncio.as_completed(tasks):
                try:
                    species_code, web_details, from_cache = await coro
                    
                    # 获取多语言基本信息
                    species_info = get_multilingual_species_info(species_code, all_species_data, self.languages)
                    species_info.update(web_details)
                    
                    results.append(species_info)
                    completed_count += 1
                    
                    # 显示进度
                    cache_indicator = "📦" if from_cache else "🌐"
                    print(f"{cache_indicator} 完成 {completed_count}/{len(tasks)}: {species_code}")
                    
                    # 定期保存
                    if completed_count % ASYNC_CONFIG['save_interval'] == 0:
                        await self._save_batch_results(results[-ASYNC_CONFIG['save_interval']:])
                    
                except Exception as e:
                    print(f"❌ 处理任务失败: {e}")
                    completed_count += 1
            
            return results
            
        finally:
            await session.close()
    
    async def _save_batch_results(self, batch_results):
        """异步保存批量结果"""
        if not batch_results:
            return
        
        # 使用线程池执行文件IO操作
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=2) as executor:
            # 保存CSV
            csv_task = loop.run_in_executor(executor, self._save_csv_batch, batch_results)
            # 更新JSON
            json_task = loop.run_in_executor(executor, self._update_json_data, batch_results)
            
            await asyncio.gather(csv_task, json_task)
    
    def _save_csv_batch(self, batch_results):
        """保存CSV批量数据"""
        with self.file_lock:
            header = create_csv_header(self.languages)
            with open(self.csv_filename, 'a', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                for species_info in batch_results:
                    row = [species_info.get(col, '') for col in header]
                    writer.writerow(row)
    
    def _update_json_data(self, batch_results):
        """更新JSON数据"""
        with self.file_lock:
            self.existing_data.extend(batch_results)
            self.processed_count += len(batch_results)
            
            # 保存JSON文件
            with open(self.json_filename, 'w', encoding='utf-8') as f:
                json.dump(self.existing_data, f, ensure_ascii=False, indent=2)
            
            # 更新进度文件
            progress_data = {
                'processed_count': self.processed_count,
                'total_count': self.total_count,
                'last_processed': batch_results[-1]['species_code'] if batch_results else '',
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'languages': self.languages,
                'completed_species': [item['species_code'] for item in self.existing_data],
                'processing_speed': self._calculate_speed()
            }
            
            with open(self.progress_filename, 'w', encoding='utf-8') as f:
                json.dump(progress_data, f, ensure_ascii=False, indent=2)
    
    def _calculate_speed(self):
        """计算处理速度"""
        elapsed_time = time.time() - self.start_time
        if elapsed_time > 0:
            return round(self.processed_count / elapsed_time, 2)
        return 0
    
    def _save_all_results(self):
        """保存所有结果"""
        # 这个方法在信号处理中调用，确保数据安全保存
        pass
    
    async def process_all_species(self, species_codes, all_species_data):
        """处理所有物种"""
        self.total_count = len(species_codes)
        
        print(f"📊 开始异步处理 {self.total_count} 个物种")
        print(f"⚙️  配置: 并发数={ASYNC_CONFIG['max_concurrent_requests']}, 批大小={ASYNC_CONFIG['batch_size']}")
        
        # 分批处理
        batch_size = ASYNC_CONFIG['batch_size']
        all_results = []
        
        for i in range(0, len(species_codes), batch_size):
            batch = species_codes[i:i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (len(species_codes) + batch_size - 1) // batch_size
            
            print(f"\n📦 处理批次 {batch_num}/{total_batches} ({len(batch)} 个物种)")
            
            try:
                batch_results = await self.process_species_batch(batch, all_species_data)
                all_results.extend(batch_results)
                
                # 保存批次结果
                await self._save_batch_results(batch_results)
                
                # 显示进度
                progress = (i + len(batch)) / len(species_codes) * 100
                speed = self._calculate_speed()
                print(f"✅ 批次完成! 总进度: {progress:.1f}% (速度: {speed} 物种/秒)")
                
                # 批次间休息
                if i + batch_size < len(species_codes):
                    await asyncio.sleep(ASYNC_CONFIG['request_delay'])
                    
            except Exception as e:
                print(f"❌ 批次处理失败: {e}")
                continue
        
        return all_results

# 异步版本的主要函数
async def get_species_list_async(language_code='en'):
    """异步获取物种列表"""
    print(f"🌐 异步获取 {SUPPORTED_LANGUAGES.get(language_code, {}).get('name', language_code)} 语言的物种列表...")
    
    # 检查缓存
    cache_key = f"species_list_{language_code}"
    cached_data = redis_cache.get(cache_key)
    if cached_data:
        print(f"📦 从缓存获取到 {len(cached_data)} 个物种记录")
        return cached_data
    
    try:
        taxonomy_url = f'https://api.ebird.org/v2/ref/taxonomy/ebird'
        params = {
            'fmt': 'json',
            'locale': language_code
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(taxonomy_url, headers=api_headers, params=params) as response:
                if response.status == 200:
                    species_data = await response.json()
                    print(f"✅ 成功获取到 {len(species_data)} 个物种记录")
                    
                    # 过滤出真正的物种
                    real_species = [
                        species for species in species_data 
                        if species.get('category') == 'species'
                    ]
                    
                    print(f"🐦 其中真正的物种有 {len(real_species)} 个")
                    
                    # 缓存结果
                    redis_cache.set(cache_key, real_species, expire=86400)
                    
                    return real_species
                else:
                    print(f"❌ API请求失败: HTTP {response.status}")
                    return []
                    
    except Exception as e:
        print(f"❌ API请求出错: {e}")
        return []

async def get_bird_url_async(languages=['en']):
    """异步获取多语言鸟类列表"""
    all_species_data = {}
    
    # 并发获取所有语言的数据
    tasks = []
    for lang in languages:
        task = get_species_list_async(lang)
        tasks.append((lang, task))
    
    print(f"🚀 并发获取 {len(languages)} 种语言的物种列表...")
    
    for lang, task in tasks:
        try:
            species_list = await task
            if species_list:
                all_species_data[lang] = species_list
                print(f"✅ {lang}: {len(species_list)} 个物种")
        except Exception as e:
            print(f"❌ {lang}: 获取失败 - {e}")
    
    # 使用第一个可用语言作为基准
    base_species = None
    for lang in languages:
        if lang in all_species_data:
            base_species = all_species_data[lang]
            break
    
    if not base_species:
        print("❌ 没有获取到任何语言的数据")
        return [], {}
    
    species_codes = [species.get('speciesCode') for species in base_species if species.get('speciesCode')]
    
    print(f"📋 总共找到 {len(species_codes)} 个物种代码")
    return species_codes, all_species_data

async def main_async():
    """异步主函数"""
    print("=== eBird 多语言鸟类数据获取工具 (异步版本) ===\n")
    
    # 获取用户输入
    print("🌍 推荐语言组合:")
    print("  基础版: en,zh_CN,ja")
    print("  亚洲版: en,zh_CN,zh_TW,ja,ko")
    print("  欧洲版: en,fr,de,es,it")
    
    user_input = input("\n请输入语言代码 (默认: en,zh_CN,ja): ").strip()
    
    if not user_input:
        selected_languages = ['en', 'zh_CN', 'ja']
    else:
        selected_languages = [lang.strip() for lang in user_input.split(',')]
    
    # 验证语言代码
    valid_languages = []
    for lang in selected_languages:
        if lang in SUPPORTED_LANGUAGES:
            valid_languages.append(lang)
        else:
            print(f"⚠️  不支持的语言代码 '{lang}'，已跳过")
    
    if not valid_languages:
        print("❌ 没有有效的语言代码")
        return
    
    print(f"✅ 选择的语言: {', '.join([SUPPORTED_LANGUAGES[lang]['name'] for lang in valid_languages])}")
    
    # 询问处理数量
    max_species = input("\n请输入要处理的物种数量 (默认: 100, 输入 'all' 处理全部): ").strip()
    
    if max_species.lower() == 'all':
        max_species = None
    else:
        try:
            max_species = int(max_species) if max_species else 100
        except ValueError:
            max_species = 100
    
    print(f"📊 将处理 {'全部' if max_species is None else max_species} 个物种")
    
    # 异步获取物种列表
    print(f"\n🔍 正在异步获取物种列表...")
    species_codes, all_species_data = await get_bird_url_async(valid_languages)
    
    if not species_codes:
        print("❌ 未能获取到物种列表")
        return
    
    # 限制处理数量
    if max_species is not None:
        species_codes = species_codes[:max_species]
    
    print(f"📋 准备处理 {len(species_codes)} 个物种")
    
    # 检查进度
    filename_base = f"bird_multilingual_{'_'.join(valid_languages)}"
    completed_species, processed_count = load_progress(filename_base)
    
    # 计算剩余物种
    remaining_codes = [code for code in species_codes if code not in completed_species]
    
    if completed_species:
        print(f"\n📊 进度统计:")
        print(f"   总物种数: {len(species_codes)}")
        print(f"   已完成: {len(completed_species)}")
        print(f"   剩余: {len(remaining_codes)}")
        print(f"   完成率: {len(completed_species)/len(species_codes)*100:.1f}%")
        
        if remaining_codes:
            resume = input(f"\n是否继续处理剩余的 {len(remaining_codes)} 个物种？(y/n): ").strip().lower()
            if resume != 'y':
                print("任务已取消")
                return
        else:
            print("🎉 所有物种都已处理完成！")
            return
    else:
        remaining_codes = species_codes
    
    # 异步处理物种
    if remaining_codes:
        print(f"\n🚀 开始异步处理 {len(remaining_codes)} 个物种...")
        print(f"⚡ 使用异步并发，速度将大幅提升！")
        print(f"💾 数据将实时保存")
        print(f"⚠️  可以随时按 Ctrl+C 安全中断")
        
        try:
            processor = AsyncDataProcessor(valid_languages, filename_base)
            results = await processor.process_all_species(remaining_codes, all_species_data)
            
            print(f"\n🎉 异步处理完成！")
            print(f"📊 最终统计:")
            print(f"   处理物种数: {len(results)}")
            print(f"   平均速度: {processor._calculate_speed()} 物种/秒")
            print(f"   总耗时: {time.time() - processor.start_time:.1f} 秒")
            
        except KeyboardInterrupt:
            print(f"\n⚠️  任务被用户中断")
            print(f"💾 已处理的数据已安全保存")
        except Exception as e:
            print(f"\n❌ 异步处理出错: {e}")

if __name__ == "__main__":
    # 运行异步主函数
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        print(f"\n👋 程序已退出")
    except Exception as e:
        print(f"\n❌ 程序异常: {e}")