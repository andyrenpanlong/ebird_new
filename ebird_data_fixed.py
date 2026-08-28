import time
import requests
import json
import csv
import os
import random
import redis
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup
from urllib.parse import urlparse

# API配置
API_KEY = '5mfpqd8njkpj'
BASE_URL = 'https://api.ebird.org/v2'



# 配置文件加载
def load_config():
    """加载配置文件"""
    config_file = 'config.json'
    default_config = {
        "proxy": {
            "enabled": True,
            "proxies": [
                {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"},
                {"http": "socks5://127.0.0.1:1080", "https": "socks5://127.0.0.1:1080"}
            ],
            "rotation_strategy": "random",
            "retry_with_different_proxy": True,
            "max_proxy_retries": 3
        },
        "redis": {
            "host": "localhost",
            "port": 6379,
            "db": 0,
            "password": None
        },
        "request": {
            "timeout": 15,
            "max_retries": 3,
            "delay_range": [1.0, 3.0],
            "rate_limit_delay": [5, 15]
        }
    }
    
    try:
        if os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            print(f"✅ 已加载配置文件: {config_file}")
            return config
        else:
            # 创建默认配置文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, ensure_ascii=False, indent=2)
            print(f"📝 已创建默认配置文件: {config_file}")
            return default_config
    except Exception as e:
        print(f"⚠️  配置文件加载失败，使用默认配置: {e}")
        return default_config

def save_config(config):
    """保存配置文件"""
    config_file = 'config.json'
    try:
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"✅ 配置已保存到: {config_file}")
        return True
    except Exception as e:
        print(f"❌ 配置保存失败: {e}")
        return False

# 加载配置
CONFIG = load_config()
PROXY_CONFIG = CONFIG.get('proxy', {})
REDIS_CONFIG = CONFIG.get('redis', {})
REQUEST_CONFIG = CONFIG.get('request', {})

# 更新Redis配置以包含decode_responses
REDIS_CONFIG['decode_responses'] = True

# 用户代理池
USER_AGENTS = [
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0'
]

# 请求头配置
def get_random_headers():
    """获取随机请求头"""
    return {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0'
    }

# API请求头
api_headers = {
    'X-eBirdApiToken': API_KEY,
    'User-Agent': random.choice(USER_AGENTS)
}

# 代理管理器
class ProxyManager:
    def __init__(self, config):
        self.config = config
        self.proxies = config.get('proxies', [])
        self.current_index = 0
        self.failed_proxies = set()
        
    def get_proxy(self):
        """获取代理"""
        if not self.config.get('enabled', False) or not self.proxies:
            return None
            
        if self.config.get('rotation_strategy') == 'random':
            available_proxies = [p for i, p in enumerate(self.proxies) if i not in self.failed_proxies]
            if not available_proxies:
                # 重置失败代理列表
                self.failed_proxies.clear()
                available_proxies = self.proxies
            return random.choice(available_proxies)
        else:
            # 顺序轮换
            while self.current_index in self.failed_proxies and len(self.failed_proxies) < len(self.proxies):
                self.current_index = (self.current_index + 1) % len(self.proxies)
            
            if len(self.failed_proxies) >= len(self.proxies):
                # 重置失败代理列表
                self.failed_proxies.clear()
                self.current_index = 0
                
            proxy = self.proxies[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.proxies)
            return proxy
    
    def mark_proxy_failed(self, proxy):
        """标记代理失败"""
        if proxy in self.proxies:
            proxy_index = self.proxies.index(proxy)
            self.failed_proxies.add(proxy_index)
            print(f"⚠️  代理失败，已标记: {proxy}")

# Redis缓存管理器
class RedisCache:
    def __init__(self, config):
        self.config = config
        self.redis_client = None
        self.enabled = False
        self._init_redis()
    
    def _init_redis(self):
        """初始化Redis连接"""
        try:
            self.redis_client = redis.Redis(**self.config)
            # 测试连接
            self.redis_client.ping()
            self.enabled = True
            print("✅ Redis缓存已启用")
        except Exception as e:
            print(f"⚠️  Redis连接失败，缓存功能已禁用: {e}")
            self.enabled = False
    
    def get(self, key, default=None):
        """获取缓存"""
        if not self.enabled:
            return default
        try:
            value = self.redis_client.get(key)
            return json.loads(value) if value else default
        except Exception as e:
            print(f"⚠️  Redis读取失败: {e}")
            return default
    
    def set(self, key, value, expire=3600):
        """设置缓存"""
        if not self.enabled:
            return False
        try:
            self.redis_client.setex(key, expire, json.dumps(value, ensure_ascii=False))
            return True
        except Exception as e:
            print(f"⚠️  Redis写入失败: {e}")
            return False
    
    def exists(self, key):
        """检查缓存是否存在"""
        if not self.enabled:
            return False
        try:
            return self.redis_client.exists(key)
        except Exception as e:
            print(f"⚠️  Redis检查失败: {e}")
            return False

# 初始化管理器
proxy_manager = ProxyManager(PROXY_CONFIG)
redis_cache = RedisCache(REDIS_CONFIG)

