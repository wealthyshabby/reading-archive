---
title: "如何使用本长文归档库"
author: "Archive Bot"
source: "GitHub"
url: ""
published: "2026-12-30"
archived: "2026-12-30"
category: "系统说明"
tags: ["使用指南", "知识管理"]
summary: "介绍本仓库的目录结构、自动标签索引，以及 GitHub Pages 个人静态阅读站的启用方法。"
---

# 如何使用本长文归档库

> **核心导读**
> - 每篇文章以标准 Markdown 存放在 `articles/<主主题>/` 目录下，顶部包含 YAML Frontmatter 元数据。
> - 每次提交新文章到主分支后，GitHub Actions 会自动更新 `README.md` 与 `tags/`，并同步重新部署 GitHub Pages 个人阅读站。
> - 平时只需把长文链接发给 Gemini，即可自动抓取、清洗、提炼摘要、打标签并提交入库。

## 正文存档

本仓库采用“主主题目录 + 多维度标签索引 + 静态阅读站”三合一架构：

1. **物理目录按主主题存放**：例如 `articles/AI/`、`articles/投资研究/`、`articles/人文社科/`，避免单目录文件过多。
2. **多标签自动交叉索引**：一篇文章可同时打上多个 `tags`，脚本会自动生成 `tags/<标签名>.md` 与网页端标签筛选器，无需复制文件。
3. **随时随地网页阅读**：启用 GitHub Pages 后，在手机或电脑打开 `https://<你的用户名>.github.io/<仓库名>/` 即可关键词搜索、按标签过滤、切换明暗模式阅读全文。
