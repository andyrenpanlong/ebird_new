#!/usr/bin/env python3
"""
eBird 数据获取工具启动器
帮助用户选择合适的版本
"""

import os
import sys
import subprocess

def show_version_comparison():
    """显示版本对比"""
    print("=== eBird 数据获取工具 ===\n")
    
    print("📊 版本对比:")
    print()
    print("┌─────────────┬─────────────────┬─────────────────┐")
    print("│    特性     │    原版本       │    异步版本     │")
    print("├─────────────┼─────────────────┼─────────────────┤")
    print("│ 处理速度    │ 0.5-1 物种/秒   │ 3-15 物种/秒    │")
    print("│ 11K物种耗时 │ 3-6 小时        │ 15-60 分钟      │")
    print("│ 并发处理    │ ❌ 顺序处理     │ ✅ 20个并发     │")
    print("│ 断点续传    │ ✅ 支持         │ ✅ 支持         │")
    print("│ 实时保存    │ ✅ 支持         │ ✅ 支持         │")
    print("│ 缓存机制    │ ✅ Redis缓存    │ ✅ Redis缓存    │")
    print("│ 错误处理    │ ✅ 基础         │ ✅ 增强         │")
    print("│ 内存占用    │ 💚 低           │ 🟡 中等         │")
    print("│ 网络要求    │ 💚 一般         │ 🟡 较高         │")
    print("│ 推荐场景    │ 小批量/测试     │ 大批量/生产     │")
    print("└─────────────┴─────────────────┴─────────────────┘")

def check_dependencies():
    """检查依赖"""
    print("\n🔍 检查依赖...")
    
    required_packages = [
        ('requests', '基础HTTP请求'),
        ('bs4', 'HTML解析 (beautifulsoup4)'),
        ('redis', 'Redis缓存'),
        ('aiohttp', '异步HTTP请求 (异步版本需要)'),
        ('aiofiles', '异步文件操作 (异步版本需要)')
    ]
    
    missing_packages = []
    
    for package, description in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"  ✅ {package}: {description}")
        except ImportError:
            print(f"  ❌ {package}: {description} - 未安装")
            if package == 'bs4':
                missing_packages.append('beautifulsoup4')
            else:
                missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  缺少依赖包，请运行:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    return True

def check_files():
    """检查必要文件"""
    print(f"\n📁 检查文件...")
    
    required_files = [
        ('ebird_data_fixed.py', '原版本主程序'),
        ('ebird_data_async.py', '异步版本主程序'),
        ('config.json', '配置文件 (可选)')
    ]
    
    for filename, description in required_files:
        if os.path.exists(filename):
            print(f"  ✅ {filename}: {description}")
        else:
            print(f"  ❌ {filename}: {description} - 文件不存在")
            if filename in ['ebird_data_fixed.py', 'ebird_data_async.py']:
                return False
    
    return True

def show_recommendations():
    """显示使用建议"""
    print(f"\n💡 使用建议:")
    print(f"")
    print(f"🎯 选择原版本，如果你:")
    print(f"   • 首次使用，想要测试功能")
    print(f"   • 只需要少量数据 (<500个物种)")
    print(f"   • 网络环境不稳定")
    print(f"   • 系统资源有限")
    print(f"")
    print(f"🚀 选择异步版本，如果你:")
    print(f"   • 需要大量数据 (>1000个物种)")
    print(f"   • 希望快速完成任务")
    print(f"   • 网络环境稳定")
    print(f"   • 系统资源充足")

def run_version(version):
    """运行指定版本"""
    if version == 'original':
        script = 'ebird_data_fixed.py'
        print(f"\n🐌 启动原版本...")
    elif version == 'async':
        script = 'ebird_data_async.py'
        print(f"\n⚡ 启动异步版本...")
    else:
        print(f"❌ 未知版本: {version}")
        return
    
    if not os.path.exists(script):
        print(f"❌ 文件不存在: {script}")
        return
    
    try:
        print(f"🚀 运行: python {script}")
        print(f"" + "="*50)
        subprocess.run([sys.executable, script])
    except KeyboardInterrupt:
        print(f"\n⚠️  程序被用户中断")
    except Exception as e:
        print(f"\n❌ 运行失败: {e}")

def main():
    """主函数"""
    show_version_comparison()
    
    # 检查环境
    deps_ok = check_dependencies()
    files_ok = check_files()
    
    if not deps_ok or not files_ok:
        print(f"\n❌ 环境检查失败，请先解决上述问题")
        return
    
    show_recommendations()
    
    # 用户选择
    print(f"\n" + "="*50)
    print(f"请选择要使用的版本:")
    print(f"  1. 原版本 (稳定，适合小批量)")
    print(f"  2. 异步版本 (快速，适合大批量) 🌟推荐")
    print(f"  3. 性能测试 (测试异步版本速度)")
    print(f"  4. 查看使用指南")
    print(f"  0. 退出")
    
    while True:
        choice = input(f"\n请输入选项 (默认: 2): ").strip()
        
        if choice == '' or choice == '2':
            run_version('async')
            break
        elif choice == '1':
            run_version('original')
            break
        elif choice == '3':
            print(f"\n🧪 运行性能测试...")
            try:
                subprocess.run([sys.executable, 'test_async_speed.py'])
            except Exception as e:
                print(f"❌ 测试失败: {e}")
            break
        elif choice == '4':
            print(f"\n📖 使用指南:")
            guide_files = [
                '异步版本使用指南.md',
                'README.md',
                '使用说明.md'
            ]
            
            for guide in guide_files:
                if os.path.exists(guide):
                    print(f"   📄 {guide}")
            
            print(f"\n请使用文本编辑器或Markdown阅读器打开上述文件")
            continue
        elif choice == '0':
            print(f"👋 再见！")
            break
        else:
            print(f"❌ 无效选项，请重新输入")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n👋 程序已退出")
    except Exception as e:
        print(f"\n❌ 程序异常: {e}")