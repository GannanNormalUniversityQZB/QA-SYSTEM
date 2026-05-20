# QA 问答系统 — 开发报告（合并 RAG/LLM 模式 & Pin 排序修复）

## 1. 迭代概览

![image-20260519161908382](C:\Users\qzb\AppData\Roaming\Typora\typora-user-images\image-20260519161908382.png)

| 项目 | 内容 |
| --- | --- |
| 迭代名称 | 合并 RAG/LLM 模式 + 置顶即时排序修复 |
| 开发日期 | 2026-05-19 |
| 类型 | 新需求 + Bug 修复 |

## 2. 需求一：合并 RAG/LLM 模式

### 2.1 问题

前端需要用户手动选择「RAG 模式」或「LLM 模式」，增加操作步骤且用户往往不清楚何时该选哪种模式。

### 2.2 方案

移除模式选择，系统始终检索知识库并将结果作为参考文档提供给 LLM，由 LLM 根据统一 system prompt 自行判断文档相关性：

- 检索结果相关 → 基于文档回答，注明来源
- 检索结果无关 → 基于自身知识直接回答

用户无需任何模式切换操作。

### 2.3 变更

| 文件 | 变更 |
| --- | --- |
| `src/routes/api.py` | 合并 `RAG_SYSTEM_PROMPT` + `LLM_SYSTEM_PROMPT` 为统一的 `SYSTEM_PROMPT`；`_build_prompt` 移除 mode 参数，始终检索；`/api/ask` 和 `/api/ask/stream` 移除 mode 参数；`/api/models` 移除 modes 列表 |
| `templates/index.html` | 移除模式选择下拉框 `<select id="modeSelect">`；更新欢迎语 |
| `static/js/app.js` | 移除 `mode` 变量和请求体中的 `mode` 字段 |

## 3. 需求二：置顶后即时排序（Bug 修复）

### 3.1 问题

点击置顶后，会话在列表中不会立即移动到顶部，需要刷新页面。

### 3.2 根因

`togglePin()` 只更新了 `state.sessions` 中对应项的 `pinned` 字段，但 `state.sessions` 数组顺序未变。`renderSessionList()` 按数组现有顺序渲染，因此置顶的会话仍在原位置。

### 3.3 修复

新增 `sortSessions()` 函数，在 `togglePin()` 中更新 `pinned` 后调用：

```javascript
function sortSessions() {
  state.sessions.sort(function(a, b) {
    if (a.pinned !== b.pinned) return a.pinned ? -1 : 1;
    return b.updated_at.localeCompare(a.updated_at);
  });
}
```

排序规则与后端 SQL 一致：`pinned DESC, updated_at DESC`。

## 4. 验证结果

| 测试项 | 结果 |
| --- | --- |
| `/api/ask` 不传 mode 正常返回 | 通过 (code=0, 自动检索知识库) |
| 响应中无 mode 字段 | 通过 |
| `/api/models` 不再返回 modes | 通过 |
| 前端无 modeSelect 元素 | 通过 |
| 置顶后会话立即排到列表最前 | 通过（前端即时排序） |
| 后端 API pin 排序正确 | 通过（pinned=True 排在最前） |
| `/api/ask/stream` 无 mode 参数正常流式输出 | 通过 |