# 支持的语言配置
SUPPORTED_LANGUAGES = {
    'en': {'name': 'English', 'locale': 'en'},
    'zh_TW': {'name': 'Traditional Chinese', 'locale': 'zh'}, # 中文(繁體)
    'zh_CN': {'name': 'Simplified Chinese', 'locale': 'zh_CN'}, # 中文(简体)
    'ja': {'name': 'Japanese', 'locale': 'ja'},
    'ko': {'name': 'Korean', 'locale': 'ko'},
    'es': {'name': 'Spanish', 'locale': 'es'},
    'fr': {'name': 'French', 'locale': 'fr'},
    'de': {'name': 'German', 'locale': 'de'},
    'it': {'name': 'Italian', 'locale': 'it'},
    'pt': {'name': 'Portuguese', 'locale': 'pt'},
    'ru': {'name': 'Russian', 'locale': 'ru'},
    'ar': {'name': 'Arabic', 'locale': 'ar'},
    'hi': {'name': 'Hindi', 'locale': 'hi'},
    'th': {'name': 'Thai', 'locale': 'th'},
    'vi': {'name': 'Vietnamese', 'locale': 'vi'},
    'id': {'name': 'Indonesian', 'locale': 'id'},
    'ms': {'name': 'Malay', 'locale': 'ms'},
    'tl': {'name': 'Filipino', 'locale': 'tl'},
    'nl': {'name': 'Dutch', 'locale': 'nl'},
    'sv': {'name': 'Swedish', 'locale': 'sv'},
    'da': {'name': 'Danish', 'locale': 'da'},
    'no': {'name': 'Norwegian', 'locale': 'no'},
    'fi': {'name': 'Finnish', 'locale': 'fi'},
    'pl': {'name': 'Polish', 'locale': 'pl'},
    'cs': {'name': 'Czech', 'locale': 'cs'},
    'hu': {'name': 'Hungarian', 'locale': 'hu'},
    'ro': {'name': 'Romanian', 'locale': 'ro'},
    'bg': {'name': 'Bulgarian', 'locale': 'bg'},
    'hr': {'name': 'Croatian', 'locale': 'hr'},
    'sk': {'name': 'Slovak', 'locale': 'sk'},
    'sl': {'name': 'Slovenian', 'locale': 'sl'},
    'et': {'name': 'Estonian', 'locale': 'et'},
    'lv': {'name': 'Latvian', 'locale': 'lv'},
    'lt': {'name': 'Lithuanian', 'locale': 'lt'},
    'el': {'name': 'Greek', 'locale': 'el'},
    'tr': {'name': 'Turkish', 'locale': 'tr'},
    'he': {'name': 'Hebrew', 'locale': 'he'},
    'fa': {'name': 'Persian', 'locale': 'fa'},
    'ur': {'name': 'Urdu', 'locale': 'ur'},
    'bn': {'name': 'Bengali', 'locale': 'bn'},
    'ta': {'name': 'Tamil', 'locale': 'ta'},
    'te': {'name': 'Telugu', 'locale': 'te'},
    'ml': {'name': 'Malayalam', 'locale': 'ml'},
    'kn': {'name': 'Kannada', 'locale': 'kn'},
    'gu': {'name': 'Gujarati', 'locale': 'gu'},
    'pa': {'name': 'Punjabi', 'locale': 'pa'},
    'mr': {'name': 'Marathi', 'locale': 'mr'},
    'ne': {'name': 'Nepali', 'locale': 'ne'},
    'si': {'name': 'Sinhala', 'locale': 'si'},
    'my': {'name': 'Myanmar', 'locale': 'my'},
    'km': {'name': 'Khmer', 'locale': 'km'},
    'lo': {'name': 'Lao', 'locale': 'lo'},
    'ka': {'name': 'Georgian', 'locale': 'ka'},
    'hy': {'name': 'Armenian', 'locale': 'hy'},
    'az': {'name': 'Azerbaijani', 'locale': 'az'},
    'kk': {'name': 'Kazakh', 'locale': 'kk'},
    'ky': {'name': 'Kyrgyz', 'locale': 'ky'},
    'uz': {'name': 'Uzbek', 'locale': 'uz'},
    'tg': {'name': 'Tajik', 'locale': 'tg'},
    'mn': {'name': 'Mongolian', 'locale': 'mn'},
    'bo': {'name': 'Tibetan', 'locale': 'bo'},
    'dz': {'name': 'Dzongkha', 'locale': 'dz'},
    'am': {'name': 'Amharic', 'locale': 'am'},
    'sw': {'name': 'Swahili', 'locale': 'sw'},
    'zu': {'name': 'Zulu', 'locale': 'zu'},
    'xh': {'name': 'Xhosa', 'locale': 'xh'},
    'af': {'name': 'Afrikaans', 'locale': 'af'},
    'is': {'name': 'Icelandic', 'locale': 'is'},
    'fo': {'name': 'Faroese', 'locale': 'fo'},
    'ga': {'name': 'Irish', 'locale': 'ga'},
    'gd': {'name': 'Scottish Gaelic', 'locale': 'gd'},
    'cy': {'name': 'Welsh', 'locale': 'cy'},
    'br': {'name': 'Breton', 'locale': 'br'},
    'eu': {'name': 'Basque', 'locale': 'eu'},
    'ca': {'name': 'Catalan', 'locale': 'ca'},
    'gl': {'name': 'Galician', 'locale': 'gl'},
    'mt': {'name': 'Maltese', 'locale': 'mt'},
    'sq': {'name': 'Albanian', 'locale': 'sq'},
    'mk': {'name': 'Macedonian', 'locale': 'mk'},
    'sr': {'name': 'Serbian', 'locale': 'sr'},
    'bs': {'name': 'Bosnian', 'locale': 'bs'},
    'me': {'name': 'Montenegrin', 'locale': 'me'}
}

