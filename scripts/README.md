# Scripts for Prism (棱镜·行业软件深度分析)

This directory contains utility scripts for data collection and analysis.

## Available Scripts

### 1. scrape_chinese_reviews.py（国内平台评论采集器）
采集国内平台（人人都是产品经理、CSDN、知乎等）的用户评论和行业分析。

```bash
# 模式1：WebSearch模式（默认，推荐）
python3 scripts/scrape_chinese_reviews.py <行业关键词>

# 模式2：直接采集模式（深度调研）
python3 scripts/scrape_chinese_reviews.py <行业关键词> --mode direct

# 模式3：从URL列表提取
python3 scripts/scrape_chinese_reviews.py <行业关键词> --mode extract --urls urls.txt
```

**输出**：结构化JSON（评分、痛点、技术栈、实施周期）+ Markdown摘要报告

### 2. analyze_tech_stack.py
Analyze technology stack from GitHub repositories.

```bash
python3 scripts/analyze_tech_stack.py <github_search_keyword> [output_directory]
```

**Output**: Technology selection statistics (top frameworks, version distribution, dependencies).

### 3. merge_research.py
Merge research results from 6 agents and generate Phase 1.5 review checkpoint.

```bash
python3 scripts/merge_research.py <skill_directory>
```

**输出**：Markdown 格式摘要表格，包含来源数量、一手/二手占比、关键发现。

### 4. quality_check.py（质量检查器）

```bash
python3 scripts/quality_check.py <SKILL.md路径>
```

**输出**：6项质量检查标准的 PASS/FAIL 结果。
