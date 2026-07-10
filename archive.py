#!/usr/bin/env python3
"""
Douban Archive - 豆瓣全量内容抓取脚本
通过 Kimi WebBridge 自动化抓取豆瓣个人主页的全部书影音、日记、评论等内容。

Usage:
    python archive.py --user-id Erdbeeren --output ./douban-data
    python archive.py --user-id Erdbeeren --output ./douban-data --categories movies,books
    python archive.py --user-id Erdbeeren --output ./douban-data --mode list
    python archive.py --user-id Erdbeeren --output ./douban-data --mode detail --resume
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests

WEBBRIDGE_URL = "http://127.0.0.1:10086/command"
SESSION_NAME = "douban-archive-session"

# 豆瓣各分类的 URL 模板
URL_TEMPLATES = {
    "movies": {
        "watching": "https://movie.douban.com/people/{uid}/do",
        "wish": "https://movie.douban.com/people/{uid}/wish",
        "watched": "https://movie.douban.com/people/{uid}/collect",
    },
    "books": {
        "reading": "https://book.douban.com/people/{uid}/do",
        "wish": "https://book.douban.com/people/{uid}/wish",
        "read": "https://book.douban.com/people/{uid}/collect",
    },
    "music": {
        "wish": "https://music.douban.com/people/{uid}/wish",
        "listened": "https://music.douban.com/people/{uid}/collect",
    },
    "notes": "https://www.douban.com/people/{uid}/notes",
    "reviews": "https://www.douban.com/people/{uid}/reviews",
    "statuses": "https://www.douban.com/people/{uid}/statuses",
    "doulists_movie": "https://www.douban.com/people/{uid}/subject_doulists/movie",
    "doulists_book": "https://www.douban.com/people/{uid}/subject_doulists/book",
    "albums": "https://www.douban.com/people/{uid}/photos",
}

# 每页条目数（豆瓣电影/书/音乐列表视图默认30条）
PAGE_SIZE = 30


class DoubanArchiver:
    """豆瓣全量内容抓取器"""

    def __init__(self, user_id: str, output_dir: str, delay: float = 2.0, batch_size: int = 50):
        self.user_id = user_id
        self.output_dir = output_dir
        self.delay = delay
        self.batch_size = batch_size
        self.state_file = os.path.join(output_dir, "archive_state.json")
        self.state: Dict[str, Any] = {}
        self.session = SESSION_NAME
        self._tab_initialized = False

        os.makedirs(output_dir, exist_ok=True)
        self.load_state()

    def _wb(self, action: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """发送 WebBridge 请求"""
        payload = {
            "action": action,
            "args": args,
            "session": self.session,
        }
        try:
            resp = requests.post(WEBBRIDGE_URL, json=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"WebBridge error: {data.get('error')}")
            return data.get("data", {})
        except requests.exceptions.ConnectionError:
            print("[错误] 无法连接 WebBridge，请先启动: ~/.kimi-webbridge/bin/kimi-webbridge start")
            sys.exit(1)
        except Exception as e:
            print(f"[错误] WebBridge 请求失败: {e}")
            raise

    def navigate(self, url: str, retry: bool = True) -> str:
        """导航到指定 URL，首次创建新标签页，后续复用当前标签页"""
        try:
            newTab = not self._tab_initialized
            result = self._wb("navigate", {
                "url": url,
                "newTab": newTab,
                "group_title": "豆瓣归档" if newTab else None
            })
            self._tab_initialized = True
            time.sleep(self.delay)
            return result.get("url", url)
        except Exception as e:
            if retry and "tab" in str(e).lower():
                print(f"[导航] 标签页失效，尝试重新创建...")
                self._tab_initialized = False
                return self.navigate(url, retry=False)
            raise

    def evaluate(self, code: str) -> Any:
        """在页面执行 JavaScript 并返回结果"""
        result = self._wb("evaluate", {"code": code})
        time.sleep(self.delay)
        return result.get("value")

    def save_state(self):
        """保存当前状态到文件"""
        self.state["last_updated"] = datetime.now().isoformat()
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
        print(f"[状态] 已保存到 {self.state_file}")

    def load_state(self):
        """从文件加载状态"""
        if os.path.exists(self.state_file):
            with open(self.state_file, "r", encoding="utf-8") as f:
                self.state = json.load(f)
            print(f"[状态] 已加载断点状态: {self.state_file}")
        else:
            self.state = {
                "user_id": self.user_id,
                "started_at": datetime.now().isoformat(),
                "categories": {},
            }

    def is_completed(self, category: str, sub_key: str = "default") -> bool:
        """检查某个分类/子项是否已完成"""
        cat_state = self.state.get("categories", {}).get(category, {})
        if sub_key != "default":
            cat_state = cat_state.get(sub_key, {})
        return cat_state.get("completed", False)

    def mark_completed(self, category: str, sub_key: str = "default"):
        """标记某个分类/子项为已完成"""
        if category not in self.state["categories"]:
            self.state["categories"][category] = {}
        if sub_key != "default":
            if sub_key not in self.state["categories"][category]:
                self.state["categories"][category][sub_key] = {}
            self.state["categories"][category][sub_key]["completed"] = True
        else:
            self.state["categories"][category]["completed"] = True
        self.save_state()

    def update_progress(self, category: str, sub_key: str, current: int, total: int):
        """更新进度"""
        if category not in self.state["categories"]:
            self.state["categories"][category] = {}
        target = self.state["categories"][category]
        if sub_key != "default":
            if sub_key not in target:
                target[sub_key] = {}
            target = target[sub_key]
        target["current"] = current
        target["total"] = total
        target["last_update"] = datetime.now().isoformat()

    # ============================================================
    # 通用列表抓取
    # ============================================================

    def extract_list_items(self, extractor_js: str) -> List[Dict[str, Any]]:
        """使用 JS 提取当前页面的列表项"""
        result = self.evaluate(extractor_js)
        if isinstance(result, list):
            return result
        return []

    def get_total_count(self, js: str) -> int:
        """获取列表总条目数，尝试多种选择器"""
        # 先尝试传入的 JS
        result = self.evaluate(js)
        if isinstance(result, int) and result > 0:
            return result
        if isinstance(result, str):
            import re
            nums = re.findall(r"\d+", result)
            if nums:
                return int(nums[0])
        
        # 备用选择器：尝试页面上的各种计数显示
        fallback = self.evaluate("""
            (() => {
                // 优先：.subject-num 格式如 "1-30 / 3280"
                const subNum = document.querySelector('.subject-num');
                if (subNum) {
                    const text = subNum.textContent || '';
                    const match = text.match(/\\d+[-–]\\d+\\s*\\/\\s*(\\d+)/);
                    if (match) return parseInt(match[1]);
                }
                // 其次：.count
                const count = document.querySelector('.count');
                if (count) {
                    const text = count.textContent || '';
                    const match = text.match(/(\\d+)/);
                    if (match) return parseInt(match[1]);
                }
                // 最后：h1 或页面文本中找 "XXX(数字)"
                const h1 = document.querySelector('h1');
                if (h1) {
                    const text = h1.textContent || '';
                    const match = text.match(/\\((\\d+)\\)/);
                    if (match) return parseInt(match[1]);
                }
                return 0;
            })()
        """)
        if isinstance(fallback, int) and fallback > 0:
            return fallback
        return 0

    def paginate_list(self, base_url: str, total: int, extractor_js: str,
                      per_page: int = PAGE_SIZE, category: str = "", all_items: list = None,
                      sub_key: str = "default", url_params: str = "?start={start}&sort=time&rating=all&filter=all&mode=list") -> List[Dict[str, Any]]:
        """翻页抓取完整列表，支持中间保存和页码断点续传"""
        all_items = all_items or []
        
        # 计算已抓取的页数（用于断点续传）
        resume_page = 0
        if category and sub_key != "default":
            cat_state = self.state.get("categories", {}).get(category, {}).get(sub_key, {})
            resume_page = cat_state.get("current_page", 0)
            if resume_page > 0:
                print(f"[分页] 断点续传：从第 {resume_page + 1} 页继续（已跳过 {resume_page} 页）")
        
        if total > 0:
            total_pages = (total + per_page - 1) // per_page
            print(f"[分页] 共 {total} 条，约 {total_pages} 页")
        else:
            print(f"[分页] 无法获取总数，尝试逐页抓取")
            total_pages = 999  # 大数，会在无数据时退出

        for page in range(resume_page, total_pages):
            start = page * per_page
            url = base_url + url_params.format(start=start)
            if total > 0:
                print(f"[分页] 第 {page + 1}/{total_pages} 页: {url}")
            else:
                print(f"[分页] 第 {page + 1} 页: {url}")
            self.navigate(url)
            items = self.extract_list_items(extractor_js)
            print(f"[分页] 提取到 {len(items)} 条")
            
            if len(items) == 0:
                print(f"[分页] 本页无数据，停止翻页")
                break
                
            all_items.extend(items)
            
            # 更新页码进度
            if category and sub_key != "default":
                self.update_progress(category, sub_key, current=page + 1, total=total_pages)
                self.state["categories"][category][sub_key]["current_page"] = page + 1
                self.save_state()
            
            # 每 10 页保存一次中间进度，防止超时丢失数据
            if category and (page + 1) % 10 == 0:
                self.save_items(category, all_items)
                print(f"[进度] 已保存中间进度: {len(all_items)} 条")

        return all_items

    # ============================================================
    # 电影抓取
    # ============================================================

    def _load_existing(self, category: str) -> list:
        """加载已保存的分类数据"""
        filepath = os.path.join(self.output_dir, f"{category}.json")
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def grab_movies(self, mode: str = "full"):
        """抓取电影数据"""
        print("\n" + "=" * 50)
        print("[电影] 开始抓取")
        print("=" * 50)

        templates = URL_TEMPLATES["movies"]
        all_movies = self._load_existing("movies")

        for sub_key, url_template in templates.items():
            if self.is_completed("movies", sub_key):
                print(f"[电影-{sub_key}] 已标记为完成，跳过")
                continue

            url = url_template.format(uid=self.user_id)
            print(f"\n[电影-{sub_key}] 访问: {url}")
            self.navigate(url)

            # 获取总条目数
            total = self.get_total_count("""
                (() => {
                    const text = document.querySelector('.count')?.textContent || '';
                    const match = text.match(/(\\d+)/);
                    return match ? parseInt(match[1]) : 0;
                })()
            """)
            print(f"[电影-{sub_key}] 总条目: {total}")

            if total == 0:
                print(f"[电影-{sub_key}] 无法获取总数，将尝试逐页抓取")

            # 列表提取器
            extractor = """
                Array.from(document.querySelectorAll('.item')).map(item => {
                    const titleEl = item.querySelector('.title a');
                    const title = (titleEl?.textContent?.trim() || '').replace(/\\s+/g, ' ');
                    const href = titleEl?.href || '';
                    const img = item.querySelector('img')?.src || '';
                    const date = item.querySelector('.date')?.textContent?.trim() || '';
                    const tags = item.querySelector('.tags')?.textContent?.trim() || '';
                    const comment = item.querySelector('.comment')?.textContent?.trim() || '';
                    const ratingClass = item.querySelector('.rating')?.className || '';
                    const ratingMatch = ratingClass.match(/stars?(\\d+)/);
                    const my_rating = ratingMatch ? parseInt(ratingMatch[1]) : null;
                    return {title, href, img, date, tags, comment, my_rating, status: 'SUB_KEY'};
                }).filter(x => x.title)
            """.replace("SUB_KEY", sub_key)

            items = self.paginate_list(url, total, extractor, category="movies", all_items=all_movies, sub_key=sub_key)
            print(f"[电影-{sub_key}] 列表抓取完成: {len(items)} 条")

            # 详情抓取
            if mode in ("detail", "full"):
                items = self.grab_detail_batch(items, self.extract_movie_detail)

            all_movies = items  # paginate_list 已返回包含所有历史数据的列表
            self.mark_completed("movies", sub_key)
            self.save_items("movies", all_movies)

        self.mark_completed("movies")
        print(f"[电影] 全部完成: {len(all_movies)} 条")
        return all_movies

    def extract_movie_detail(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """抓取电影详情页"""
        if not item.get("href"):
            return item

        print(f"[电影详情] {item['title']}")
        self.navigate(item["href"])

        detail = self.evaluate("""
            (() => {
                const info = document.querySelector('#info')?.textContent?.trim() || '';
                const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';
                const summary = document.querySelector('[property="v:summary"]')?.textContent?.trim() || '';
                const year = document.querySelector('.year')?.textContent?.trim() || '';
                const title = document.querySelector('h1 span')?.textContent?.trim() || '';
                const directors = info.match(/导演:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const writers = info.match(/编剧:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const actors = info.match(/主演:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const genre = info.match(/类型:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const country = info.match(/制片国家\\/地区:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const duration = info.match(/片长:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const imdb = info.match(/tt\\d+/)?.[0] || '';
                return {info, rating, summary, year, title, directors, writers, actors, genre, country, duration, imdb};
            })()
        """)

        if detail:
            item.update(detail)
        return item

    # ============================================================
    # 书籍抓取
    # ============================================================

    def grab_books(self, mode: str = "full"):
        """抓取书籍数据"""
        print("\n" + "=" * 50)
        print("[书籍] 开始抓取")
        print("=" * 50)

        templates = URL_TEMPLATES["books"]
        all_books = self._load_existing("books")

        for sub_key, url_template in templates.items():
            if self.is_completed("books", sub_key):
                print(f"[书籍-{sub_key}] 已标记为完成，跳过")
                continue

            url = url_template.format(uid=self.user_id)
            print(f"\n[书籍-{sub_key}] 访问: {url}")
            self.navigate(url)

            total = self.get_total_count("""
                (() => {
                    const text = document.querySelector('.count')?.textContent || '';
                    const match = text.match(/(\\d+)/);
                    return match ? parseInt(match[1]) : 0;
                })()
            """)
            print(f"[书籍-{sub_key}] 总条目: {total}")

            if total == 0:
                print(f"[书籍-{sub_key}] 无法获取总数，将尝试逐页抓取")

            extractor = """
                Array.from(document.querySelectorAll('.item')).map(item => {
                    const titleEl = item.querySelector('.title a');
                    const title = (titleEl?.textContent?.trim() || '').replace(/\\s+/g, ' ');
                    const href = titleEl?.href || '';
                    const img = item.querySelector('img')?.src || '';
                    const date = item.querySelector('.date')?.textContent?.trim() || '';
                    const tags = item.querySelector('.tags')?.textContent?.trim() || '';
                    const comment = item.querySelector('.comment')?.textContent?.trim() || '';
                    const ratingClass = item.querySelector('.rating')?.className || '';
                    const ratingMatch = ratingClass.match(/stars?(\\d+)/);
                    const my_rating = ratingMatch ? parseInt(ratingMatch[1]) : null;
                    return {title, href, img, date, tags, comment, my_rating, status: 'SUB_KEY'};
                }).filter(x => x.title)
            """.replace("SUB_KEY", sub_key)

            items = self.paginate_list(url, total, extractor, category="books", all_items=all_books, sub_key=sub_key)
            print(f"[书籍-{sub_key}] 列表抓取完成: {len(items)} 条")

            if mode in ("detail", "full"):
                items = self.grab_detail_batch(items, self.extract_book_detail)

            all_books = items
            self.mark_completed("books", sub_key)
            self.save_items("books", all_books)

        self.mark_completed("books")
        print(f"[书籍] 全部完成: {len(all_books)} 条")
        return all_books

    def extract_book_detail(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """抓取书籍详情页"""
        if not item.get("href"):
            return item

        print(f"[书籍详情] {item['title']}")
        self.navigate(item["href"])

        detail = self.evaluate("""
            (() => {
                const info = document.querySelector('#info')?.textContent?.trim() || '';
                const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';
                const summary = document.querySelector('.intro')?.textContent?.trim() || '';
                const title = document.querySelector('h1 span')?.textContent?.trim() || '';
                const author = info.match(/作者:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const publisher = info.match(/出版社:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const year = info.match(/出版年:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const pages = info.match(/页数:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const price = info.match(/定价:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const isbn = info.match(/ISBN:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                return {info, rating, summary, title, author, publisher, year, pages, price, isbn};
            })()
        """)

        if detail:
            item.update(detail)
        return item

    # ============================================================
    # 音乐抓取
    # ============================================================

    def grab_music(self, mode: str = "full"):
        """抓取音乐数据"""
        print("\n" + "=" * 50)
        print("[音乐] 开始抓取")
        print("=" * 50)

        templates = URL_TEMPLATES["music"]
        all_music = self._load_existing("music")

        for sub_key, url_template in templates.items():
            if self.is_completed("music", sub_key):
                print(f"[音乐-{sub_key}] 已标记为完成，跳过")
                continue

            url = url_template.format(uid=self.user_id)
            print(f"\n[音乐-{sub_key}] 访问: {url}")
            self.navigate(url)

            total = self.get_total_count("""
                (() => {
                    const text = document.querySelector('.count')?.textContent || '';
                    const match = text.match(/(\\d+)/);
                    return match ? parseInt(match[1]) : 0;
                })()
            """)
            print(f"[音乐-{sub_key}] 总条目: {total}")

            if total == 0:
                print(f"[音乐-{sub_key}] 无法获取总数，将尝试逐页抓取")

            extractor = """
                Array.from(document.querySelectorAll('.item')).map(item => {
                    const titleEl = item.querySelector('.title a');
                    const title = (titleEl?.textContent?.trim() || '').replace(/\\s+/g, ' ');
                    const href = titleEl?.href || '';
                    const img = item.querySelector('img')?.src || '';
                    const date = item.querySelector('.date')?.textContent?.trim() || '';
                    const tags = item.querySelector('.tags')?.textContent?.trim() || '';
                    const comment = item.querySelector('.comment')?.textContent?.trim() || '';
                    const ratingClass = item.querySelector('.rating')?.className || '';
                    const ratingMatch = ratingClass.match(/stars?(\\d+)/);
                    const my_rating = ratingMatch ? parseInt(ratingMatch[1]) : null;
                    return {title, href, img, date, tags, comment, my_rating, status: 'SUB_KEY'};
                }).filter(x => x.title)
            """.replace("SUB_KEY", sub_key)

            items = self.paginate_list(url, total, extractor, category="music", all_items=all_music, sub_key=sub_key)
            print(f"[音乐-{sub_key}] 列表抓取完成: {len(items)} 条")

            if mode in ("detail", "full"):
                items = self.grab_detail_batch(items, self.extract_music_detail)

            all_music = items
            self.mark_completed("music", sub_key)
            self.save_items("music", all_music)

        self.mark_completed("music")
        print(f"[音乐] 全部完成: {len(all_music)} 条")
        return all_music

    def extract_music_detail(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """抓取音乐详情页"""
        if not item.get("href"):
            return item

        print(f"[音乐详情] {item['title']}")
        self.navigate(item["href"])

        detail = self.evaluate("""
            (() => {
                const info = document.querySelector('#info')?.textContent?.trim() || '';
                const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';
                const title = document.querySelector('h1 span')?.textContent?.trim() || '';
                const artist = info.match(/表演者:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const genre = info.match(/流派:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const year = info.match(/发行时间:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                const publisher = info.match(/出版者:\\s*([^\\n]+)/)?.[1]?.trim() || '';
                return {info, rating, title, artist, genre, year, publisher};
            })()
        """)

        if detail:
            item.update(detail)
        return item

    # ============================================================
    # 日记抓取
    # ============================================================

    def grab_notes(self, mode: str = "full"):
        """抓取日记数据"""
        print("\n" + "=" * 50)
        print("[日记] 开始抓取")
        print("=" * 50)

        if self.is_completed("notes"):
            print("[日记] 已标记为完成，跳过")
            return self._load_existing("notes")

        base_url = URL_TEMPLATES["notes"].format(uid=self.user_id)
        print(f"[日记] 访问: {base_url}")
        self.navigate(base_url)

        # 获取总条目数
        total = self.get_total_count("""
            (() => {
                const text = document.querySelector('.count')?.textContent || '';
                const match = text.match(/(\\d+)/);
                return match ? parseInt(match[1]) : 0;
            })()
        """)
        print(f"[日记] 总条目: {total}")

        if total == 0:
            print("[日记] 无法获取总数，将尝试逐页抓取")

        # 提取日记列表 - 使用 note/ 链接
        extractor = """
            (function() {
                var seen = new Set();
                var items = [];
                document.querySelectorAll('a').forEach(function(a) {
                    if (a.href && a.href.includes('/note/')) {
                        var title = a.textContent.trim();
                        var href = a.href;
                        if (title && title.length > 3 && title.length < 200 && !seen.has(href)) {
                            seen.add(href);
                            items.push({title: title, href: href});
                        }
                    }
                });
                return items;
            })()
        """

        items = self.paginate_list(base_url, total, extractor, url_params="?start={start}")
        print(f"[日记] 列表抓取完成: {len(items)} 条")

        # 去重
        seen = set()
        unique_items = []
        for item in items:
            if item["href"] not in seen:
                seen.add(item["href"])
                unique_items.append(item)
        items = unique_items

        if mode in ("detail", "full"):
            items = self.grab_detail_batch(items, self.extract_note_detail)

        self.save_items("notes", items)
        self.mark_completed("notes")
        print(f"[日记] 全部完成: {len(items)} 条")
        return items

    def extract_note_detail(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """抓取日记详情页"""
        if not item.get("href"):
            return item

        print(f"[日记详情] {item['title']}")
        self.navigate(item["href"])

        detail = self.evaluate("""
            (() => {
                const title = document.querySelector('h1')?.textContent?.trim() || '';
                const content = document.querySelector('#note-content')?.innerHTML || 
                                document.querySelector('#link-report')?.innerHTML || 
                                document.querySelector('article')?.innerHTML || '';
                const textContent = document.querySelector('#note-content')?.textContent?.trim() || 
                                    document.querySelector('#link-report')?.textContent?.trim() || '';
                const author = document.querySelector('.note-author')?.textContent?.trim() || '';
                const date = document.querySelector('.pub-date')?.textContent?.trim() || '';
                const responseCount = document.querySelector('.response-count')?.textContent?.trim() || '';
                return {title, content: content.substring(0, 50000), textContent: textContent.substring(0, 10000), author, date, responseCount};
            })()
        """)

        if detail:
            item.update(detail)
        return item

    # ============================================================
    # 评论、广播、片单/书单、相册
    # ============================================================

    def grab_reviews(self, mode: str = "full"):
        """抓取评论数据"""
        print("\n" + "=" * 50)
        print("[评论] 开始抓取")
        print("=" * 50)

        if self.is_completed("reviews"):
            print("[评论] 已标记为完成，跳过")
            return self._load_existing("reviews")

        base_url = URL_TEMPLATES["reviews"].format(uid=self.user_id)
        print(f"[评论] 访问: {base_url}")
        self.navigate(base_url)

        # 评论页结构不同，尝试提取
        total = self.get_total_count("""
            (() => {
                const text = document.querySelector('.count')?.textContent || '';
                const match = text.match(/(\\d+)/);
                return match ? parseInt(match[1]) : 0;
            })()
        """)
        print(f"[评论] 总条目: {total}")

        if total == 0:
            self.mark_completed("reviews")
            return []

        extractor = """
            Array.from(document.querySelectorAll('.review-item, .item')).map(item => {
                const title = item.querySelector('h2 a, .title a')?.textContent?.trim() || '';
                const href = item.querySelector('h2 a, .title a')?.href || '';
                const rating = item.querySelector('.rating')?.className?.match(/stars?(\\d+)/)?.[1] || '';
                const subject = item.querySelector('.subject-title')?.textContent?.trim() || '';
                const subjectHref = item.querySelector('.subject-title a')?.href || '';
                const content = item.querySelector('.content, .short-content')?.textContent?.trim() || '';
                const date = item.querySelector('.main-meta, .date')?.textContent?.trim() || '';
                return {title, href, rating, subject, subjectHref, content, date};
            }).filter(x => x.title)
        """

        items = self.paginate_list(base_url, total, extractor)
        print(f"[评论] 抓取完成: {len(items)} 条")

        self.save_items("reviews", items)
        self.mark_completed("reviews")
        return items

    def grab_statuses(self, mode: str = "full"):
        """抓取广播数据"""
        print("\n" + "=" * 50)
        print("[广播] 开始抓取")
        print("=" * 50)

        if self.is_completed("statuses"):
            print("[广播] 已标记为完成，跳过")
            return self._load_existing("statuses")

        base_url = URL_TEMPLATES["statuses"].format(uid=self.user_id)
        print(f"[广播] 访问: {base_url}")
        self.navigate(base_url)

        total = self.get_total_count("""
            (() => {
                const text = document.querySelector('.count')?.textContent || '';
                const match = text.match(/(\\d+)/);
                return match ? parseInt(match[1]) : 0;
            })()
        """)
        print(f"[广播] 总条目: {total}")

        if total == 0:
            self.mark_completed("statuses")
            return []

        extractor = """
            Array.from(document.querySelectorAll('.status-item, .new-status')).map(item => {
                const content = item.querySelector('.status-content, .text')?.textContent?.trim() || '';
                const href = item.querySelector('a')?.href || '';
                const date = item.querySelector('.created_at, .time')?.textContent?.trim() || '';
                const responseCount = item.querySelector('.response-count')?.textContent?.trim() || '';
                return {content, href, date, responseCount};
            }).filter(x => x.content)
        """

        items = self.paginate_list(base_url, total, extractor)
        print(f"[广播] 抓取完成: {len(items)} 条")

        self.save_items("statuses", items)
        self.mark_completed("statuses")
        return items

    def grab_doulists(self, mode: str = "full"):
        """抓取片单/书单数据"""
        print("\n" + "=" * 50)
        print("[豆列] 开始抓取")
        print("=" * 50)

        all_doulists = self._load_existing("doulists")
        for sub_key in ["doulists_movie", "doulists_book"]:
            if self.is_completed("doulists", sub_key):
                print(f"[豆列-{sub_key}] 已标记为完成，跳过")
                continue

            base_url = URL_TEMPLATES[sub_key].format(uid=self.user_id)
            print(f"[豆列-{sub_key}] 访问: {base_url}")
            self.navigate(base_url)

            total = self.get_total_count("""
                (() => {
                    const text = document.querySelector('.count')?.textContent || '';
                    const match = text.match(/(\\d+)/);
                    return match ? parseInt(match[1]) : 0;
                })()
            """)
            print(f"[豆列-{sub_key}] 总条目: {total}")

            if total == 0:
                print(f"[豆列-{sub_key}] 无法获取总数，将尝试逐页抓取")

            # 豆列提取器 - 尝试多种选择器
            extractor = """
                (function() {
                    var items = [];
                    var seen = new Set();
                    // 排除创建新豆列的链接
                    function isValidDoulist(href) {
                        return href && href.includes('/doulist/') && !href.includes('/doulist/new');
                    }
                    // 尝试 doulist-cover / doulist-list 结构
                    document.querySelectorAll('.doulist-cover, .doulist-list, .doulist-item').forEach(function(item) {
                        var a = item.querySelector('a[href*="/doulist/"]');
                        if (!a) return;
                        var href = a.href;
                        if (!isValidDoulist(href)) return;
                        // 标题可能在 a.textContent、a.title、父元素或相邻元素中
                        var title = a.textContent.trim() || a.getAttribute('title') || '';
                        if (!title) {
                            var parent = a.closest('.title, h3, .info, .name');
                            if (parent) title = parent.textContent.trim();
                        }
                        if (!title) {
                            var sibling = a.parentElement.querySelector('.title, .name');
                            if (sibling) title = sibling.textContent.trim();
                        }
                        var count = item.querySelector('.count')?.textContent?.trim() || '';
                        var desc = item.querySelector('.desc, .description')?.textContent?.trim() || '';
                        if (title && !seen.has(href)) {
                            seen.add(href);
                            items.push({title: title, href: href, count: count, desc: desc, type: 'SUB_KEY'});
                        }
                    });
                    // 备用：直接搜所有含 /doulist/ 的链接
                    if (items.length === 0) {
                        document.querySelectorAll('a').forEach(function(a) {
                            if (isValidDoulist(a.href)) {
                                var title = a.textContent.trim() || a.getAttribute('title') || '';
                                var href = a.href;
                                if (title && !seen.has(href)) {
                                    seen.add(href);
                                    items.push({title: title, href: href, count: '', desc: '', type: 'SUB_KEY'});
                                }
                            }
                        });
                    }
                    return items;
                })()
            """.replace("SUB_KEY", sub_key.replace("doulists_", ""))

            items = self.paginate_list(base_url, total, extractor)
            print(f"[豆列-{sub_key}] 抓取完成: {len(items)} 条")

            all_doulists.extend(items)
            self.mark_completed("doulists", sub_key)
            self.save_items("doulists", all_doulists)

        self.mark_completed("doulists")
        print(f"[豆列] 全部完成: {len(all_doulists)} 条")
        return all_doulists

    def grab_albums(self, mode: str = "full"):
        """抓取相册数据"""
        print("\n" + "=" * 50)
        print("[相册] 开始抓取")
        print("=" * 50)

        if self.is_completed("albums"):
            print("[相册] 已标记为完成，跳过")
            return self._load_existing("albums")

        base_url = URL_TEMPLATES["albums"].format(uid=self.user_id)
        print(f"[相册] 访问: {base_url}")
        self.navigate(base_url)

        total = self.get_total_count("""
            (() => {
                const text = document.querySelector('.count')?.textContent || '';
                const match = text.match(/(\\d+)/);
                return match ? parseInt(match[1]) : 0;
            })()
        """)
        print(f"[相册] 总条目: {total}")

        if total == 0:
            self.mark_completed("albums")
            return []

        # 相册提取器 - 使用 photos/album/ 链接
        extractor = """
            (function() {
                var items = [];
                var seen = new Set();
                document.querySelectorAll('a').forEach(function(a) {
                    if (a.href && a.href.includes('/photos/album/')) {
                        var title = a.textContent.trim() || a.getAttribute('title') || '';
                        var href = a.href;
                        // 去重
                        if (!seen.has(href) && title) {
                            seen.add(href);
                            items.push({title: title, href: href, img: '', count: ''});
                        }
                    }
                });
                return items;
            })()
        """

        items = self.paginate_list(base_url, total, extractor)
        print(f"[相册] 抓取完成: {len(items)} 条")

        self.save_items("albums", items)
        self.mark_completed("albums")
        return items

    # ============================================================
    # 通用工具方法
    # ============================================================

    def grab_detail_batch(self, items: List[Dict[str, Any]], detail_func) -> List[Dict[str, Any]]:
        """批量抓取详情，支持断点续传"""
        total = len(items)
        for i, item in enumerate(items):
            if item.get("detail_fetched"):
                continue
            print(f"[详情] {i + 1}/{total}: {item.get('title', '未知')}")
            try:
                detail_func(item)
                item["detail_fetched"] = True
                if (i + 1) % self.batch_size == 0:
                    self.save_items(self._current_category, items)
                    print(f"[进度] 已保存批次: {i + 1}/{total}")
            except Exception as e:
                print(f"[错误] 详情抓取失败: {e}")
                item["detail_error"] = str(e)
        return items

    _current_category: str = ""

    def save_items(self, category: str, items: List[Dict[str, Any]]):
        """保存数据到 JSON 文件（原子写入，防止中断损坏）"""
        self._current_category = category
        filepath = os.path.join(self.output_dir, f"{category}.json")
        tmp_path = filepath + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, filepath)
        print(f"[保存] {len(items)} 条 -> {filepath}")

    # ============================================================
    # 主入口
    # ============================================================

    def run(self, categories: List[str], mode: str, resume: bool = False):
        """运行抓取任务"""
        print(f"\n{'=' * 60}")
        print(f"豆瓣全量归档启动")
        print(f"用户: {self.user_id}")
        print(f"模式: {mode}")
        print(f"分类: {', '.join(categories)}")
        print(f"输出: {self.output_dir}")
        print(f"{'=' * 60}\n")

        if not resume:
            print("[提示] 如需断点续传，请添加 --resume 参数")

        # 检查 WebBridge
        try:
            self._wb("list_tabs", {})
        except Exception:
            print("[错误] WebBridge 未连接，请确保已启动并登录豆瓣")
            return

        # 映射分类到抓取方法
        category_map = {
            "movies": self.grab_movies,
            "books": self.grab_books,
            "music": self.grab_music,
            "notes": self.grab_notes,
            "reviews": self.grab_reviews,
            "statuses": self.grab_statuses,
            "doulists": self.grab_doulists,
            "albums": self.grab_albums,
        }

        for cat in categories:
            if cat not in category_map:
                print(f"[警告] 未知分类: {cat}，跳过")
                continue
            try:
                category_map[cat](mode=mode)
            except Exception as e:
                print(f"[错误] 分类 '{cat}' 抓取失败: {e}")
                import traceback
                traceback.print_exc()
                self.save_state()

        print(f"\n{'=' * 60}")
        print("归档任务完成")
        print(f"{'=' * 60}")
        self.save_state()


def main():
    parser = argparse.ArgumentParser(description="豆瓣全量内容归档工具")
    parser.add_argument("--user-id", required=True, help="豆瓣用户 ID")
    parser.add_argument("--output", required=True, help="输出目录")
    parser.add_argument(
        "--categories",
        default="movies,books,music,notes,reviews,statuses,doulists,albums",
        help="要抓取的分类，逗号分隔",
    )
    parser.add_argument("--mode", default="full", choices=["list", "detail", "full"], help="运行模式")
    parser.add_argument("--delay", type=float, default=2.0, help="请求间隔秒数")
    parser.add_argument("--batch-size", type=int, default=50, help="每批保存条目数")
    parser.add_argument("--resume", action="store_true", help="从断点继续")

    args = parser.parse_args()

    categories = [c.strip() for c in args.categories.split(",")]
    archiver = DoubanArchiver(
        user_id=args.user_id,
        output_dir=args.output,
        delay=args.delay,
        batch_size=args.batch_size,
    )
    archiver.run(categories=categories, mode=args.mode, resume=args.resume)


if __name__ == "__main__":
    main()
