#!/usr/bin/env python3
"""
从国内平台采集行业软件的用户评价和技术分析。
支持两种模式：
  1. WebSearch模式（默认）：通过搜索引擎采集，稳定可靠
  2. 直接采集模式（深度调研）：直接爬取平台内容，需要处理反爬

支持平台：人人都是产品经理、CSDN、知乎、36氪、少数派、掘金等。

用法:
    # 模式1：WebSearch模式（默认，推荐）
    python3 scrape_chinese_reviews.py <行业关键词> --mode search
    
    # 模式2：直接采集模式（需要处理反爬）
    python3 scrape_chinese_reviews.py <行业关键词> --mode direct
    
    # 模式3：用户提供URL列表，脚本负责提取内容
    python3 scrape_chinese_reviews.py <行业关键词> --mode extract --urls urls.txt
    
    # 指定输出目录和平台
    python3 scrape_chinese_reviews.py "医疗HIS" --mode search --output ./reviews --platforms woshipm,csdn

示例:
    python3 scrape_chinese_reviews.py "医疗HIS"
    python3 scrape_chinese_reviews.py "电商ERP" --mode search
    python3 scrape_chinese_reviews.py "在线教育" --mode extract --urls urls.txt

输出: JSON格式的结构化评论数据 + Markdown摘要报告
"""

import sys
import json
import re
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional
from collections import Counter

# 依赖检查
try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("❌ 缺少依赖: pip install requests beautifulsoup4")
    sys.exit(1)


class WebSearchScraper:
    """WebSearch模式采集器（默认模式，稳定可靠）"""
    
    def __init__(self, keyword: str):
        self.keyword = keyword
        self.search_queries = self._build_search_queries()
        
    def _build_search_queries(self) -> list[dict]:
        """构建搜索查询（按平台）"""
        return [
            {
                'platform': 'woshipm',
                'platform_name': '人人都是产品经理',
                'query': f'site:woshipm.com "{self.keyword}" 评测 OR 分析 OR 踩坑',
                'priority': 1,
            },
            {
                'platform': 'csdn',
                'platform_name': 'CSDN',
                'query': f'site:csdn.net "{self.keyword}" 实施 OR 架构 OR 踩坑 OR 经验',
                'priority': 2,
            },
            {
                'platform': 'zhihu',
                'platform_name': '知乎',
                'query': f'site:zhihu.com "{self.keyword}" 评价 OR 怎么样 OR 选型 OR 对比',
                'priority': 3,
                'min_upvotes': 100,  # 只采集高赞回答
            },
            {
                'platform': '36kr',
                'platform_name': '36氪',
                'query': f'site:36kr.com "{self.keyword}" 分析 OR 报告 OR 市场',
                'priority': 4,
            },
            {
                'platform': 'juejin',
                'platform_name': '掘金',
                'query': f'site:juejin.cn "{self.keyword}" 技术 OR 架构 OR 实践',
                'priority': 5,
            },
            {
                'platform': 'sspai',
                'platform_name': '少数派',
                'query': f'site:sspai.com "{self.keyword}" 评测 OR 体验',
                'priority': 6,
            },
        ]
    
    def generate_search_urls(self) -> list[dict]:
        """生成搜索URL列表（供Agent使用）"""
        base_urls = {
            'google': 'https://www.google.com/search?q=',
            'bing': 'https://www.bing.com/search?q=',
            'baidu': 'https://www.baidu.com/s?wd=',
        }
        
        search_tasks = []
        for platform_query in self.search_queries:
            for engine_name, base_url in base_urls.items():
                search_tasks.append({
                    'platform': platform_query['platform'],
                    'platform_name': platform_query['platform_name'],
                    'engine': engine_name,
                    'query': platform_query['query'],
                    'url': f"{base_url}{platform_query['query']}",
                    'priority': platform_query['priority'],
                })
        
        return search_tasks
    
    def generate_agent_instructions(self) -> str:
        """生成Agent采集指令（供SKILL.md使用）"""
        instructions = f"""
## WebSearch采集策略：{self.keyword}

### 推荐搜索查询（按优先级）

"""
        for i, query in enumerate(self.search_queries, 1):
            instructions += f"""
#### {i}. {query['platform_name']} ({query['platform']})
- **搜索查询**: `{query['query']}`
- **采集目标**: 
  - 产品评测文章
  - 实施经验分享
  - 用户评价和吐槽
  - 竞品对比分析
- **提取字段**:
  - 文章标题、作者、发布日期
  - 核心观点（优缺点）
  - 痛点关键词（坑、问题、失败、瓶颈等）
  - 技术栈信息
  - URL链接
"""
        
        instructions += """
### 采集注意事项
- 优先采集近2年的内容（技术栈更新快）
- 知乎只采集高赞回答（>100赞）
- CSDN优先采集有实际代码/截图的文章
- 人人都是产品经理优先采集深度分析文章
- 记录每条信息的来源URL和可信度
"""
        
        return instructions


