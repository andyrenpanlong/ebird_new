# eBird 数据爬取工具 - 代理配置指南

## 概述

这个工具已经优化了反爬虫机制，包含以下特性：

- 🌐 **代理支持**: 支持HTTP/HTTPS/SOCKS5代理，自动轮换
- 📦 **Redis缓存**: 避免重复请求，提高效率
- 🎭 **用户代理轮换**: 随机User-Agent，模拟真实浏览器
- ⏱️ **智能延迟**: 随机请求间隔，避免被检测
- 🔄 **自动重试**: 失败自动重试，支持代理切换
- 💾 **断点续传**: 支持任务中断后继续执行

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置代理

#### 方法一：使用配置菜单（推荐）

运行程序后选择"代理配置"：

```bash
python ebird_data_fixed.py
# 选择 6. 代理配置
```

#### 方法二：直接编辑配置文件

编辑 `config.json` 文件：

```json
{
  "proxy": {
    "enabled": true,
    "proxies": [
      {
        "http": "http://127.0.0.1:7890",
        "https": "http://127.0.0.1:7890"
      },
      {
        "http": "socks5://127.0.0.1:1080",
        "https": "socks5://127.0.0.1:1080"
      }
    ],
    "rotation_strategy": "random",
    "retry_with_different_proxy": true,
    "max_proxy_retries": 3
  }
}
```

### 3. 配置Redis缓存（可选但推荐）

#### 安装Redis

**macOS:**
```bash
brew install redis
brew services start redis
```

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install redis-server
sudo systemctl start redis-server
```

**Windows:**
下载并安装 Redis for Windows

#### 配置Redis连接

运行程序后选择"Redis配置"：

```bash
python ebird_data_fixed.py
# 选择 7. Redis配置
```

## 代理配置详解

### 支持的代理类型

1. **HTTP代理**
   ```json
   {"http": "http://proxy.example.com:8080", "https": "http://proxy.example.com:8080"}
   ```

2. **HTTPS代理**
   ```json
   {"http": "https://proxy.example.com:8080", "https": "https://proxy.example.com:8080"}
   ```

3. **SOCKS5代理**
   ```json
   {"http": "socks5://127.0.0.1:1080", "https": "socks5://127.0.0.1:1080"}
   ```

4. **带认证的代理**
   ```json
   {"http": "http://username:password@proxy.example.com:8080", "https": "http://username:password@proxy.example.com:8080"}
   ```

### 常用代理服务

#### 本地代理工具
- **Clash**: 默认端口 7890
- **V2Ray**: 默认端口 1080
- **Shadowsocks**: 默认端口 1080

#### 配置示例

**Clash代理配置:**
```json
{
  "http": "http://127.0.0.1:7890",
  "https": "http://127.0.0.1:7890"
}
```

**V2Ray/Shadowsocks配置:**
```json
{
  "http": "socks5://127.0.0.1:1080",
  "https": "socks5://127.0.0.1:1080"
}
```

### 代理轮换策略

- **random**: 随机选择代理（推荐）
- **sequential**: 按顺序轮换代理

## Redis缓存配置

### 基本配置

```json
{
  "redis": {
    "host": "localhost",
    "port": 6379,
    "db": 0,
    "password": null
  }
}
```

### 远程Redis配置

```json
{
  "redis": {
    "host": "your-redis-server.com",
    "port": 6379,
    "db": 0,
    "password": "your-password"
  }
}
```

## 请求配置优化

### 调整请求参数

```json
{
  "request": {
    "timeout": 15,
    "max_retries": 3,
    "delay_range": [1.0, 3.0],
    "rate_limit_delay": [5, 15]
  }
}
```

参数说明：
- `timeout`: 请求超时时间（秒）
- `max_retries`: 最大重试次数
- `delay_range`: 请求间隔范围（秒）
- `rate_limit_delay`: 遇到速率限制时的等待时间范围（秒）

## 使用建议

### 1. 代理选择
- 优先使用稳定的付费代理服务
- 配置多个代理以提高成功率
- 定期测试代理可用性

### 2. 请求频率控制
- 不要设置过短的延迟时间
- 遇到429错误时适当增加延迟
- 使用Redis缓存避免重复请求

### 3. 监控和调试
- 观察控制台输出的状态信息
- 使用"查看系统状态"功能检查配置
- 定期清理失败的代理

### 4. 数据安全
- 定期备份爬取的数据
- 使用断点续传功能避免数据丢失
- 监控磁盘空间使用情况

## 故障排除

### 常见问题

1. **代理连接失败**
   - 检查代理服务器是否正常运行
   - 验证代理地址和端口是否正确
   - 确认防火墙设置

2. **Redis连接失败**
   - 确认Redis服务是否启动
   - 检查连接地址和端口
   - 验证密码设置

3. **请求被拒绝**
   - 增加请求延迟时间
   - 更换代理服务器
   - 检查User-Agent设置

4. **数据不完整**
   - 使用断点续传功能
   - 检查网络连接稳定性
   - 增加重试次数

### 调试技巧

1. **启用详细日志**
   - 观察控制台输出
   - 记录错误信息

2. **测试代理**
   - 使用"代理配置"中的测试功能
   - 手动验证代理可用性

3. **监控系统状态**
   - 定期查看"系统状态"
   - 监控Redis缓存使用情况

## 性能优化

### 1. 缓存策略
- 启用Redis缓存
- 合理设置缓存过期时间
- 定期清理过期缓存

### 2. 并发控制
- 避免过高的并发请求
- 使用合适的线程池大小
- 监控系统资源使用

### 3. 网络优化
- 选择低延迟的代理服务器
- 使用CDN加速（如适用）
- 优化DNS解析

## 法律声明

请确保您的使用符合以下要求：
- 遵守目标网站的robots.txt和服务条款
- 不要对服务器造成过大负载
- 仅用于合法的研究和学习目的
- 尊重数据版权和隐私政策

## 技术支持

如遇到问题，请：
1. 查看控制台错误信息
2. 检查配置文件格式
3. 验证网络连接
4. 更新依赖包版本

---

**注意**: 本工具仅供学习和研究使用，请遵守相关法律法规和网站服务条款。