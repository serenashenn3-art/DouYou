# 豆瓣页面结构参考

本文档记录豆瓣各页面 DOM 结构，供 `archive.py` 中的 JavaScript 提取器参考。

## 通用列表页结构

豆瓣书影音列表页采用统一结构，每页默认 15 条。

### 列表项选择器

```javascript
// 列表容器
".item"  // 每个条目

// 字段提取
".title a"       // 标题和链接
"img"            // 封面图
".date"          // 标记日期
".tags"          // 标签（如"经典,科幻"）
".comment"       // 短评
".rating"        // 用户评分（class 如 stars40 = 4星）
```

### 评分 class 映射

```javascript
// 评分通过 class 名中的数字表示，starsX0 表示 X 星
// 例如：stars40 = 4星, stars35 = 3.5星, stars50 = 5星
const ratingMatch = className.match(/stars(\d+)/);
const stars = ratingMatch ? parseInt(ratingMatch[1]) / 10 : null;
```

### 分页 URL 模式

```
https://{domain}/people/{uid}/{action}?start={start}&sort=time&rating=all&filter=all&mode=list
```

- `start` 从 0 开始，每页递增 15
- `mode=list` 为列表视图（部分页面默认为 grid 视图）
- `sort=time` 按时间排序

### 总条目数提取

```javascript
// 通常在 .count 元素中
const countText = document.querySelector('.count')?.textContent || '';
const match = countText.match(/(\d+)/);
const total = match ? parseInt(match[1]) : 0;
```

---

## 电影列表页

**URL**: `https://movie.douban.com/people/{uid}/{do|wish|collect}`

**子分类**:
- `do`: 在看
- `wish`: 想看
- `collect`: 看过

**提取器**:
```javascript
Array.from(document.querySelectorAll('.item')).map(item => {
    const titleEl = item.querySelector('.title a');
    return {
        title: titleEl?.textContent?.trim() || '',
        href: titleEl?.href || '',
        img: item.querySelector('img')?.src || '',
        date: item.querySelector('.date')?.textContent?.trim() || '',
        tags: item.querySelector('.tags')?.textContent?.trim() || '',
        comment: item.querySelector('.comment')?.textContent?.trim() || '',
        my_rating: (item.querySelector('.rating')?.className?.match(/stars(\d+)/)?.[1] || '') / 10
    };
}).filter(x => x.title)
```

---

## 电影详情页

**URL**: `https://movie.douban.com/subject/{id}/`

**字段提取**:
```javascript
const title = document.querySelector('h1 span')?.textContent?.trim() || '';
const year = document.querySelector('.year')?.textContent?.trim() || '';
const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';
const summary = document.querySelector('[property="v:summary"]')?.textContent?.trim() || '';

// #info 文本块解析
const info = document.querySelector('#info')?.textContent?.trim() || '';
const directors = info.match(/导演:\s*([^\n]+)/)?.[1]?.trim() || '';
const writers = info.match(/编剧:\s*([^\n]+)/)?.[1]?.trim() || '';
const actors = info.match(/主演:\s*([^\n]+)/)?.[1]?.trim() || '';
const genre = info.match(/类型:\s*([^\n]+)/)?.[1]?.trim() || '';
const country = info.match(/制片国家\/地区:\s*([^\n]+)/)?.[1]?.trim() || '';
const duration = info.match(/片长:\s*([^\n]+)/)?.[1]?.trim() || '';
const imdb = info.match(/tt\d+/)?.[0] || '';
```

---

## 书籍列表页

**URL**: `https://book.douban.com/people/{uid}/{do|wish|collect}`

**结构同电影列表页**，使用相同选择器。

---

## 书籍详情页

**URL**: `https://book.douban.com/subject/{id}/`

**字段提取**:
```javascript
const title = document.querySelector('h1 span')?.textContent?.trim() || '';
const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';
const summary = document.querySelector('.intro')?.textContent?.trim() || '';

const info = document.querySelector('#info')?.textContent?.trim() || '';
const author = info.match(/作者:\s*([^\n]+)/)?.[1]?.trim() || '';
const publisher = info.match(/出版社:\s*([^\n]+)/)?.[1]?.trim() || '';
const year = info.match(/出版年:\s*([^\n]+)/)?.[1]?.trim() || '';
const pages = info.match(/页数:\s*([^\n]+)/)?.[1]?.trim() || '';
const price = info.match(/定价:\s*([^\n]+)/)?.[1]?.trim() || '';
const isbn = info.match(/ISBN:\s*([^\n]+)/)?.[1]?.trim() || '';
```

---

## 音乐列表页

**URL**: `https://music.douban.com/people/{uid}/{wish|collect}`

**结构同电影列表页**，使用相同选择器。

---

## 音乐详情页

**URL**: `https://music.douban.com/subject/{id}/`

