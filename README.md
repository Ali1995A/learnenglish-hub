# LearnEnglish Hub

一个离线可用的静态导航页：支持搜索、分类筛选、收藏（本地保存）、浅色/深色主题。

## 使用

推荐用本地静态服务器打开（避免部分浏览器在 `file://` 下限制 `fetch` 读取 `data/*.json`）。

- PowerShell：`python -m http.server 5173`（需要已安装 Python）
- 浏览器打开：`http://localhost:5173/`（或 `http://localhost:5173/index.html`）

也可以直接双击打开 `index.html`（若遇到数据加载失败，请改用本地服务器方式）。

## 自定义链接

主数据文件是 `data/links_7cat.json`（页面默认读取该文件）。每条记录格式：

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

建议：

- `id` 用稳定且唯一的字符串（修改 `name/url` 不会影响收藏映射）
- `tags` 用于搜索命中（如：`词典`、`听力`、`口语`、`雅思`）

## 分类（7 类）

- 通用资料 / 幼儿英语 / 中小学英语 / 大学英语 / 考雅考G / 英语游戏 / 出国助手

## 从 EngLearner 导入

已抓取的原始数据在 `englearner_cn_index_links.json`，运行脚本会按站点的 7 类规则重分组并生成 `data/links_7cat.json`：

- PowerShell：`python scripts/reclassify_englearner.py`

脚本输出：

- `data/links_7cat.json`：页面使用
- `data/links_7cat.csv`：方便表格查看/编辑

## 检查链接可用性（可选）

用于快速发现不可访问/重定向的站点（会生成报告 `data/linkcheck_report.json`）：

- 检查全部：`python scripts/check_links.py`
- 只输出 404：`python scripts/check_links.py --only-404`

## 数据与本地存储

- 页面读取：`data/links_7cat.json`
- 收藏/主题：保存在浏览器 `localStorage`（同一浏览器同一域名/路径下生效）

## 发布（GitHub Pages，可选）

如果你想在线访问：

1. GitHub 仓库 `Settings` → `Pages`
2. `Build and deployment` 选择 `Deploy from a branch`
3. 选择 `main` 分支与根目录（`/`）

## 功能

- 搜索：标题/描述/标签/分类（快捷键 `/` 聚焦，`Esc` 清空）
- 分类：点击顶部分类标签切换
- 收藏：右上角“☆/★”切换收藏；“只看收藏”过滤
- 主题：浅色/深色切换（本地保存）

## 开发说明

- 入口文件：`index.html`
- 样式/脚本：`assets/styles.css`、`assets/app.js`
