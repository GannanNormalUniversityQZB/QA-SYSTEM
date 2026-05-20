# QA 问答系统 — 开发报告（自动索引与 PDF 支持修复）

## 1. 问题描述

![image-20260519131414097](C:\Users\qzb\AppData\Roaming\Typora\typora-user-images\image-20260519131414097.png)

用户在 `docs/rag/` 目录下新增了一份 PDF 文件（约 7800 字符），启动系统后在 RAG 模式下提问，模型告知只能访问 `.txt` 文件内容，无法检索 PDF 中的信息。

**问题现象：**
- RAG 检索仅返回 `.txt` 文件内容，新增 PDF 文件被忽略
- 系统没有在启动时自动索引文档

## 2. 根因分析

经过逐层排查，确认问题有两个层面：

### 2.1 缺失启动自动索引

`app.py` 中 `create_app()` 仅初始化了 session 数据库（`init_db()`），从未调用 RAG 文档索引。用户添加文件后必须手动 `POST /api/reindex` 才能生效，这是导致用户体验中断的直接原因。

### 2.2 Flask Debug Reloader 进程隔离

在 `debug=True` 模式下，Werkzeug 使用 reloader 创建子进程运行 Flask 应用。`_auto_index_rag()` 调用 `index_documents()` 时，后者内部创建新的 `PersistentClient`、删除旧 Collection、重建 Collection 并将数据写入 `data/chroma/`。在 reloader 子进程中，ChromaDB 的 Client 生命周期与父进程冲突，导致 `collection.add()` 未能正确执行。

### 2.3 嵌入耗时

PDF 文档产生了 18 个分块（加上 .txt 的 2 个共 20 个），每个分块需通过 Ollama `/api/embeddings` 调用 `nomic-embed-text` 模型生成 768 维向量。20 个分块嵌入总计耗时约 60–70 秒，属于一次性的启动开销。

## 3. 解决方案

### 3.1 新增启动时自动索引

修改 `app.py`，在 `__main__` 块中、`app.run()` 之前执行 `do_auto_index()`：

```python
if __name__ == "__main__":
    print("[RAG] Starting auto-index...", flush=True)
    do_auto_index()
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
```

关键设计：
- `do_auto_index()` 放在 `create_app()` 和 `app.run()` 之前，避免 Flask context 和 reloader 干扰
- `use_reloader=False` 禁用自动重载，防止子进程中 ChromaDB 状态冲突
- `debug=True` 保留以支持详细的错误追踪

### 3.2 新增 embedder 辅助函数

在 `src/rag/embedder.py` 中新增：
- `count_documents()` — 查询当前索引文档数
- `auto_index(documents)` — 仅当 Collection 为空时才执行索引（供后续扩展用）
- `_do_index(documents)` — 内部实现，完成 delete → create → add 流程

### 3.3 保留下来的行为

- `POST /api/reindex` 端点保持不变，用户仍可手动触发全量重索引
- `index_documents()` 函数对外行为不变，内部重构为调用 `_do_index()`

## 4. 变更文件

| 文件 | 变更内容 |
| --- | --- |
| `app.py` | 新增 `do_auto_index()` 函数；移至 `__main__` 中 `app.run()` 前调用；`use_reloader=False` |
| `src/rag/embedder.py` | 新增 `count_documents()`、`auto_index()`；重构 `index_documents()` 内部委托 `_do_index()` |

前端代码无变更。

## 5. 验证结果

| 测试项 | 结果 |
| --- | --- |
| 启动时自动索引（清理 data/ 后重启） | 通过 — 索引 2 个文档 → 20 个分块 |
| PDF 内容检索 | 通过 — source 正确指向 PDF 文件名 |
| RAG 问答准确度 | 通过 — 正确提取竞赛加分标准、分值明细 |
| 原 .txt 文件检索不受影响 | 通过 |
| 服务就绪前索引耗时 | ~60-70 秒（20 个分块，nomic-embed-text 嵌入） |

### 验证 RAG 输出示例

```
问题: 研究生综合测评中学科竞赛加分标准是什么

答案: 根据参考文档中的学科竞赛加分标准：
1. 基础分值：
   - 国家级：一等奖50分，二等奖35分...
   - 省级：一等奖35分，二等奖25分...
   - ...

Source: （定稿）计算机科学与技术学院研究生综合测评实施细则（三）.pdf
```

## 6. 注意事项

- 启动时自动索引会阻塞 Flask 服务，大文档集可能需较长时间
- 后续可优化为：后台异步索引 + 就绪前返回「索引中」状态
- `use_reloader=False` 意味着代码修改后需手动重启