**字段提取**:
```javascript
const title = document.querySelector('h1 span')?.textContent?.trim() || '';
const rating = document.querySelector('.rating_num')?.textContent?.trim() || '';

const info = document.querySelector('#info')?.textContent?.trim() || '';
const artist = info.match(/表演者:\s*([^\n]+)/)?.[1]?.trim() || '';
const genre = info.match(/流派:\s*([^\n]+)/)?.[1]?.trim() || '';
const year = info.match(/发行时间:\s*([^\n]+)/)?.[1]?.trim() || '';
const publisher = info.match(/出版者:\s*([^\n]+)/)?.[1]?.trim() || '';
```

---

## 日记列表页

**URL**: `https://www.douban.com/people/{uid}/notes`

**提取器**:
```javascript
// 日记列表中的链接
Array.from(document.querySelectorAll('a')).filter(a => a.href.includes('/note/')).map(a => ({
    title: a.textContent.trim(),
    href: a.href
})).filter(x => x.title.length > 3 && x.title.length < 200)
```

**注意**: 日记列表页的分页可能通过 AJAX 或不同结构实现，需要动态观察。

---

## 日记详情页

**URL**: `https://www.douban.com/note/{id}/`

**字段提取**:
```javascript
const title = document.querySelector('h1')?.textContent?.trim() || '';
const content = document.querySelector('#note-content')?.innerHTML || 
                document.querySelector('#link-report')?.innerHTML || 
                document.querySelector('article')?.innerHTML || '';
const textContent = document.querySelector('#note-content')?.textContent?.trim() || '';
const author = document.querySelector('.note-author')?.textContent?.trim() || '';
const date = document.querySelector('.pub-date')?.textContent?.trim() || '';
const responseCount = document.querySelector('.response-count')?.textContent?.trim() || '';
```

**注意**: `content` 可能包含 HTML，导出时建议同时保留 `textContent` 用于纯文本场景。

---

## 评论列表页

**URL**: `https://www.douban.com/people/{uid}/reviews`

**提取器**（结构可能因用户评论类型而异）:
```javascript
Array.from(document.querySelectorAll('.review-item, .item')).map(item => {
    return {
        title: item.querySelector('h2 a, .title a')?.textContent?.trim() || '',
        href: item.querySelector('h2 a, .title a')?.href || '',
        rating: item.querySelector('.rating')?.className?.match(/stars?(\d+)/)?.[1] || '',
        subject: item.querySelector('.subject-title')?.textContent?.trim() || '',
        subjectHref: item.querySelector('.subject-title a')?.href || '',
        content: item.querySelector('.content, .short-content')?.textContent?.trim() || '',
        date: item.querySelector('.main-meta, .date')?.textContent?.trim() || ''
    };
}).filter(x => x.title)
```

---

## 广播列表页

**URL**: `https://www.douban.com/people/{uid}/statuses`

**提取器**:
```javascript
Array.from(document.querySelectorAll('.status-item, .new-status')).map(item => {
    return {
        content: item.querySelector('.status-content, .text')?.textContent?.trim() || '',
        href: item.querySelector('a')?.href || '',
        date: item.querySelector('.created_at, .time')?.textContent?.trim() || '',
        responseCount: item.querySelector('.response-count')?.textContent?.trim() || ''
    };
}).filter(x => x.content)
```

---

## 片单/书单列表页

**URL**:
- 片单: `https://www.douban.com/people/{uid}/subject_doulists/movie`
- 书单: `https://www.douban.com/people/{uid}/subject_doulists/book`

**提取器**:
```javascript
Array.from(document.querySelectorAll('.doulist-item, .item')).map(item => {
    return {
        title: item.querySelector('.title a')?.textContent?.trim() || '',
        href: item.querySelector('.title a')?.href || '',
        count: item.querySelector('.count')?.textContent?.trim() || '',
        desc: item.querySelector('.desc')?.textContent?.trim() || ''
    };
}).filter(x => x.title)
```

---

## 相册列表页

**URL**: `https://www.douban.com/people/{uid}/photos`

**提取器**:
```javascript
Array.from(document.querySelectorAll('.album-item, .item')).map(item => {
    return {
        title: item.querySelector('.title a')?.textContent?.trim() || '',
        href: item.querySelector('.title a')?.href || '',
        img: item.querySelector('img')?.src || '',
        count: item.querySelector('.count')?.textContent?.trim() || ''
    };
}).filter(x => x.title)
```

---

## 已知页面变异

豆瓣页面会不定期更新，以下是需要注意的变异点：

1. **列表视图模式**: 部分页面默认为 grid 视图（图片网格），需要显式添加 `mode=list` 参数切换到列表视图以提取完整文本信息。
2. **AJAX 加载**: 部分页面（如广播、日记）可能使用 AJAX 分页，需要滚动页面或点击"更多"按钮加载。
3. **登录限制**: 部分用户内容（如隐私广播）仅在登录态下可见，确保 WebBridge 浏览器已登录。
4. **反爬**: 大量请求可能触发验证码或限制，建议保持合理的请求间隔（默认 2 秒）。
