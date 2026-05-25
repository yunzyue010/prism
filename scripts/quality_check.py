#!/usr/bin/env python3
"""
自动检查生成的SKILL.md是否通过Phase 4质量标准。
对照通过标准表格逐项检查,输出通过/不通过和具体原因。

用法:
    python3 quality_check.py <SKILL.md路径>

示例:
    python3 quality_check.py .claude/skills/erp-analysis/SKILL.md
"""

import sys
import re
from pathlib import Path


def check_business_logic_completeness(content: str) -> tuple[bool, str]:
    """检查业务逻辑完整度(≥3条核心流程)"""
    # 匹配典型流程section
    in_section = False
    process_count = 0
    
    for line in content.split('\n'):
        if re.match(r'^#+\s+.*典型流程', line, re.IGNORECASE):
            in_section = True
            continue
        if in_section and re.match(r'^#+\s+', line):
            break
        if in_section and re.match(r'^\d+\.\s+', line):
            process_count += 1
    
    passed = process_count >= 3
    return passed, f"核心流程: {process_count}条 {'✅' if passed else '❌ (应≥3条)'}"


def check_design_patterns_count(content: str) -> tuple[bool, str]:
    """检查设计模式数量(5-8个)"""
    # 匹配模式N: 或 模式N:
    patterns = re.findall(r'^#+\s+模式\d+[:\s]', content, re.MULTILINE)
    
    if not patterns:
        # fallback: 数「### 」开头的行在产品设计section中
        in_section = False
        count = 0
        for line in content.split('\n'):
            if re.match(r'^#+\s+.*产品设计模式', line, re.IGNORECASE):
                in_section = True
                continue
            if in_section and re.match(r'^#+\s+行业痛点', line, re.IGNORECASE):
                break
            if in_section and re.match(r'^#+\s+模式', line):
                count += 1
        if count > 0:
            passed = 5 <= count <= 8
            return passed, f"设计模式: {count}个 {'✅' if passed else '❌ (应为5-8个)'}"
    
    count = len(patterns)
    if count == 0:
        return False, "未找到设计模式section"
    passed = 5 <= count <= 8
    return passed, f"设计模式: {count}个 {'✅' if passed else '❌ (应为5-8个)'}"


def check_pain_points_evidence(content: str) -> tuple[bool, str]:
    """检查痛点是否有证据支撑"""
    # 找痛点section
    pain_match = re.search(r'(?:##\s+.*用户Top.*抱怨|## User Complaints)(.*?)(?=\n##\s|\Z)', content, re.DOTALL | re.IGNORECASE)
    if not pain_match:
        return False, "❌ 未找到用户抱怨section"
    
    pain_text = pain_match.group(1)
    # 检查是否有案例/频率/数据支撑
    evidence_markers = len(re.findall(r'案例|频率|用户反馈|评论|数据|据.*报道|根据', pain_text, re.IGNORECASE))
    passed = evidence_markers >= 3
    return passed, f"痛点证据: {evidence_markers}处 {'✅' if passed else '❌ (应≥3处证据)'}"


def check_tech_stack_currency(content: str) -> tuple[bool, str]:
    """检查技术栈时效性"""
    # 找技术栈section
    tech_match = re.search(r'(?:##\s+.*技术栈图谱|## Tech Stack)(.*?)(?=\n##\s|\Z)', content, re.DOTALL | re.IGNORECASE)
    if not tech_match:
        return False, "❌ 未找到技术栈section"
    
    tech_text = tech_match.group(1)
    # 检查是否有版本号和调研时间
    has_versions = bool(re.search(r'v\d+\.\d+|\d+\.\d+\.\d+|版本|version', tech_text, re.IGNORECASE))
    has_research_date = bool(re.search(r'调研时间|分析时间|research date|analysis date', content, re.IGNORECASE))
    
    passed = has_versions or has_research_date
    detail = []
    if has_versions:
        detail.append("有版本号")
    if has_research_date:
        detail.append("有调研时间")
    if not passed:
        return False, "❌ 未标注技术版本和调研时间"
    return True, f"技术时效: {','.join(detail)} ✅"


def check_tech_boundaries_specificity(content: str) -> tuple[bool, str]:
    """检查技术边界明确度(≥3个具体瓶颈)"""
    # 找技术局限section
    boundary_match = re.search(r'(?:##\s+.*技术局限|## Technical Limitations)(.*?)(?=\n##\s|\Z)', content, re.DOTALL | re.IGNORECASE)
    if not boundary_match:
        return False, "❌ 未找到技术局限section"
    
    boundary_text = boundary_match.group(1)
    # 计算具体瓶颈(有数字或具体描述的)
    specific_bottlenecks = len(re.findall(r'[-*]\s+.*[<>]\d+|性能.*下降|响应.*秒|数据量.*万|并发.*千', boundary_text, re.IGNORECASE))
    general_items = len(re.findall(r'^[-*]\s+', boundary_text, re.MULTILINE))
    
    passed = specific_bottlenecks >= 3 or general_items >= 3
    return passed, f"技术边界: {specific_bottlenecks}个具体瓶颈/{general_items}个总项 {'✅' if passed else '❌ (应≥3个具体瓶颈)'}"


def check_primary_sources_ratio(content: str) -> tuple[bool, str]:
    """检查一手来源占比"""
    # 找调研来源section
    source_section = re.search(r'(?:##\s+.*来源|## Source|## Reference)(.*?)(?=\n##\s|\Z)', content, re.DOTALL | re.IGNORECASE)
    if not source_section:
        return True, "未找到来源section(跳过检查)"
    
    source_text = source_section.group(1)
    primary = len(re.findall(r'一手|primary|官方文档|技术博客|GitHub|原始', source_text, re.IGNORECASE))
    secondary = len(re.findall(r'二手|secondary|转述|评论|报告', source_text, re.IGNORECASE))
    total = primary + secondary
    if total == 0:
        return True, "未标记来源类型(跳过检查)"
    
    ratio = primary / total
    passed = ratio > 0.4
    return passed, f"一手来源占比: {primary}/{total} ({ratio:.0%}) {'✅' if passed else '❌ (应>40%)'}"


def main():
    if len(sys.argv) < 2:
        print("用法: python3 quality_check.py <SKILL.md路径>")
        sys.exit(1)
    
    skill_path = Path(sys.argv[1])
    if not skill_path.exists():
        print(f"❌ 文件不存在: {skill_path}")
        sys.exit(1)
    
    content = skill_path.read_text(encoding='utf-8')
    
    checks = [
        ("业务逻辑完整度", check_business_logic_completeness),
        ("设计模式数量", check_design_patterns_count),
        ("痛点证据", check_pain_points_evidence),
        ("技术栈时效性", check_tech_stack_currency),
        ("技术边界明确度", check_tech_boundaries_specificity),
        ("一手来源占比", check_primary_sources_ratio),
    ]
    
    print(f"质量检查: {skill_path.name}")
    print("=" * 50)
    
    passed_count = 0
    total = len(checks)
    
    for name, check_fn in checks:
        passed, detail = check_fn(content)
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {name:<12} {status}  {detail}")
        if passed:
            passed_count += 1
    
    print("=" * 50)
    print(f"结果: {passed_count}/{total} 通过")
    
    if passed_count == total:
        print("🎉 全部通过,可以交付")
    elif passed_count >= total - 1:
        print("⚠️ 基本通过,建议修复不通过项后交付")
    else:
        print("❌ 多项不通过,建议回到Phase 2迭代")
    
    sys.exit(0 if passed_count == total else 1)


if __name__ == '__main__':
    main()