def make_request_with_proxy(url, headers=None, params=None, timeout=None, max_retries=None):
    """使用代理发送请求，支持重试和代理轮换"""
    if headers is None:
        headers = {}
    if timeout is None:
        timeout = REQUEST_CONFIG.get('timeout', 15)
    if max_retries is None:
        max_retries = REQUEST_CONFIG.get('max_retries', 3)
    
    for attempt in range(max_retries):
        proxy = proxy_manager.get_proxy()
        current_headers = headers.copy()
        
        # 添加随机User-Agent（如果没有指定）
        if 'User-Agent' not in current_headers:
            current_headers.update(get_random_headers())
        
        try:
            print(f"🌐 请求 {url} (尝试 {attempt + 1}/{max_retries})" + (f" 通过代理" if proxy else ""))
            
            response = requests.get(
                url, 
                headers=current_headers, 
                params=params,
                proxies=proxy,
                timeout=timeout,
                verify=True
            )
            
            if response.status_code == 200:
                return response
            elif response.status_code == 429:
                # 速率限制，等待更长时间
                delay_range = REQUEST_CONFIG.get('rate_limit_delay', [5, 15])
                wait_time = random.uniform(delay_range[0], delay_range[1])
                print(f"⚠️  遇到速率限制，等待 {wait_time:.1f} 秒...")
                time.sleep(wait_time)
                continue
            elif response.status_code in [403, 404, 503]:
                # 可能被封，尝试换代理
                if proxy and PROXY_CONFIG.get('retry_with_different_proxy', True):
                    proxy_manager.mark_proxy_failed(proxy)
                    print(f"⚠️  状态码 {response.status_code}，尝试更换代理...")
                    continue
            else:
                print(f"⚠️  HTTP状态码: {response.status_code}")
                
        except requests.exceptions.ProxyError as e:
            if proxy:
                proxy_manager.mark_proxy_failed(proxy)
                print(f"❌ 代理错误: {e}")
            continue
        except requests.exceptions.Timeout as e:
            print(f"⚠️  请求超时: {e}")
            continue
        except requests.exceptions.RequestException as e:
            print(f"❌ 请求异常: {e}")
            if proxy and "proxy" in str(e).lower():
                proxy_manager.mark_proxy_failed(proxy)
            continue
        
        # 请求间隔
        if attempt < max_retries - 1:
            wait_time = random.uniform(2, 8) * (attempt + 1)
            print(f"⏳ 等待 {wait_time:.1f} 秒后重试...")
            time.sleep(wait_time)
    
    print(f"❌ 请求失败，已尝试 {max_retries} 次")
    return None

def get_species_list_for_language(language_code='en'):
    """获取指定语言的物种列表"""
    print(f"正在获取 {SUPPORTED_LANGUAGES.get(language_code, {}).get('name', language_code)} 语言的物种列表...")
    
    # 检查缓存
    cache_key = f"species_list_{language_code}"
    cached_data = redis_cache.get(cache_key)
    if cached_data:
        print(f"📦 从缓存获取到 {len(cached_data)} 个物种记录")
        return cached_data
    
    try:
        taxonomy_url = f'{BASE_URL}/ref/taxonomy/ebird'
        params = {
            'fmt': 'json',
            'locale': language_code
        }
        
        # 使用代理请求
        response = make_request_with_proxy(taxonomy_url, headers=api_headers, params=params)
        
        if response and response.status_code == 200:
            species_data = response.json()
            print(f"成功获取到 {len(species_data)} 个物种记录")
            
            # 过滤出真正的物种（排除杂交种、斜杠物种等）
            real_species = [
                species for species in species_data 
                if species.get('category') == 'species'
            ]
            
            print(f"其中真正的物种有 {len(real_species)} 个")
            
            # 缓存结果（缓存24小时）
            redis_cache.set(cache_key, real_species, expire=86400)
            
            return real_species
            
        else:
            print(f"API请求失败")
            return []
            
    except Exception as e:
        print(f"API请求出错: {e}")
        return []

def get_bird_url(languages=['en']):
    """使用eBird API获取多语言鸟类列表"""
    all_species_data = {}
    
    for lang in languages:
        species_list = get_species_list_for_language(lang)
        if species_list:
            all_species_data[lang] = species_list
    
    # 使用英语作为基准，获取所有物种代码
    base_species = all_species_data.get('en', [])
    if not base_species and all_species_data:
        # 如果没有英语数据，使用第一个可用语言作为基准
        base_species = list(all_species_data.values())[0]
    
    species_codes = [species.get('speciesCode') for species in base_species if species.get('speciesCode')]
    
    print(f"总共找到 {len(species_codes)} 个物种代码")
    return species_codes, all_species_data

