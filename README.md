# eBird 多语言数据采集工具

## 🚀 最新版本特性

### eBird 多语言数据采集器（强烈推荐）
- **文件**: `ebird_data_fixed.py`
- **新增功能**: 
  - 🌐 **智能代理支持**: HTTP/HTTPS/SOCKS5代理自动轮换
  - 📦 **Redis缓存**: 避免重复请求，大幅提升效率
  - 🎭 **反爬虫优化**: 随机User-Agent、智能延迟、自动重试
  - 🌍 **多语言支持**: 支持70+种语言的鸟类名称
  - 💾 **断点续传**: 支持任务中断后继续执行
  - 📊 **实时进度**: 数据实时保存，进度可视化
  - ⚙️ **可视化配置**: 交互式代理和Redis配置界面

### 传统采集器
- **文件**: `ebird_comprehensive.py`
- **优点**: 结合多种数据源，数据完整，支持批量采集
- **功能**: 
  - 官方 API 数据（分类信息、观察记录）
  - 网页数据（描述、图片链接）
  - 自动保存 CSV 和 JSON 格式
- **使用**: `python ebird_comprehensive.py`

### 2. eBird API
- **优点**: 官方支持，稳定可靠，数据完整
- **缺点**: 需要申请 API key
- **使用**: `python ebird_api_example.py`
- **申请 API**: https://ebird.org/api/keygen

### 3. requests + BeautifulSoup
- **优点**: 轻量快速，资源占用少
- **缺点**: 可能被反爬虫机制阻止
- **使用**: `python ebird_scraper.py`

### 4. Playwright
- **优点**: 比 Selenium 快，支持现代 JS
- **缺点**: 需要下载浏览器
- **使用**: `python ebird_playwright.py`

## 🛠️ 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt

# 如果使用 Playwright
playwright install chromium
```

### 2. 配置代理（推荐）

运行程序并选择代理配置：
```bash
python ebird_data_fixed.py
# 选择 6. 代理配置
```

或直接编辑 `config.json` 文件：
```json
{
  "proxy": {
    "enabled": true,
    "proxies": [
      {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"},
      {"http": "socks5://127.0.0.1:1080", "https": "socks5://127.0.0.1:1080"}
    ]
  }
}
```

### 3. 配置Redis缓存（可选）

安装Redis：
```bash
# macOS
brew install redis && brew services start redis

# Ubuntu
sudo apt install redis-server && sudo systemctl start redis-server
```

### 4. 测试配置

```bash
python test_proxy_redis.py
```

### 5. 开始采集

```bash
python ebird_data_fixed.py
# 选择 1. 开始新任务
# 输入语言代码，如: en,zh,ja,es
```

## 📊 多语言采集器功能详解

### 主要特性

1. **智能代理管理**
   - 支持HTTP/HTTPS/SOCKS5代理
   - 自动代理轮换和故障切换
   - 代理健康检测和管理

2. **Redis缓存系统**
   - 自动缓存API响应和网页内容
   - 避免重复请求，提升效率
   - 可配置缓存过期时间

3. **反爬虫机制**
   - 随机User-Agent轮换
   - 智能请求延迟（1-3秒随机）
   - 遇到429错误自动延长等待时间
   - 失败自动重试机制

4. **多语言支持**
   - 支持70+种语言的鸟类名称
   - 一次采集获取多语言数据
   - 自动处理语言编码问题

5. **数据完整性**
   - API数据：学名、分类信息
   - 网页数据：描述、保护状态
   - 实时保存CSV和JSON格式
   - 支持断点续传

### 输出文件格式

**CSV文件**: `bird_multilingual_{languages}.csv`
- species_code: 物种代码
- scientific_name: 学名
- url: 物种页面链接
- common_name_{lang}_{language_name}: 各语言通用名
- family_scientific: 科学名
- family_common: 科通用名
- order: 目
- conservation_status: 保护状态
- description_en: 英文描述

**JSON文件**: `bird_multilingual_{languages}.json`
- 完整的结构化数据
- 包含所有字段的详细信息

**进度文件**: `bird_multilingual_{languages}.progress.json`
- 实时保存处理进度
- 支持断点续传

## 🌍 支持的语言

工具支持70+种语言，包括：

**亚洲语言**: 中文(zh)、日语(ja)、韩语(ko)、泰语(th)、越南语(vi)、印地语(hi)、阿拉伯语(ar)等
**欧洲语言**: 英语(en)、法语(fr)、德语(de)、西班牙语(es)、意大利语(it)、俄语(ru)等
**其他语言**: 葡萄牙语(pt)、荷兰语(nl)、瑞典语(sv)、波兰语(pl)等

### 推荐语言组合

- **基础版**: `en,zh,ja` - 英中日三语
- **亚洲版**: `en,zh,ja,ko,th,vi,hi` - 亚洲主要语言
- **欧洲版**: `en,fr,de,es,it,pt,ru` - 欧洲主要语言
- **全球版**: `en,zh,ja,ko,es,fr,de,it,pt,ru,ar,hi` - 全球主要语言

## 🛡️ 反爬虫机制

### 内置防护措施

1. **代理轮换**: 自动切换代理IP，避免IP封禁
2. **User-Agent轮换**: 模拟不同浏览器访问
3. **智能延迟**: 随机请求间隔，避免被检测为机器人
4. **错误处理**: 遇到429/403等错误自动重试
5. **缓存机制**: 避免重复请求相同数据

### 配置建议

- 使用稳定的代理服务
- 设置合理的请求延迟（1-3秒）
- 启用Redis缓存减少请求
- 监控请求成功率

## 📈 性能优化

### 推荐配置

1. **代理设置**
   - 配置3-5个稳定代理
   - 使用随机轮换策略
   - 定期测试代理可用性

2. **缓存策略**
   - 启用Redis缓存
   - API数据缓存24小时
   - 网页数据缓存12小时

3. **请求控制**
   - 请求间隔1-3秒随机
   - 遇到限制时延长等待时间
   - 最大重试3次

## 📋 使用案例

### 采集中英日三语鸟类数据
```bash
python ebird_data_fixed.py
# 选择: 1. 开始新任务
# 输入语言: en,zh,ja
# 处理数量: 100
```

### 继续未完成的任务
```bash
python ebird_data_fixed.py
# 选择: 2. 继续现有任务
# 选择对应的任务编号
```

### 查看任务统计
```bash
python ebird_data_fixed.py
# 选择: 3. 查看任务统计
# 查看数据完整性和处理进度
```

## 🔧 故障排除

### 常见问题

1. **代理连接失败**
   - 检查代理服务器状态
   - 验证代理地址和端口
   - 使用测试功能验证代理

2. **Redis连接失败**
   - 确认Redis服务已启动
   - 检查连接配置
   - 使用测试脚本验证连接

3. **数据采集中断**
   - 使用断点续传功能
   - 检查网络连接稳定性
   - 查看错误日志信息

### 调试工具

- `test_proxy_redis.py` - 测试代理和Redis配置
- 程序内置的"系统状态"功能
- 详细的控制台日志输出

## ⚖️ 使用须知

请确保您的使用符合以下要求：
- 遵守eBird网站的服务条款
- 不要对服务器造成过大负载
- 仅用于合法的研究和学习目的
- 尊重数据版权和隐私政策

---

**详细配置指南**: 请参阅 [PROXY_SETUP.md](PROXY_SETUP.md)