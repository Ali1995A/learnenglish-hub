# LearnEnglish Hub

一个离线可用的静态导航页：支持搜索、分类筛选、收藏（本地保存）。

## 使用

- 直接双击打开 `index.html`
- 或用本地静态服务器（推荐，避免某些浏览器对 `fetch` 的限制）：
  - PowerShell：`python -m http.server 5173`（需要已安装 Python）
  - 然后打开：`http://localhost:5173/`（或 `http://localhost:5173/index.html`）

## 自定义链接

编辑 `data/links_7cat.json`，每条记录格式：

```json
{
  "id": "unique-id",
  "name": "站点名称",
  "url": "https://example.com/",
  "category": "分类",
  "description": "一句话描述",
  "tags": ["标签1", "标签2"]
}
```

## 从 EngLearner 导入

已抓取的原始数据在 `englearner_cn_index_links.json`，运行脚本会按站点的 7 类规则重分组并生成 `data/links_7cat.json`：

- PowerShell：`python scripts/reclassify_englearner.py`

## 检查链接可用性（可选）

- PowerShell：`python scripts/check_links.py`
- 只看 404：`python scripts/check_links.py --only-404`

## 功能

- 搜索：标题/描述/标签/分类（快捷键 `/` 聚焦，`Esc` 清空）
- 分类：点击顶部分类标签切换
- 收藏：右上角“☆/★”切换收藏；“只看收藏”过滤
- 主题：浅色/深色切换（本地保存）