def save_detail_multilingual(species_data, filename='bird_details_multilingual.csv'):
    """保存多语言鸟类详情到CSV文件"""
    with open(filename, 'a+', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(species_data)

def create_csv_header(languages):
    """创建多语言CSV文件头"""
    header = ['species_code', 'scientific_name', 'url']
    
    # 为每种语言添加通用名列
    for lang in languages:
        lang_name = SUPPORTED_LANGUAGES.get(lang, {}).get('name', lang)
        header.append(f'common_name_{lang}_{lang_name}')
    
    # 添加其他信息列
    header.extend(['family_scientific', 'family_common', 'order', 'conservation_status', 'description_en'])
    
    return header

def get_multilingual_species_info(species_code, all_species_data, languages):
    """获取多语言物种信息"""
    species_info = {
        'species_code': species_code,
        'scientific_name': '',
        'url': f"https://ebird.org/species/{species_code}",
        'family_scientific': '',
        'family_common': '',
        'order': '',
        'conservation_status': '',
        'description_en': ''
    }
    
    # 为每种语言添加通用名
    for lang in languages:
        species_info[f'common_name_{lang}'] = ''
    
    # 从各语言数据中提取信息
    for lang, species_list in all_species_data.items():
        for species in species_list:
            if species.get('speciesCode') == species_code:
                # 设置基本信息（使用第一个找到的）
                if not species_info['scientific_name']:
                    species_info['scientific_name'] = species.get('sciName', '')
                    species_info['family_scientific'] = species.get('familySciName', '')
                    species_info['family_common'] = species.get('familyComName', '')
                    species_info['order'] = species.get('order', '')
                
                # 设置该语言的通用名
                species_info[f'common_name_{lang}'] = species.get('comName', '')
                break
    
    return species_info

def get_species_web_details(species_code, max_retries=3):
    """从网页获取物种详细描述"""
    url = f"https://ebird.org/species/{species_code}"
    
    # 检查缓存
    cache_key = f"species_details_{species_code}"
    cached_data = redis_cache.get(cache_key)
    if cached_data:
        print(f"📦 从缓存获取物种详情: {species_code}")
        return cached_data
    
    # 使用代理请求
    response = make_request_with_proxy(url, timeout=15, max_retries=max_retries)
    
    if response and response.status_code == 200:
        try:
            bs = BeautifulSoup(response.text, 'html5lib')
            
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
                elem = bs.select_one(selector)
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
                elem = bs.select_one(selector)
                if elem:
                    description = elem.text.replace('\r', '').replace('\n', ' ').replace('\t', '').strip()
                    if len(description) > 50:  # 确保获取到有意义的描述
                        break
            
            result = {
                'conservation_status': conservation_status,
                'description_en': description
            }
            
            # 缓存结果（缓存12小时）
            redis_cache.set(cache_key, result, expire=43200)
            
            return result
            
        except Exception as e:
            print(f"解析网页内容失败: {e}")
    
    return {'conservation_status': '', 'description_en': ''}

def process_species_incremental(species_codes, all_species_data, languages, filename_base, start_idx=0):
    """增量处理物种信息，实时保存"""
    processed_count = 0
    total_count = len(species_codes)
    
    # 创建CSV文件（如果不存在）
    csv_filename = f"{filename_base}.csv"
    json_filename = f"{filename_base}.json"
    progress_filename = f"{filename_base}.progress.json"
    
    # 检查CSV文件是否存在，如果不存在则创建头部
    csv_exists = os.path.exists(csv_filename)
    if not csv_exists:
        header = create_csv_header(languages)
        with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(header)
        print(f"创建CSV文件: {csv_filename}")
    
    # 加载现有的JSON数据
    existing_json_data = []
    if os.path.exists(json_filename):
        try:
            with open(json_filename, 'r', encoding='utf-8') as f:
                existing_json_data = json.load(f)
            print(f"加载现有JSON数据: {len(existing_json_data)} 条记录")
        except:
            existing_json_data = []
    
    for i, species_code in enumerate(species_codes):
        try:
            current_idx = start_idx + i + 1
            print(f"处理物种 {current_idx}/{start_idx + total_count}: {species_code}")
            
            # 获取多语言基本信息
            species_info = get_multilingual_species_info(species_code, all_species_data, languages)
            
            # 获取网页详细信息
            web_details = get_species_web_details(species_code)
            species_info.update(web_details)
            
            # 立即保存到CSV文件
            header = create_csv_header(languages)
            row = [species_info.get(col, '') for col in header]
            
            with open(csv_filename, 'a', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(row)
            
            # 添加到JSON数据并保存
            existing_json_data.append(species_info)
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(existing_json_data, f, ensure_ascii=False, indent=2)
            
            # 更新进度文件
            progress_data = {
                'processed_count': current_idx,
                'total_count': start_idx + total_count,
                'last_processed': species_code,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'languages': languages,
                'completed_species': [item['species_code'] for item in existing_json_data]
            }
            
            with open(progress_filename, 'w', encoding='utf-8') as f:
                json.dump(progress_data, f, ensure_ascii=False, indent=2)
            
            processed_count += 1
            
            # 每处理10个物种显示一次进度
            if processed_count % 10 == 0:
                print(f"✅ 已处理 {processed_count}/{total_count} 个物种，数据已实时保存")
            
            # 智能延迟避免请求过快
            delay_range = REQUEST_CONFIG.get('delay_range', [1.0, 3.0])
            delay = random.uniform(delay_range[0], delay_range[1])
            time.sleep(delay)
            
        except KeyboardInterrupt:
            print(f"\n⚠️  用户中断，已处理 {processed_count} 个物种")
            print(f"数据已保存到:")
            print(f"  - CSV: {csv_filename}")
            print(f"  - JSON: {json_filename}")
            print(f"  - 进度: {progress_filename}")
            raise
        except Exception as e:
            print(f"❌ 处理物种 {species_code} 时出错: {e}")
            continue
    
    print(f"✅ 批次处理完成！共处理 {processed_count} 个物种")
    return existing_json_data

def save_progress(results, filename):
    """保存进度到文件"""
    try:
        with open(f"{filename}.progress.json", 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"进度已保存到 {filename}.progress.json")
    except Exception as e:
        print(f"保存进度失败: {e}")

def load_progress(filename):
    """从文件加载进度"""
    progress_filename = f"{filename}.progress.json"
    try:
        with open(progress_filename, 'r', encoding='utf-8') as f:
            progress_data = json.load(f)
        
        if isinstance(progress_data, dict) and 'completed_species' in progress_data:
            # 新格式的进度文件
            completed_species = set(progress_data['completed_species'])
            processed_count = progress_data.get('processed_count', 0)
            last_processed = progress_data.get('last_processed', '')
            timestamp = progress_data.get('timestamp', '')
            
            print(f"📂 从进度文件加载:")
            print(f"   已完成物种: {len(completed_species)} 个")
            print(f"   最后处理: {last_processed}")
            print(f"   时间戳: {timestamp}")
            
            return completed_species, processed_count
        else:
            # 旧格式的进度文件（兼容性）
            if isinstance(progress_data, list):
                completed_species = {item.get('species_code') for item in progress_data if item.get('species_code')}
                return completed_species, len(completed_species)
            
    except FileNotFoundError:
        print("📂 未找到进度文件，从头开始")
        return set(), 0
    except Exception as e:
        print(f"❌ 加载进度失败: {e}")
        return set(), 0

def export_to_csv(results, languages, filename='bird_details_multilingual.csv'):
    """将结果导出到CSV文件"""
    if not results:
        print("没有数据可导出")
        return
    
    header = create_csv_header(languages)
    
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(header)
        
        for species_info in results:
            row = []
            for col in header:
                row.append(species_info.get(col, ''))
            writer.writerow(row)
    
    print(f"数据已导出到 {filename}")

def export_to_json(results, filename='bird_details_multilingual.json'):
    """将结果导出到JSON文件"""
    if not results:
        print("没有数据可导出")
        return
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"数据已导出到 {filename}")

def get_available_languages():
    """获取可用的语言列表"""
    print("支持的语言:")
    for code, info in SUPPORTED_LANGUAGES.items():
        print(f"  {code}: {info['name']}")
    return list(SUPPORTED_LANGUAGES.keys())

def show_existing_tasks():
    """显示现有的任务进度"""
    print("\n📋 现有任务:")
    progress_files = [f for f in os.listdir('.') if f.endswith('.progress.json') and f.startswith('bird_multilingual_')]
    
    if not progress_files:
        print("   暂无进行中的任务")
        return []
    
    tasks = []
    for progress_file in progress_files:
        try:
            with open(progress_file, 'r', encoding='utf-8') as f:
                progress_data = json.load(f)
            
            if isinstance(progress_data, dict):
                languages = progress_data.get('languages', [])
                processed_count = progress_data.get('processed_count', 0)
                total_count = progress_data.get('total_count', 0)
                timestamp = progress_data.get('timestamp', '')
                
                task_name = progress_file.replace('.progress.json', '')
                completion_rate = (processed_count / total_count * 100) if total_count > 0 else 0
                
                print(f"   📁 {task_name}")
                print(f"      语言: {', '.join(languages)}")
                print(f"      进度: {processed_count}/{total_count} ({completion_rate:.1f}%)")
                print(f"      更新: {timestamp}")
                print()
                
                tasks.append({
                    'name': task_name,
                    'languages': languages,
                    'progress': f"{processed_count}/{total_count}",
                    'completion': completion_rate
                })
        except:
            continue
    
    return tasks

def cleanup_task(task_name):
    """清理指定任务的所有文件"""
    files_to_remove = [
        f"{task_name}.csv",
        f"{task_name}.json", 
        f"{task_name}.progress.json"
    ]
    
    removed_files = []
    for filename in files_to_remove:
        if os.path.exists(filename):
            try:
                os.remove(filename)
                removed_files.append(filename)
            except Exception as e:
                print(f"❌ 删除文件 {filename} 失败: {e}")
    
    if removed_files:
        print(f"🗑️  已删除文件: {', '.join(removed_files)}")
    else:
        print("⚠️  未找到相关文件")

def show_task_statistics(task_name):
    """显示任务详细统计"""
    json_file = f"{task_name}.json"
    progress_file = f"{task_name}.progress.json"
    
    if not os.path.exists(json_file):
        print(f"❌ 未找到数据文件: {json_file}")
        return
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if os.path.exists(progress_file):
            with open(progress_file, 'r', encoding='utf-8') as f:
                progress = json.load(f)
        else:
            progress = {}
        
        print(f"\n📊 任务统计: {task_name}")
        print(f"   总记录数: {len(data)}")
        print(f"   语言数量: {len(progress.get('languages', []))}")
        print(f"   语言列表: {', '.join(progress.get('languages', []))}")
        
        # 统计有效数据
        with_description = len([item for item in data if item.get('description_en')])
        with_conservation = len([item for item in data if item.get('conservation_status')])
        
        print(f"   有描述: {with_description} ({with_description/len(data)*100:.1f}%)")
        print(f"   有保护状态: {with_conservation} ({with_conservation/len(data)*100:.1f}%)")
        
        # 统计各语言的数据完整性
        languages = progress.get('languages', [])
        for lang in languages:
            lang_key = f'common_name_{lang}'
            with_lang_name = len([item for item in data if item.get(lang_key)])
            print(f"   {lang}语言名称: {with_lang_name} ({with_lang_name/len(data)*100:.1f}%)")
        
        print(f"   最后更新: {progress.get('timestamp', '未知')}")
        
    except Exception as e:
        print(f"❌ 读取统计信息失败: {e}")

def show_proxy_status():
    """显示代理状态"""
    print("\n🌐 代理配置状态:")
    print(f"   代理启用: {'是' if PROXY_CONFIG.get('enabled', False) else '否'}")
    print(f"   代理数量: {len(PROXY_CONFIG.get('proxies', []))}")
    print(f"   轮换策略: {PROXY_CONFIG.get('rotation_strategy', 'random')}")
    print(f"   失败重试: {'是' if PROXY_CONFIG.get('retry_with_different_proxy', True) else '否'}")
    print(f"   最大重试: {PROXY_CONFIG.get('max_proxy_retries', 3)}")
    
    if PROXY_CONFIG.get('enabled', False) and PROXY_CONFIG.get('proxies'):
        print("   代理列表:")
        for i, proxy in enumerate(PROXY_CONFIG['proxies']):
            status = "❌ 失败" if i in proxy_manager.failed_proxies else "✅ 可用"
            proxy_str = proxy.get('http', proxy.get('https', '未知'))
            print(f"     {i+1}. {proxy_str} - {status}")
    
    print(f"\n📦 Redis缓存状态:")
    print(f"   缓存启用: {'是' if redis_cache.enabled else '否'}")
    if redis_cache.enabled:
        print(f"   连接地址: {REDIS_CONFIG['host']}:{REDIS_CONFIG['port']}")
        print(f"   数据库: {REDIS_CONFIG['db']}")
    else:
        print("   ⚠️  Redis未连接，缓存功能已禁用")

def configure_proxy():
    """配置代理设置"""
    print("\n🌐 代理配置")
    print("当前代理状态:")
    show_proxy_status()
    
    print("\n请选择操作:")
    print("  1. 启用/禁用代理")
    print("  2. 添加代理")
    print("  3. 删除代理")
    print("  4. 测试代理")
    print("  5. 重置失败代理")
    print("  0. 返回主菜单")
    
    choice = input("请输入选项: ").strip()
    
    if choice == '1':
        current_status = PROXY_CONFIG.get('enabled', False)
        new_status = not current_status
        PROXY_CONFIG['enabled'] = new_status
        CONFIG['proxy'] = PROXY_CONFIG
        save_config(CONFIG)
        print(f"✅ 代理已{'启用' if new_status else '禁用'}")
        
    elif choice == '2':
        print("\n添加代理 (格式示例):")
        print("  HTTP: http://proxy.example.com:8080")
        print("  HTTPS: https://proxy.example.com:8080")
        print("  SOCKS5: socks5://127.0.0.1:1080")
        
        proxy_url = input("请输入代理URL: ").strip()
        if proxy_url:
            # 解析代理URL
            parsed = urlparse(proxy_url)
            if parsed.scheme in ['http', 'https', 'socks5']:
                proxy_dict = {'http': proxy_url, 'https': proxy_url}
                PROXY_CONFIG['proxies'].append(proxy_dict)
                CONFIG['proxy'] = PROXY_CONFIG
                save_config(CONFIG)
                print(f"✅ 代理已添加: {proxy_url}")
            else:
                print("❌ 无效的代理格式")
        
    elif choice == '3':
        if not PROXY_CONFIG.get('proxies'):
            print("❌ 没有代理可删除")
            return
            
        print("\n选择要删除的代理:")
        for i, proxy in enumerate(PROXY_CONFIG['proxies']):
            proxy_str = proxy.get('http', proxy.get('https', '未知'))
            print(f"  {i+1}. {proxy_str}")
        
        try:
            idx = int(input("请输入代理编号: ")) - 1
            if 0 <= idx < len(PROXY_CONFIG['proxies']):
                removed_proxy = PROXY_CONFIG['proxies'].pop(idx)
                proxy_str = removed_proxy.get('http', removed_proxy.get('https', '未知'))
                CONFIG['proxy'] = PROXY_CONFIG
                save_config(CONFIG)
                print(f"✅ 已删除代理: {proxy_str}")
            else:
                print("❌ 无效的代理编号")
        except ValueError:
            print("❌ 请输入有效的数字")
            
    elif choice == '4':
        print("\n🧪 测试代理连接...")
        test_url = "https://httpbin.org/ip"
        
        for i, proxy in enumerate(PROXY_CONFIG.get('proxies', [])):
            proxy_str = proxy.get('http', proxy.get('https', '未知'))
            print(f"测试代理 {i+1}: {proxy_str}")
            
            try:
                response = requests.get(test_url, proxies=proxy, timeout=10)
                if response.status_code == 200:
                    ip_info = response.json()
                    print(f"  ✅ 连接成功，IP: {ip_info.get('origin', '未知')}")
                else:
                    print(f"  ❌ 连接失败，状态码: {response.status_code}")
            except Exception as e:
                print(f"  ❌ 连接失败: {e}")
                
    elif choice == '5':
        proxy_manager.failed_proxies.clear()
        print("✅ 已重置失败代理列表")
        
    elif choice == '0':
        return
    else:
        print("❌ 无效选项")

def configure_redis():
    """配置Redis设置"""
    global redis_cache
    print("\n📦 Redis配置")
    print("当前Redis状态:")
    print(f"   连接地址: {REDIS_CONFIG['host']}:{REDIS_CONFIG['port']}")
    print(f"   数据库: {REDIS_CONFIG['db']}")
    print(f"   状态: {'✅ 已连接' if redis_cache.enabled else '❌ 未连接'}")
    
    print("\n请选择操作:")
    print("  1. 修改连接地址")
    print("  2. 修改端口")
    print("  3. 修改数据库")
    print("  4. 设置密码")
    print("  5. 测试连接")
    print("  6. 重新连接")
    print("  0. 返回主菜单")
    
    choice = input("请输入选项: ").strip()
    
    if choice == '1':
        new_host = input(f"请输入新的Redis地址 (当前: {REDIS_CONFIG['host']}): ").strip()
        if new_host:
            REDIS_CONFIG['host'] = new_host
            CONFIG['redis'] = REDIS_CONFIG
            save_config(CONFIG)
            print(f"✅ Redis地址已更新为: {new_host}")
            
    elif choice == '2':
        try:
            new_port = int(input(f"请输入新的Redis端口 (当前: {REDIS_CONFIG['port']}): ").strip())
            REDIS_CONFIG['port'] = new_port
            CONFIG['redis'] = REDIS_CONFIG
            save_config(CONFIG)
            print(f"✅ Redis端口已更新为: {new_port}")
        except ValueError:
            print("❌ 请输入有效的端口号")
            
    elif choice == '3':
        try:
            new_db = int(input(f"请输入新的数据库编号 (当前: {REDIS_CONFIG['db']}): ").strip())
            REDIS_CONFIG['db'] = new_db
            CONFIG['redis'] = REDIS_CONFIG
            save_config(CONFIG)
            print(f"✅ Redis数据库已更新为: {new_db}")
        except ValueError:
            print("❌ 请输入有效的数据库编号")
            
    elif choice == '4':
        new_password = input("请输入Redis密码 (留空表示无密码): ").strip()
        REDIS_CONFIG['password'] = new_password if new_password else None
        CONFIG['redis'] = REDIS_CONFIG
        save_config(CONFIG)
        print("✅ Redis密码已更新")
        
    elif choice == '5':
        print("🧪 测试Redis连接...")
        try:
            test_redis = redis.Redis(**REDIS_CONFIG)
            test_redis.ping()
            print("✅ Redis连接测试成功")
        except Exception as e:
            print(f"❌ Redis连接测试失败: {e}")
            
    elif choice == '6':
        print("🔄 重新连接Redis...")
        redis_cache = RedisCache(REDIS_CONFIG)
        
    elif choice == '0':
        return
    else:
        print("❌ 无效选项")

def main():
    """主函数"""
    print("=== eBird 多语言鸟类数据获取工具 ===")
    
    # 显示现有任务
    existing_tasks = show_existing_tasks()
    
    # 主菜单
    print("\n🎯 请选择操作:")
    print("  1. 开始新任务")
    print("  2. 继续现有任务")
    print("  3. 查看任务统计")
    print("  4. 清理任务文件")
    print("  5. 显示支持的语言")
    print("  6. 代理配置")
    print("  7. Redis配置")
    print("  8. 查看系统状态")
    print("  0. 退出")
    
    choice = input("\n请输入选项 (默认: 1): ").strip()
    
    if choice == '0':
        print("👋 再见！")
        return
    elif choice == '2':
        if not existing_tasks:
            print("❌ 没有现有任务可继续")
            return
        print("\n📋 选择要继续的任务:")
        for i, task in enumerate(existing_tasks):
            print(f"  {i+1}. {task['name']} ({task['progress']}, {task['completion']:.1f}%)")
        
        try:
            task_idx = int(input("请输入任务编号: ")) - 1
            if 0 <= task_idx < len(existing_tasks):
                selected_task = existing_tasks[task_idx]
                valid_languages = selected_task['languages']
                print(f"继续任务: {selected_task['name']}")
            else:
                print("❌ 无效的任务编号")
                return
        except ValueError:
            print("❌ 请输入有效的数字")
            return
    elif choice == '3':
        if not existing_tasks:
            print("❌ 没有任务可查看")
            return
        print("\n📋 选择要查看的任务:")
        for i, task in enumerate(existing_tasks):
            print(f"  {i+1}. {task['name']}")
        
        try:
            task_idx = int(input("请输入任务编号: ")) - 1
            if 0 <= task_idx < len(existing_tasks):
                show_task_statistics(existing_tasks[task_idx]['name'])
            else:
                print("❌ 无效的任务编号")
        except ValueError:
            print("❌ 请输入有效的数字")
        return
    elif choice == '4':
        if not existing_tasks:
            print("❌ 没有任务可清理")
            return
        print("\n📋 选择要清理的任务:")
        for i, task in enumerate(existing_tasks):
            print(f"  {i+1}. {task['name']}")
        
        try:
            task_idx = int(input("请输入任务编号: ")) - 1
            if 0 <= task_idx < len(existing_tasks):
                task_name = existing_tasks[task_idx]['name']
                confirm = input(f"确认删除任务 '{task_name}' 的所有文件？(y/n): ").strip().lower()
                if confirm == 'y':
                    cleanup_task(task_name)
                else:
                    print("❌ 操作已取消")
            else:
                print("❌ 无效的任务编号")
        except ValueError:
            print("❌ 请输入有效的数字")
        return
    elif choice == '5':
        print("\n🌍 支持的语言:")
        get_available_languages()
        return
    elif choice == '6':
        configure_proxy()
        return
    elif choice == '7':
        configure_redis()
        return
    elif choice == '8':
        show_proxy_status()
        return
    else:
        # 默认选择1：开始新任务
        print("\n🌍 可用语言列表:")
        available_langs = get_available_languages()
        
        # 用户选择语言
        print("\n请选择要获取的语言 (用逗号分隔，例如: en,zh,ja,es):")
        print("推荐组合:")
        print("  基础版: en,zh,ja")
        print("  亚洲版: en,zh,ja,ko,th,vi,hi")
        print("  欧洲版: en,fr,de,es,it,pt,ru")
        print("  全球版: en,zh,ja,ko,es,fr,de,it,pt,ru,ar,hi")
        
        user_input = input("请输入语言代码 (默认: en,zh,ja): ").strip()
        
        if not user_input:
            selected_languages = ['en', 'zh', 'ja']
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
        
        print(f"\n✅ 选择的语言: {', '.join([SUPPORTED_LANGUAGES[lang]['name'] for lang in valid_languages])}")
    
    # 询问处理数量
    max_species = input("\n请输入要处理的物种数量 (默认: 50, 输入 'all' 处理全部): ").strip()
    
    if max_species.lower() == 'all':
        max_species = None
    else:
        try:
            max_species = int(max_species) if max_species else 50
        except ValueError:
            max_species = 50
    
    print(f"📊 将处理 {'全部' if max_species is None else max_species} 个物种")
    
    # 获取物种列表
    print("\n🔍 正在获取物种列表...")
    species_codes, all_species_data = get_bird_url(valid_languages)
    
    if not species_codes:
        print("❌ 未能获取到物种列表")
        return
    
    # 限制处理数量
    if max_species is not None:
        species_codes = species_codes[:max_species]
    
    print(f"📋 准备处理 {len(species_codes)} 个物种")
    
    # 检查是否有进度文件
    filename_base = f"bird_multilingual_{'_'.join(valid_languages)}"
    completed_species, processed_count = load_progress(filename_base)
    
    # 计算剩余需要处理的物种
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
        processed_count = 0
    
    # 处理物种
    if remaining_codes:
        print(f"\n🚀 开始处理 {len(remaining_codes)} 个物种...")
        print(f"💾 数据将实时保存到文件中")
        print(f"⚠️  可以随时按 Ctrl+C 安全中断，下次运行时会自动续传")
        
        try:
            final_results = process_species_incremental(
                remaining_codes, 
                all_species_data, 
                valid_languages, 
                filename_base, 
                processed_count
            )
            
            # 最终统计
            print(f"\n🎉 任务完成！")
            print(f"📊 最终统计:")
            print(f"   总物种数: {len(final_results)}")
            print(f"   包含语言: {len(valid_languages)} 种")
            print(f"   有描述的物种: {len([r for r in final_results if r.get('description_en')])}")
            print(f"   有保护状态的物种: {len([r for r in final_results if r.get('conservation_status')])}")
            
            print(f"\n📁 生成的文件:")
            print(f"   CSV文件: {filename_base}.csv")
            print(f"   JSON文件: {filename_base}.json")
            print(f"   进度文件: {filename_base}.progress.json")
            
        except KeyboardInterrupt:
            print(f"\n⚠️  任务被用户中断")
            print(f"💾 已处理的数据已安全保存")
            print(f"🔄 下次运行时输入相同的语言组合即可继续")
        except Exception as e:
            print(f"\n❌ 任务执行出错: {e}")
            print(f"💾 已处理的数据已保存")
            print(f"🔄 可以重新运行程序继续处理")
    
    else:
        print("✅ 所有物种都已处理完成！")

if __name__ == "__main__":
    main()