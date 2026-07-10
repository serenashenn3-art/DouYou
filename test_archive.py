#!/usr/bin/env python3
"""快速测试脚本 - 验证 Douban Archive 核心功能"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
from archive import DoubanArchiver


def test():
    output_dir = "/Users/mac/Documents/Kimi/Workspaces/豆瓣书影视内容保存/douban-test"
    os.makedirs(output_dir, exist_ok=True)

    archiver = DoubanArchiver(
        user_id="Erdbeeren",
        output_dir=output_dir,
        delay=1.5,
        batch_size=10,
    )

    print("=" * 60)
    print("测试 1: WebBridge 连接")
    print("=" * 60)
    try:
        archiver._wb("list_tabs", {})
        print("[OK] WebBridge 连接正常")
    except Exception as e:
        print(f"[FAIL] WebBridge 连接失败: {e}")
        return False

    print("\n" + "=" * 60)
    print("测试 2: 导航到电影列表页")
    print("=" * 60)
    url = f"https://movie.douban.com/people/Erdbeeren/collect"
    final_url = archiver.navigate(url)
    print(f"[OK] 导航到: {final_url}")

    print("\n" + "=" * 60)
    print("测试 3: 提取总条目数")
    print("=" * 60)
    total = archiver.get_total_count("""
        (() => {
            const text = document.querySelector('.count')?.textContent || '';
            const match = text.match(/(\\d+)/);
            return match ? parseInt(match[1]) : 0;
        })()
    """)
    print(f"[OK] 总条目数: {total}")

    print("\n" + "=" * 60)
    print("测试 4: 提取列表项（第一页）")
    print("=" * 60)
    items = archiver.extract_list_items("""
        Array.from(document.querySelectorAll('.item')).map(item => {
            const titleEl = item.querySelector('.title a');
            return {
                title: titleEl?.textContent?.trim() || '',
                href: titleEl?.href || '',
                img: item.querySelector('img')?.src || '',
                date: item.querySelector('.date')?.textContent?.trim() || '',
                tags: item.querySelector('.tags')?.textContent?.trim() || '',
                comment: item.querySelector('.comment')?.textContent?.trim() || ''
            };
        }).filter(x => x.title)
    """)
    print(f"[OK] 提取到 {len(items)} 条")
    for i, item in enumerate(items[:3]):
        print(f"  {i+1}. {item['title']} ({item.get('date', '')})")

    # 保存测试数据
    test_data_path = os.path.join(output_dir, "test_movies_list.json")
    with open(test_data_path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    print(f"\n[OK] 测试数据已保存到: {test_data_path}")

    print("\n" + "=" * 60)
    print("测试 5: 提取电影详情（第一条）")
    print("=" * 60)
    if items and items[0].get("href"):
        detail = archiver.extract_movie_detail(items[0])
        print(f"[OK] 详情提取完成")
        print(f"  标题: {detail.get('title', '')}")
        print(f"  导演: {detail.get('directors', '')}")
        print(f"  评分: {detail.get('rating', '')}")
    else:
        print("[SKIP] 无可用条目测试详情")

    print("\n" + "=" * 60)
    print("测试 6: 日记列表提取")
    print("=" * 60)
    archiver.navigate("https://www.douban.com/people/Erdbeeren/notes")
    note_items = archiver.extract_list_items("""
        Array.from(document.querySelectorAll('a')).filter(a => a.href.includes('/note/')).map(a => ({
            title: a.textContent.trim(),
            href: a.href
        })).filter(x => x.title.length > 3 && x.title.length < 200)
    """)
    # 去重
    seen = set()
    unique_notes = []
    for item in note_items:
        if item["href"] not in seen:
            seen.add(item["href"])
            unique_notes.append(item)
    print(f"[OK] 提取到 {len(unique_notes)} 篇日记")
    for i, item in enumerate(unique_notes[:3]):
        print(f"  {i+1}. {item['title']}")

    print("\n" + "=" * 60)
    print("测试 7: 日记详情提取")
    print("=" * 60)
    if unique_notes:
        detail = archiver.extract_note_detail(unique_notes[0])
        print(f"[OK] 日记详情提取完成")
        print(f"  标题: {detail.get('title', '')}")
        print(f"  日期: {detail.get('date', '')}")
        print(f"  正文长度: {len(detail.get('textContent', ''))} 字符")

    print("\n" + "=" * 60)
    print("所有测试完成！")
    print("=" * 60)
    return True


if __name__ == "__main__":
    test()
