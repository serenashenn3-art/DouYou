#!/usr/bin/env python3
"""
Douban Markdown Exporter - 将豆瓣归档 JSON 导出为 Markdown 文档

Usage:
    python exporter.py --input ./douban-data --output ./douban-markdown
"""

import argparse
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List


def escape_md(text: str) -> str:
    """转义 Markdown 特殊字符"""
    if not text:
        return ""
    # 转义 HTML 标签
    text = re.sub(r'<[^>]+>', '', text)
    # 转义 Markdown 特殊字符
    text = text.replace('|', '\\|').replace('\n', ' ')
    return text.strip()


def render_stars(rating: Any) -> str:
    """将评分渲染为星级"""
    if not rating:
        return ""
    try:
        r = int(rating)
        return "★" * (r // 10) + "☆" * (5 - r // 10)
    except (ValueError, TypeError):
        return str(rating)


def write_file(path: str, content: str):
    """写入文件"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[导出] {path}")


# ============================================================
# 各分类导出器
# ============================================================

def export_movies(data: List[Dict], output_dir: str):
    """导出电影 Markdown"""
    lines = [
        "# 我看过的电影",
        "",
        f"> 总计: {len(data)} 部",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 统计概览",
        "",
    ]

    # 按状态分组统计
    from collections import Counter
    status_counts = Counter(item.get("status", "unknown") for item in data)
    for status, count in status_counts.items():
        lines.append(f"- {status}: {count} 部")
    lines.append("")

    # 按状态分组展示
    for status in ["watched", "watching", "wish"]:
        items = [i for i in data if i.get("status") == status]
        if not items:
            continue

        status_title = {"watched": "已看过", "watching": "在看", "wish": "想看"}.get(status, status)
        lines.append(f"## {status_title} ({len(items)} 部)")
        lines.append("")
        lines.append("| 封面 | 标题 | 年份 | 评分 | 我的评分 | 标签 | 短评 |")
        lines.append("|------|------|------|------|----------|------|------|")

        for item in items:
            title = escape_md(item.get("title", "未知"))
            year = escape_md(item.get("year", ""))
            rating = escape_md(item.get("rating", ""))
            my_rating = render_stars(item.get("my_rating"))
            tags = escape_md(item.get("tags", ""))
            comment = escape_md(item.get("comment", ""))[:100]
            img = item.get("img", "")
            img_md = f"![封面]({img})" if img else ""
            lines.append(f"| {img_md} | {title} | {year} | {rating} | {my_rating} | {tags} | {comment} |")

        lines.append("")

    # 详情部分（按字母排序）
    lines.append("---")
    lines.append("")
    lines.append("## 详细条目")
    lines.append("")

    for item in sorted(data, key=lambda x: x.get("title", "")):
        title = item.get("title", "未知")
        lines.append(f"### {title}")
        lines.append("")

        if item.get("img"):
            lines.append(f"![封面]({item['img']})")
            lines.append("")

        lines.append(f"- **状态**: {item.get('status', '')}")
        lines.append(f"- **豆瓣链接**: [{title}]({item.get('href', '')})")
        lines.append(f"- **年份**: {item.get('year', '')}")
        lines.append(f"- **豆瓣评分**: {item.get('rating', '')}")
        lines.append(f"- **我的评分**: {render_stars(item.get('my_rating'))}")
        lines.append(f"- **导演**: {item.get('directors', '')}")
        lines.append(f"- **编剧**: {item.get('writers', '')}")
        lines.append(f"- **主演**: {item.get('actors', '')}")
        lines.append(f"- **类型**: {item.get('genre', '')}")
        lines.append(f"- **制片国家**: {item.get('country', '')}")
        lines.append(f"- **片长**: {item.get('duration', '')}")
        lines.append(f"- **IMDb**: {item.get('imdb', '')}")
        lines.append(f"- **标记日期**: {item.get('date', '')}")
        lines.append(f"- **标签**: {item.get('tags', '')}")
        lines.append("")

        if item.get("summary"):
            lines.append("**简介**:")
            lines.append("")
            lines.append(item.get("summary", ""))
            lines.append("")

        if item.get("comment"):
            lines.append("**我的短评**:")
            lines.append("")
            lines.append(f"> {item.get('comment', '')}")
            lines.append("")

        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "movies.md"), "\n".join(lines))


def export_books(data: List[Dict], output_dir: str):
    """导出书籍 Markdown"""
    lines = [
        "# 我读过的书",
        "",
        f"> 总计: {len(data)} 本",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 统计概览",
        "",
    ]

    from collections import Counter
    status_counts = Counter(item.get("status", "unknown") for item in data)
    for status, count in status_counts.items():
        lines.append(f"- {status}: {count} 本")
    lines.append("")

    for status in ["read", "reading", "wish"]:
        items = [i for i in data if i.get("status") == status]
        if not items:
            continue

        status_title = {"read": "已读过", "reading": "在读", "wish": "想读"}.get(status, status)
        lines.append(f"## {status_title} ({len(items)} 本)")
        lines.append("")
        lines.append("| 封面 | 标题 | 作者 | 出版社 | 评分 | 我的评分 | 标签 | 短评 |")
        lines.append("|------|------|------|--------|------|----------|------|------|")

        for item in items:
            title = escape_md(item.get("title", "未知"))
            author = escape_md(item.get("author", ""))
            publisher = escape_md(item.get("publisher", ""))
            rating = escape_md(item.get("rating", ""))
            my_rating = render_stars(item.get("my_rating"))
            tags = escape_md(item.get("tags", ""))
            comment = escape_md(item.get("comment", ""))[:100]
            img = item.get("img", "")
            img_md = f"![封面]({img})" if img else ""
            lines.append(f"| {img_md} | {title} | {author} | {publisher} | {rating} | {my_rating} | {tags} | {comment} |")

        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 详细条目")
    lines.append("")

    for item in sorted(data, key=lambda x: x.get("title", "")):
        title = item.get("title", "未知")
        lines.append(f"### {title}")
        lines.append("")

        if item.get("img"):
            lines.append(f"![封面]({item['img']})")
            lines.append("")

        lines.append(f"- **状态**: {item.get('status', '')}")
        lines.append(f"- **豆瓣链接**: [{title}]({item.get('href', '')})")
        lines.append(f"- **作者**: {item.get('author', '')}")
        lines.append(f"- **出版社**: {item.get('publisher', '')}")
        lines.append(f"- **出版年**: {item.get('year', '')}")
        lines.append(f"- **页数**: {item.get('pages', '')}")
        lines.append(f"- **定价**: {item.get('price', '')}")
        lines.append(f"- **ISBN**: {item.get('isbn', '')}")
        lines.append(f"- **豆瓣评分**: {item.get('rating', '')}")
        lines.append(f"- **我的评分**: {render_stars(item.get('my_rating'))}")
        lines.append(f"- **标记日期**: {item.get('date', '')}")
        lines.append(f"- **标签**: {item.get('tags', '')}")
        lines.append("")

        if item.get("summary"):
            lines.append("**简介**:")
            lines.append("")
            lines.append(item.get("summary", ""))
            lines.append("")

        if item.get("comment"):
            lines.append("**我的短评**:")
            lines.append("")
            lines.append(f"> {item.get('comment', '')}")
            lines.append("")

        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "books.md"), "\n".join(lines))


def export_music(data: List[Dict], output_dir: str):
    """导出音乐 Markdown"""
    lines = [
        "# 我听过的音乐",
        "",
        f"> 总计: {len(data)} 张",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    from collections import Counter
    status_counts = Counter(item.get("status", "unknown") for item in data)
    for status, count in status_counts.items():
        lines.append(f"- {status}: {count} 张")
    lines.append("")

    for status in ["listened", "wish"]:
        items = [i for i in data if i.get("status") == status]
        if not items:
            continue

        status_title = {"listened": "已听过", "wish": "想听"}.get(status, status)
        lines.append(f"## {status_title} ({len(items)} 张)")
        lines.append("")
        lines.append("| 封面 | 标题 | 艺术家 | 流派 | 评分 | 我的评分 | 标签 |")
        lines.append("|------|------|--------|------|------|----------|------|")

        for item in items:
            title = escape_md(item.get("title", "未知"))
            artist = escape_md(item.get("artist", ""))
            genre = escape_md(item.get("genre", ""))
            rating = escape_md(item.get("rating", ""))
            my_rating = render_stars(item.get("my_rating"))
            tags = escape_md(item.get("tags", ""))
            img = item.get("img", "")
            img_md = f"![封面]({img})" if img else ""
            lines.append(f"| {img_md} | {title} | {artist} | {genre} | {rating} | {my_rating} | {tags} |")

        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 详细条目")
    lines.append("")

    for item in sorted(data, key=lambda x: x.get("title", "")):
        title = item.get("title", "未知")
        lines.append(f"### {title}")
        lines.append("")

        if item.get("img"):
            lines.append(f"![封面]({item['img']})")
            lines.append("")

        lines.append(f"- **豆瓣链接**: [{title}]({item.get('href', '')})")
        lines.append(f"- **艺术家**: {item.get('artist', '')}")
        lines.append(f"- **流派**: {item.get('genre', '')}")
        lines.append(f"- **发行时间**: {item.get('year', '')}")
        lines.append(f"- **出版者**: {item.get('publisher', '')}")
        lines.append(f"- **豆瓣评分**: {item.get('rating', '')}")
        lines.append(f"- **我的评分**: {render_stars(item.get('my_rating'))}")
        lines.append(f"- **标记日期**: {item.get('date', '')}")
        lines.append(f"- **标签**: {item.get('tags', '')}")
        lines.append("")

        if item.get("comment"):
            lines.append("**我的短评**:")
            lines.append("")
            lines.append(f"> {item.get('comment', '')}")
            lines.append("")

        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "music.md"), "\n".join(lines))


def export_notes(data: List[Dict], output_dir: str):
    """导出日记 Markdown"""
    lines = [
        "# 我的日记",
        "",
        f"> 总计: {len(data)} 篇",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 目录",
        "",
    ]

    for i, item in enumerate(data, 1):
        title = escape_md(item.get("title", "无标题"))
        date = item.get("date", "")
        lines.append(f"{i}. [{title}]({item.get('href', '')}) — {date}")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 正文")
    lines.append("")

    for item in data:
        title = item.get("title", "无标题")
        lines.append(f"### {title}")
        lines.append("")
        lines.append(f"- **日期**: {item.get('date', '')}")
        lines.append(f"- **链接**: [{title}]({item.get('href', '')})")
        lines.append(f"- **回应数**: {item.get('responseCount', '')}")
        lines.append("")

        if item.get("textContent"):
            lines.append(item.get("textContent", ""))
        elif item.get("content"):
            # 清理 HTML
            text = re.sub(r'<[^>]+>', '', item.get("content", ""))
            lines.append(text)

        lines.append("")
        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "notes.md"), "\n".join(lines))


def export_reviews(data: List[Dict], output_dir: str):
    """导出评论 Markdown"""
    lines = [
        "# 我的评论",
        "",
        f"> 总计: {len(data)} 条",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for item in data:
        title = item.get("title", "无标题")
        subject = item.get("subject", "")
        lines.append(f"## {title}")
        lines.append("")
        lines.append(f"- **对应条目**: [{subject}]({item.get('subjectHref', '')})")
        lines.append(f"- **评分**: {render_stars(item.get('rating'))}")
        lines.append(f"- **日期**: {item.get('date', '')}")
        lines.append(f"- **链接**: [{title}]({item.get('href', '')})")
        lines.append("")

        if item.get("content"):
            lines.append(item.get("content", ""))
            lines.append("")

        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "reviews.md"), "\n".join(lines))


def export_statuses(data: List[Dict], output_dir: str):
    """导出广播 Markdown"""
    lines = [
        "# 我的广播",
        "",
        f"> 总计: {len(data)} 条",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for item in data:
        content = item.get("content", "")
        lines.append(f"## {item.get('date', '')}")
        lines.append("")
        lines.append(content)
        lines.append("")
        lines.append(f"- 回应: {item.get('responseCount', '')}")
        lines.append("")
        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "statuses.md"), "\n".join(lines))


def export_doulists(data: List[Dict], output_dir: str):
    """导出豆列 Markdown"""
    lines = [
        "# 我的豆列",
        "",
        f"> 总计: {len(data)} 个",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for item in data:
        title = item.get("title", "无标题")
        lines.append(f"## {title}")
        lines.append("")
        lines.append(f"- **类型**: {item.get('type', '')}")
        lines.append(f"- **数量**: {item.get('count', '')}")
        lines.append(f"- **链接**: [{title}]({item.get('href', '')})")
        lines.append("")

        if item.get("desc"):
            lines.append(item.get("desc", ""))
            lines.append("")

        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "doulists.md"), "\n".join(lines))


def export_albums(data: List[Dict], output_dir: str):
    """导出相册 Markdown"""
    lines = [
        "# 我的相册",
        "",
        f"> 总计: {len(data)} 个",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for item in data:
        title = item.get("title", "无标题")
        lines.append(f"## {title}")
        lines.append("")
        if item.get("img"):
            lines.append(f"![相册封面]({item['img']})")
            lines.append("")
        lines.append(f"- **数量**: {item.get('count', '')}")
        lines.append(f"- **链接**: [{title}]({item.get('href', '')})")
        lines.append("")
        lines.append("---")
        lines.append("")

    write_file(os.path.join(output_dir, "albums.md"), "\n".join(lines))


def export_readme(input_dir: str, output_dir: str, summary: Dict[str, int]):
    """生成总览 README"""
    lines = [
        "# 豆瓣个人主页归档",
        "",
        f"> 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 内容概览",
        "",
    ]

    category_names = {
        "movies": "电影",
        "books": "书籍",
        "music": "音乐",
        "notes": "日记",
        "reviews": "评论",
        "statuses": "广播",
        "doulists": "豆列",
        "albums": "相册",
    }

    for key, name in category_names.items():
        count = summary.get(key, 0)
        if count > 0:
            lines.append(f"- [{name}]({key}.md): {count} 条")

    lines.append("")
    lines.append("## 文件说明")
    lines.append("")
    lines.append("- `*.json` 文件: 结构化原始数据，可用于程序处理或数据迁移")
    lines.append("- `*.md` 文件: Markdown 格式的人类可读文档")
    lines.append("- `archive_state.json`: 抓取状态记录，支持断点续传")
    lines.append("")
    lines.append("## 使用建议")
    lines.append("")
    lines.append("1. 使用 Markdown 文件进行内容阅读和搜索")
    lines.append("2. 使用 JSON 文件进行数据分析和自动化处理")
    lines.append("3. 如需导入新豆瓣账号，可基于 JSON 数据编写导入脚本")
    lines.append("")

    write_file(os.path.join(output_dir, "README.md"), "\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="豆瓣归档 Markdown 导出工具")
    parser.add_argument("--input", required=True, help="输入目录（包含 JSON 文件）")
    parser.add_argument("--output", required=True, help="Markdown 输出目录")
    args = parser.parse_args()

    input_dir = args.input
    output_dir = args.output
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'=' * 60}")
    print("Markdown 导出启动")
    print(f"输入: {input_dir}")
    print(f"输出: {output_dir}")
    print(f"{'=' * 60}\n")

    exporters = {
        "movies": export_movies,
        "books": export_books,
        "music": export_music,
        "notes": export_notes,
        "reviews": export_reviews,
        "statuses": export_statuses,
        "doulists": export_doulists,
        "albums": export_albums,
    }

    summary = {}
    for key, func in exporters.items():
        json_path = os.path.join(input_dir, f"{key}.json")
        if not os.path.exists(json_path):
            print(f"[跳过] {key}.json 不存在")
            continue

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            summary[key] = len(data)
            func(data, output_dir)
        except Exception as e:
            print(f"[错误] 导出 {key} 失败: {e}")

    # 生成总览 README
    export_readme(input_dir, output_dir, summary)

    print(f"\n{'=' * 60}")
    print("Markdown 导出完成")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