class DirectScraper:
    """直接采集模式（深度调研，需要处理反爬）"""
    
    def __init__(self, keyword: str, output_dir: Path):
        self.keyword = keyword
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
        
        self.reviews = []
        self.stats = {
            'total': 0,
            'by_platform': {},
            'date_range': {},
        }
    
    def scrape_woshipm(self, max_articles: int = 10) -> list[dict]:
        """采集人人都是产品经理"""
        print("🔍 采集人人都是产品经理...")
        reviews = []
        
        search_url = f"https://www.woshipm.com/?s={self.keyword}"
        
        try:
            response = self.session.get(search_url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取文章列表（需要根据实际HTML结构调整）
            articles = soup.select('.article-item, .post-item, .search-result')
            
            for article in articles[:max_articles]:
                review = self._parse_woshipm_article(article)
                if review:
                    reviews.append(review)
                    time.sleep(1)  # 控制频率
            
            print(f"  ✅ 采集到 {len(reviews)} 篇文章")
            
        except Exception as e:
            print(f"  ❌ 采集失败: {e}")
            print(f"  💡 提示: 人人都是产品经理可能有反爬，建议使用WebSearch模式")
        
        return reviews
    
    def _parse_woshipm_article(self, article) -> Optional[dict]:
        """解析人人都是产品经理文章"""
        try:
            title_elem = article.select_one('.title, h2, h3')
            author_elem = article.select_one('.author, .meta .author')
            date_elem = article.select_one('.date, .meta .date, time')
            link_elem = article.select_one('a')
            
            if not title_elem or not link_elem:
                return None
            
            review = {
                'platform': 'woshipm',
                'title': title_elem.get_text(strip=True),
                'author': author_elem.get_text(strip=True) if author_elem else '',
                'url': link_elem.get('href', ''),
                'publish_date': date_elem.get_text(strip=True) if date_elem else '',
                'content': '',
                'pain_points': [],
                'tech_stack': [],
                'pros': [],
                'cons': [],
                'rating': None,
                'collected_at': datetime.now().isoformat(),
            }
            
            # 提取完整内容（需要访问文章详情页）
            if review['url']:
                full_content = self._extract_article_content(review['url'])
                review['content'] = full_content
                review['pain_points'] = self._extract_pain_points(full_content)
                review['tech_stack'] = self._extract_tech_stack(full_content)
            
            return review
            
        except Exception as e:
            print(f"  ⚠️ 解析文章失败: {e}")
            return None
    
    def _extract_article_content(self, url: str) -> str:
        """提取文章完整内容"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取正文（通用策略）
            content_elem = soup.select_one('.article-content, .post-content, .content, article')
            if content_elem:
                # 去除脚本和样式
                for script in content_elem(['script', 'style']):
                    script.decompose()
                return content_elem.get_text(separator='\n', strip=True)
            
            return ''
            
        except Exception as e:
            print(f"    ⚠️ 提取内容失败: {e}")
            return ''
    
    def _extract_pain_points(self, content: str) -> list[str]:
        """提取痛点"""
        pain_keywords = ['坑', '问题', '缺点', '不足', '吐槽', '失败', '瓶颈', 
                        '困难', '痛点', '挑战', '局限', '风险', '警告']
        pain_points = []
        
        sentences = re.split(r'[。！？\n]', content)
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 10 or len(sentence) > 200:
                continue
            if any(keyword in sentence for keyword in pain_keywords):
                pain_points.append(sentence)
        
        return pain_points[:10]  # 最多10个痛点
    
    def _extract_tech_stack(self, content: str) -> list[str]:
        """提取技术栈"""
        tech_keywords = [
            'Spring Boot', 'Vue', 'React', 'Angular', 'Django', 'Flask',
            'MySQL', 'PostgreSQL', 'MongoDB', 'Redis', 'Elasticsearch',
            'Docker', 'Kubernetes', '微服务', '单体架构',
            'REST', 'GraphQL', 'gRPC',
        ]
        
        found_techs = []
        for tech in tech_keywords:
            if tech in content:
                found_techs.append(tech)
        
        return found_techs
    
    def scrape_from_url_list(self, urls_file: Path) -> list[dict]:
        """从URL列表文件采集（用户提供的URL）"""
        print(f"🔍 从URL列表采集: {urls_file}")
        reviews = []
        
        if not urls_file.exists():
            print(f"  ❌ 文件不存在: {urls_file}")
            return reviews
        
        urls = urls_file.read_text(encoding='utf-8').splitlines()
        urls = [url.strip() for url in urls if url.strip() and not url.startswith('#')]
        
        print(f"  共 {len(urls)} 个URL")
        
        for i, url in enumerate(urls, 1):
            print(f"  [{i}/{len(urls)}] 采集: {url}")
            
            try:
                review = {
                    'platform': 'unknown',
                    'url': url,
                    'title': '',
                    'content': '',
                    'pain_points': [],
                    'tech_stack': [],
                    'collected_at': datetime.now().isoformat(),
                }
                
                # 识别平台
                if 'woshipm.com' in url:
                    review['platform'] = 'woshipm'
                elif 'csdn.net' in url:
                    review['platform'] = 'csdn'
                elif 'zhihu.com' in url:
                    review['platform'] = 'zhihu'
                elif '36kr.com' in url:
                    review['platform'] = '36kr'
                elif 'juejin.cn' in url:
                    review['platform'] = 'juejin'
                
                # 提取内容
                content = self._extract_article_content(url)
                review['content'] = content[:5000]  # 限制长度
                review['pain_points'] = self._extract_pain_points(content)
                review['tech_stack'] = self._extract_tech_stack(content)
                
                # 提取标题
                response = self.session.get(url, timeout=10)
                soup = BeautifulSoup(response.text, 'html.parser')
                title_elem = soup.select_one('title, h1')
                if title_elem:
                    review['title'] = title_elem.get_text(strip=True)
                
                reviews.append(review)
                time.sleep(1)  # 控制频率
                
            except Exception as e:
                print(f"    ❌ 采集失败: {e}")
                continue
        
        print(f"  ✅ 成功采集 {len(reviews)} 篇文章")
        return reviews
    
    def save_results(self, reviews: list[dict]):
        """保存结果"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 保存JSON
        json_file = self.output_dir / f"reviews-{self.keyword}-{timestamp}.json"
        
        # 统计
        platform_counter = Counter([r['platform'] for r in reviews])
        all_pain_points = []
        all_tech_stacks = []
        for review in reviews:
            all_pain_points.extend(review.get('pain_points', []))
            all_tech_stacks.extend(review.get('tech_stack', []))
        
        output_data = {
            'keyword': self.keyword,
            'collected_at': datetime.now().isoformat(),
            'stats': {
                'total_reviews': len(reviews),
                'by_platform': dict(platform_counter),
                'top_pain_points': Counter(all_pain_points).most_common(10),
                'tech_stack_distribution': Counter(all_tech_stacks).most_common(10),
            },
            'reviews': reviews,
        }
        
        json_file.write_text(
            json.dumps(output_data, indent=2, ensure_ascii=False),
            encoding='utf-8'
        )
        
        # 生成Markdown摘要
        md_file = self.output_dir / f"reviews-summary-{self.keyword}-{timestamp}.md"
        self._generate_summary_md(output_data, md_file)
        
        print(f"\n✅ 保存结果:")
        print(f"   JSON: {json_file}")
        print(f"   摘要: {md_file}")
        print(f"   总评论数: {len(reviews)}")
        print(f"   按平台: {dict(platform_counter)}")
    
    def _generate_summary_md(self, data: dict, output_file: Path):
        """生成Markdown摘要报告"""
        stats = data['stats']
        
        md_content = f"""# 行业软件评论分析摘要

**关键词**: {data['keyword']}  
**采集时间**: {data['collected_at']}  
**总评论数**: {stats['total_reviews']}

## 平台分布

| 平台 | 数量 |
|------|------|
"""
        
        for platform, count in stats['by_platform'].items():
            md_content += f"| {platform} | {count} |\n"
        
        md_content += f"""
## Top 10 痛点

"""
        
        for i, (pain_point, count) in enumerate(stats['top_pain_points'], 1):
            md_content += f"{i}. **{pain_point}** ({count}次)\n"
        
        md_content += f"""
## 技术栈分布

| 技术 | 出现次数 |
|------|---------|
"""
        
        for tech, count in stats['tech_stack_distribution']:
            md_content += f"| {tech} | {count} |\n"
        
        md_content += f"""
## 详细评论

详见: {output_file.stem.replace('-summary', '')}.json

---
*本报告由 scrape_chinese_reviews.py 自动生成*
"""
        
        output_file.write_text(md_content, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(
        description='从国内平台采集行业软件的用户评价和技术分析',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # WebSearch模式（默认，推荐）
  python3 scrape_chinese_reviews.py "医疗HIS"
  
  # 直接采集模式
  python3 scrape_chinese_reviews.py "电商ERP" --mode direct
  
  # 从URL列表提取
  python3 scrape_chinese_reviews.py "在线教育" --mode extract --urls urls.txt
  
  # 指定输出目录和平台
  python3 scrape_chinese_reviews.py "CRM系统" --mode search --output ./reviews
        """
    )
    
    parser.add_argument('keyword', help='行业关键词，如 "医疗HIS" "电商ERP"')
    parser.add_argument('--mode', choices=['search', 'direct', 'extract'], 
                       default='search',
                       help='采集模式: search=WebSearch（默认）, direct=直接采集, extract=URL列表提取')
    parser.add_argument('--output', '-o', type=str, default='./reviews',
                       help='输出目录（默认: ./reviews）')
    parser.add_argument('--platforms', '-p', type=str,
                       help='指定平台，逗号分隔: woshipm,csdn,zhihu,36kr,juejin,sspai')
    parser.add_argument('--urls', '-u', type=str,
                       help='URL列表文件路径（仅extract模式）')
    parser.add_argument('--max-articles', type=int, default=10,
                       help='每个平台最大采集文章数（默认: 10）')
    
    args = parser.parse_args()
    
    output_dir = Path(args.output)
    
    if args.mode == 'search':
        # WebSearch模式
        print(f"🚀 WebSearch模式: {args.keyword}")
        print("=" * 60)
        
        scraper = WebSearchScraper(args.keyword)
        
        # 生成搜索URL
        search_urls = scraper.generate_search_urls()
        
        # 保存搜索任务
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        search_tasks_file = output_dir / f"search-tasks-{args.keyword}-{timestamp}.json"
        search_tasks_file.write_text(
            json.dumps(search_urls, indent=2, ensure_ascii=False),
            encoding='utf-8'
        )
        
        # 生成Agent指令
        agent_instructions = scraper.generate_agent_instructions()
        instructions_file = output_dir / f"agent-instructions-{args.keyword}-{timestamp}.md"
        instructions_file.write_text(agent_instructions, encoding='utf-8')
        
        print(f"\n✅ 生成搜索任务:")
        print(f"   搜索URL: {search_tasks_file}")
        print(f"   Agent指令: {instructions_file}")
        print(f"\n💡 下一步:")
        print(f"   1. 使用WebSearch执行搜索任务")
        print(f"   2. 或让Agent按照agent-instructions进行调研")
        print(f"   3. 采集到的URL可使用 --mode extract 提取内容")
        
    elif args.mode == 'direct':
        # 直接采集模式
        print(f"🚀 直接采集模式: {args.keyword}")
        print("=" * 60)
        print("⚠️ 注意: 此模式需要处理反爬，可能不稳定")
        print()
        
        scraper = DirectScraper(args.keyword, output_dir)
        
        # 确定要采集的平台
        if args.platforms:
            platforms = args.platforms.split(',')
        else:
            platforms = ['woshipm', 'csdn']  # 默认只采集两个较稳定的
        
        all_reviews = []
        platform_scrapers = {
            'woshipm': scraper.scrape_woshipm,
        }
        
        for platform in platforms:
            if platform in platform_scrapers:
                reviews = platform_scrapers[platform](max_articles=args.max_articles)
                all_reviews.extend(reviews)
                scraper.stats['by_platform'][platform] = len(reviews)
                time.sleep(2)
            else:
                print(f"⚠️ 暂不支持直接采集平台: {platform}")
                print(f"   建议使用WebSearch模式")
        
        if all_reviews:
            scraper.save_results(all_reviews)
        else:
            print("\n❌ 未采集到任何数据")
            print("💡 建议: 使用WebSearch模式或提供URL列表")
        
    elif args.mode == 'extract':
        # URL列表提取模式
        if not args.urls:
            print("❌ extract模式需要提供 --urls 参数")
            sys.exit(1)
        
        print(f"🚀 URL列表提取模式: {args.keyword}")
        print("=" * 60)
        
        scraper = DirectScraper(args.keyword, output_dir)
        urls_file = Path(args.urls)
        
        reviews = scraper.scrape_from_url_list(urls_file)
        
        if reviews:
            scraper.save_results(reviews)
        else:
            print("\n❌ 未采集到任何数据")


if __name__ == '__main__':
    main()
