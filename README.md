# Douban Archive

> 通过 Kimi WebBridge 自动化抓取并归档豆瓣个人主页的全部书影音内容、日记、评论、广播等。
> 支持全量抓取、断点续传、分类指定。输出结构化 JSON + Markdown。

## 功能概述

本工具通过控制用户的真实浏览器（[Kimi WebBridge](https://www.kimi.com/features/webbridge)）自动化抓取豆瓣个人主页的全部内容，包括：

- **电影**：在看、想看、看过（含详情：导演、编剧、主演、类型、制片国家、年份、评分、简介、你的评分、标签、短评）
- **书籍**：在读、想读、读过（含详情：作者、出版社、出版年、页数、ISBN、定价、评分、简介、你的评分、标签、短评）
- **音乐**：想听、听过（含详情：艺术家、流派、发行年份、评分、你的评分、标签、短评）
- **日记**：全部日记（标题、链接、日期）
- **评论**：书评/影评/乐评（标题、内容、评分、对应条目）
- **广播**：全部广播（内容、时间、回应）
- **片单/书单**：创建的豆列（标题、链接、描述）
- **相册**：相册列表和照片链接

## 前置要求

1. **Kimi WebBridge 已启动**：`~/.kimi-webbridge/bin/kimi-webbridge start`
2. **已登录豆瓣**：用户需在浏览器中已登录豆瓣账号
3. **Python 3.9+** 和 `requests` 库

## 安装

```bash
git clone https://github.com/yourname/douban-archive.git
cd douban-archive
pip install -r requirements.txt
```

## 使用方法

### 1. 全量抓取（推荐）

```bash
python scripts/archive.py --user-id YOUR_DOUBAN_ID --output ./douban-data
```

### 2. 仅抓取列表（快速预览）

```bash
python scripts/archive.py --user-id YOUR_DOUBAN_ID --output ./douban-data --mode list
```

### 3. 指定分类抓取

```bash
python scripts/archive.py --user-id YOUR_DOUBAN_ID --output ./douban-data --categories movies,books
```

### 4. 断点续传

```bash
python scripts/archive.py --user-id YOUR_DOUBAN_ID --output ./douban-data --resume
```

### 5. 导出 Markdown

```bash
python scripts/exporter.py --input ./douban-data --output ./douban-markdown
```

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--user-id` | 豆瓣用户 ID（如 `Erdbeeren`） | 必填 |
| `--output` | 输出目录路径 | 必填 |
| `--categories` | 要抓取的分类，逗号分隔：`movies,books,music,notes,reviews,statuses,doulists,albums` | 全部 |
| `--mode` | 运行模式：`list`（仅列表）、`detail`（仅详情）、`full`（完整） | `full` |
| `--delay` | 请求间隔秒数（防反爬） | `2` |
| `--batch-size` | 每批处理条目数 | `50` |
| `--resume` | 从上次断点继续 | `False` |

## 输出目录结构

```
douban-data/
├── archive_state.json          # 断点续传状态文件
├── movies.json                 # 电影数据（全部）
├── books.json                  # 书籍数据（全部）
├── music.json                  # 音乐数据（全部）
├── notes.json                  # 日记数据（全部）
├── reviews.json                # 评论数据（全部）
├── statuses.json               # 广播数据（全部）
├── doulists.json               # 豆列/片单/书单数据
├── albums.json                 # 相册数据
└── douban-markdown/
    ├── movies.md               # 电影 Markdown
    ├── books.md                # 书籍 Markdown
    ├── music.md                # 音乐 Markdown
    ├── notes.md                # 日记 Markdown
    ├── reviews.md              # 评论 Markdown
    ├── statuses.md             # 广播 Markdown
    ├── doulists.md             # 豆列 Markdown
    ├── albums.md               # 相册 Markdown
    └── README.md               # 总览索引
```

## 抓取流程

### 1. 列表抓取（`list` 模式）

对每个分类：
1. 访问列表第一页
2. 提取总条目数
3. 计算总页数
4. 循环翻页，每页提取条目列表信息（标题、链接、封面、评分、标签、短评）
5. 保存到 JSON 文件

### 2. 详情抓取（`detail` 模式）

基于列表数据：
1. 读取已抓取的列表数据
2. 对每个条目，访问详情页
3. 提取完整信息（简介、作者/导演、出版社、ISBN、评分等）
4. 合并列表和详情数据，保存到 JSON 文件

### 3. 日记抓取

1. 访问日记列表页
2. 翻页获取所有日记链接
3. 逐篇访问日记详情页
4. 提取标题、日期、正文内容、回应数

### 4. Markdown 导出

将 JSON 数据转换为 Markdown 文档，按分类组织，包含表格和详细描述。

## 断点续传机制

- `archive_state.json` 记录每个分类的抓取进度（当前页、已抓取条目数、最后更新时间）
- 支持 `--resume` 参数从上次中断处继续
- 已抓取的详情不会重复请求
- 每 10 页自动保存一次中间数据，防止超时丢失

## 限速与反爬

- 默认每请求间隔 2 秒
- 支持 `--delay` 自定义间隔
- 详情页抓取支持 `--batch-size` 分批处理，避免长时间占用浏览器

## 注意事项

1. **数据量大**：完整抓取可能需要数小时（3000+ 电影、800+ 书等），建议分批运行
2. **网络稳定**：确保网络连接稳定，避免中断
3. **不要关闭浏览器**：抓取过程中保持 WebBridge 浏览器打开
4. **存储空间**：图片封面和完整数据可能占用数百 MB 空间

## 常见问题

**Q: 抓取中断后如何继续？**
A: 使用 `--resume` 参数，脚本会自动从 `archive_state.json` 读取进度并继续。

**Q: 只想抓某个分类？**
A: 使用 `--categories movies` 只抓电影，或 `--categories books,notes` 抓取书籍和日记。

**Q: 可以先抓列表，后抓详情吗？**
A: 可以。先用 `--mode list` 快速抓取所有列表，确认数据完整性后再用 `--mode detail` 抓取详情。

**Q: Markdown 可以自定义模板吗？**
A: 可以修改 `scripts/exporter.py` 中的模板函数，调整输出格式。

**Q: 数据可以导入新豆瓣账号吗？**
A: 本工具只负责抓取和导出。导入新账号需要利用豆瓣的标记/收藏 API（需登录态），建议基于抓取的 JSON 数据编写导入脚本。

## 项目结构

```
.
├── scripts/
│   ├── archive.py          # 主抓取脚本
│   ├── exporter.py         # Markdown 导出脚本
│   └── test_archive.py     # 测试脚本
├── references/
│   └── page_structure.md   # 豆瓣页面结构参考
├── SKILL.md                # Kimi Skill 元数据
├── README.md               # 本文件
├── requirements.txt        # 依赖
├── LICENSE                 # 许可证
└── .gitignore              # Git 忽略规则
```

## 许可证

MIT License — 详见 [LICENSE](LICENSE)

## 致谢

- [Kimi WebBridge](https://www.kimi.com/features/webbridge) 提供浏览器自动化能力
- [豆瓣](https://www.douban.com) 提供数据来源

---

> 注意：本工具仅用于个人数据备份，请遵守豆瓣使用条款，不要用于商业用途或大规模爬取。
