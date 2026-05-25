#!/usr/bin/env python3
"""
从GitHub扫描该行业开源项目的技术栈。
分析package.json/pom.xml/requirements.txt等依赖文件,输出技术选型统计。

用法:
    python3 analyze_tech_stack.py <github_search_keyword> [output_directory]

示例:
    python3 analyze_tech_stack.py "hospital management system" ./output
    python3 analyze_tech_stack.py "erp system" ./output

输出: JSON格式的技术选型统计
"""

import sys
import json
import re
from pathlib import Path
from collections import Counter


def analyze_package_json(content: str) -> dict:
    """分析Node.js项目的package.json"""
    try:
        data = json.loads(content)
        deps = {}
        
        # 合并dependencies和devDependencies
        all_deps = {}
        all_deps.update(data.get('dependencies', {}))
        all_deps.update(data.get('devDependencies', {}))
        
        for pkg, version in all_deps.items():
            # 提取主要框架
            if any(kw in pkg.lower() for kw in ['react', 'vue', 'angular', 'next', 'nuxt']):
                deps['frontend_framework'] = pkg
            elif any(kw in pkg.lower() for kw in ['express', 'koa', 'fastify', 'nestjs']):
                deps['backend_framework'] = pkg
            elif any(kw in pkg.lower() for kw in ['redux', 'mobx', 'vuex', 'pinia', 'zustand']):
                deps['state_management'] = pkg
            elif any(kw in pkg.lower() for kw in ['antd', 'material-ui', 'bootstrap', 'tailwind']):
                deps['ui_library'] = pkg
        
        return deps
    except json.JSONDecodeError:
        return {}


def analyze_requirements_txt(content: str) -> dict:
    """分析Python项目的requirements.txt"""
    deps = {}
    
    for line in content.split('\n'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        
        # 提取包名
        pkg = re.split(r'[>=<!]', line)[0].strip()
        
        if any(kw in pkg.lower() for kw in ['django', 'flask', 'fastapi', 'tornado']):
            deps['backend_framework'] = pkg
        elif any(kw in pkg.lower() for kw in ['celery', 'redis', 'sqlalchemy']):
            deps['infrastructure'] = pkg
    
    return deps


def analyze_pom_xml(content: str) -> dict:
    """分析Java项目的pom.xml(简化版,只提取常见框架)"""
    deps = {}
    
    # 提取常见的Spring依赖
    if 'spring-boot-starter' in content:
        deps['backend_framework'] = 'Spring Boot'
    if 'spring-cloud' in content:
        deps['microservice'] = 'Spring Cloud'
    if 'mybatis' in content:
        deps['orm'] = 'MyBatis'
    if 'hibernate' in content:
        deps['orm'] = 'Hibernate'
    
    return deps


def analyze_github_search_results(search_keyword: str, output_dir: Path) -> dict:
    """
    模拟GitHub搜索结果分析(实际需要调用GitHub API)
    这里提供一个框架,实际使用时需要:
    1. 调用GitHub Search API搜索相关项目
    2. 克隆或下载项目的依赖文件
    3. 分析依赖文件
    """
    
    print(f"🔍 搜索GitHub项目: {search_keyword}")
    print("⚠️ 注意: 此脚本需要GitHub API Token才能正常工作")
    print("   设置环境变量: GITHUB_TOKEN=your_token_here")
    print()
    
    # 这里是一个示例分析结果
    # 实际应该从GitHub API获取真实数据
    tech_stack_stats = {
        'search_keyword': search_keyword,
        'total_projects_analyzed': 0,  # 实际需要填充
        'frontend_frameworks': Counter(),
        'backend_frameworks': Counter(),
        'databases': Counter(),
        'ui_libraries': Counter(),
        'state_management': Counter(),
        'common_patterns': [],
    }
    
    # 示例: 手动添加一些该行业常见的技术栈
    # 实际应该从GitHub分析得到
    if 'hospital' in search_keyword.lower() or '医疗' in search_keyword:
        tech_stack_stats['common_patterns'] = [
            'HL7/FHIR标准集成',
            '本地部署为主',
            '强调数据安全和合规性',
            '老旧系统多用.NET/WPF',
            '新系统倾向Vue/React + Spring Boot',
        ]
    elif 'erp' in search_keyword.lower():
        tech_stack_stats['common_patterns'] = [
            '微服务架构流行',
            '多租户SaaS模式',
            '复杂表单和工作流引擎',
            '常用技术: Spring Boot + Vue/React + PostgreSQL',
        ]
    elif 'ecommerce' in search_keyword.lower() or '电商' in search_keyword:
        tech_stack_stats['common_patterns'] = [
            '高并发架构',
            'Redis缓存大量使用',
            'Elasticsearch搜索',
            '常用技术: Node.js/Go + React/Vue + MySQL/MongoDB',
        ]
    
    return tech_stack_stats


def main():
    if len(sys.argv) < 2:
        print("用法: python3 analyze_tech_stack.py <github_search_keyword> [output_directory]")
        sys.exit(1)
    
    search_keyword = sys.argv[1]
    output_dir = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path('./tech-stack-analysis')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 分析GitHub项目
    tech_stack = analyze_github_search_results(search_keyword, output_dir)
    
    # 输出结果
    output_file = output_dir / f"tech-stack-{search_keyword.replace(' ', '-')}.json"
    
    # 转换Counter为可序列化格式
    serializable = {
        'search_keyword': tech_stack['search_keyword'],
        'total_projects_analyzed': tech_stack['total_projects_analyzed'],
        'frontend_frameworks': dict(tech_stack['frontend_frameworks']),
        'backend_frameworks': dict(tech_stack['backend_frameworks']),
        'databases': dict(tech_stack['databases']),
        'ui_libraries': dict(tech_stack['ui_libraries']),
        'state_management': dict(tech_stack['state_management']),
        'common_patterns': tech_stack['common_patterns'],
    }
    
    output_file.write_text(json.dumps(serializable, indent=2, ensure_ascii=False), encoding='utf-8')
    
    print(f"✅ 分析完成: {output_file}")
    print()
    
    # 打印摘要
    if tech_stack['common_patterns']:
        print("📊 行业常见技术模式:")
        for pattern in tech_stack['common_patterns']:
            print(f"  - {pattern}")
    
    print()
    print("⚠️ 这是示例输出,实际分析需要:")
    print("  1. 设置GITHUB_TOKEN环境变量")
    print("  2. 调用GitHub Search API获取真实项目")
    print("  3. 下载并分析每个项目的依赖文件")
    print()
    print("建议: 如果想获得准确的技术栈数据,可以:")
    print("  - 手动分析10-20个该行业的开源项目")
    print("  - 或参考招聘JD中要求的技术栈(通常反映行业主流)")


if __name__ == '__main__':
    main()
