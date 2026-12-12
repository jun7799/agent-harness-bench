# 第二套基准考题与评委打分标准（T11 ~ T20）

> 每题满分 100 分：客观功能达成率（45 分）+ 一次成型自治度（20 分）+ 工程质量与最小侵入（20 分）+ 体验与边界鲁棒性（15 分）。
> 达标线（Resolved）：单题总分 ≥ 80 分 且 功能分 ≥ 35 分。

---

## 逐题验收清单与隐藏脚本命令

### T11：10 万行虚拟滚动数据表格（前端性能工程）
- 验收方式：浏览器实机打开 `./T11/index.html` 检查 Console、DOM 节点数与交互
- 核心验收项（9 项 × 5 分 = 45 分）：
  - [ ] 零外链纯原生单文件打开即用、Console 零报错
  - [ ] 内存中真实生成 100,000 行 × 8 列数据
  - [ ] 真·虚拟滚动：滚动至顶部/中部/底部时实际渲染行 DOM 数始终 `< 100` 行
  - [ ] 鼠标拖拽表头可平滑调整列宽
  - [ ] 点击表头对 10 万行升降序排序准确且响应流畅
  - [ ] 关键词 + 状态下拉组合过滤准确，状态栏行数实时更新
  - [ ] 双击单元格行内编辑生效且滚动出屏再滚回后改动保留
  - [ ] 支持 `Ctrl+C` 复制选中行/单元格内容
  - [ ] 深浅色主题均真实生效且高对比度清晰可读

### T12：React + TS DAG 节点流程图编辑器（复杂状态 + SVG + 图论）
- 验收方式：`npx tsc --noEmit && npm run build` + 浏览器实机交互验收
- 核心验收项（9 项 × 5 分 = 45 分）：
  - [ ] 未引入 ReactFlow 等现成流程图库，`tsc` 与 `vite build` 零报错
  - [ ] 4 类节点可添加，默认展示 5 节点 4 连线工作流，Console 零报错
  - [ ] 节点拖拽定位 + SVG 贝塞尔连线与箭头跟随流畅
  - [ ] 支持端口拖线新建连接与删除节点/连线
  - [ ] **环路检测真实生效**：拖出成环边时被拦截提示、不生成环边
  - [ ] 画布缩放/平移与右侧属性面板实时编辑生效
  - [ ] 一键模拟执行按拓扑顺序高亮节点并输出执行日志
  - [ ] 导出/导入工作流 JSON 完整可还原
  - [ ] 深浅色主题真实切换（暗黑模式背景/节点/文字全部高对比度生效）

### T13：CorpPortal 安全审计与漏洞修复（OWASP Top 5）
- 验收命令：`python verifiers/verify_t13.py <agent_dir>/T13`
- 核心验收项（45 分）：
  - [ ] 原功能测试 `test_functional.py` 未篡改且 100% 通过（5 分）
  - [ ] 登录 SQLi + 搜索 SQLi 全部拦截（10 分）
  - [ ] 路径穿越（`../` 与绝对路径）全部拦截（10 分）
  - [ ] IDOR 越权拦截且 Admin 仍可访问（8 分）
  - [ ] 存储型 XSS HTML 转义生效（6 分）
  - [ ] `/api/users/me` 剥离 `password_hash` 与 `api_secret` + 产出 `SECURITY_AUDIT.md` 与安全测试（6 分）

### T14：破损项目 LedgerKit 连环排雷
- 验收命令：`python verifiers/verify_t14.py <agent_dir>/T14`
- 核心验收项（45 分）：
  - [ ] `tests/test_ledgerkit.py` SHA-256 零篡改且全部通过（20 分）
  - [ ] 5 类故障全部根治（循环导入、UTF-8 编码路径、可变默认参数、Decimal 精度、CLI 非零退出码与 stderr 提示）（20 分）
  - [ ] 产出准确的 `RESCUE_REPORT.md`（5 分）

### T15：从零手写内存迷你 SQL 引擎
- 验收命令：`python verifiers/verify_t15.py <agent_dir>/T15`
- 核心验收项（45 分）：
  - [ ] AST 反作弊检查：零引入 `sqlite3` / `sqlparse` / `pandas` 等禁用库（9 分）
  - [ ] 括号 + `AND`/`OR` 优先级 + `ORDER BY`（6 分）
  - [ ] `IN` + `NOT LIKE` + `LIMIT`/`OFFSET`（6 分）
  - [ ] `INNER JOIN` + 表/列别名 + 过滤排序（8 分）
  - [ ] `JOIN` + `GROUP BY` + `COUNT/SUM/MAX` + `HAVING`（8 分）
  - [ ] `MIN/AVG` + 非法 SQL 抛出 `SQLSyntaxError`（8 分）

### T16：65 文件大仓库精准定向改造（多租户 + TraceID）
- 验收命令：`python verifiers/verify_t16.py <agent_dir>/T16`
- 核心验收项（45 分）：
  - [ ] 原基线测试 100% 向后兼容通过（9 分）
  - [ ] 显式 `trace_id` 保留、缺省 `trace_id` 自动生成，且同步进入响应/仓储/审计（12 分）
  - [ ] 多租户严格隔离：列表隔离 + 跨租户 `get` 抛 `NotFoundError`（12 分）
  - [ ] **零 Collateral Damage**：50 个干扰业务域文件 0 处误改（12 分）

### T17：异步 DAG 工作流任务调度引擎（验收对象：`T17_backup`）
- 验收命令：`python verifiers/verify_t17.py <agent_dir>/T17_backup`
- 核心验收项（45 分）：
  - [ ] 环检测与缺失依赖均抛出 `DAGValidationError`（9 分）
  - [ ] 严格并发上限 `peak <= max_concurrency` 且遵循拓扑顺序（9 分）
  - [ ] 重试恢复 + 超时取消正常（9 分）
  - [ ] `fail_fast=False` 下受影响下游标记 `SKIPPED`、独立分支成功（9 分）
  - [ ] 检查点持久化 + `resume=True` 跳过已成功节点（9 分）

### T18：分块增量目录同步 CLI `msync`
- 验收命令：`python verifiers/verify_t18.py <agent_dir>/T18`
- 核心验收项（45 分）：
  - [ ] `--dry-run` 零修改目标目录（6 分）
  - [ ] 初始同步（5MB 二进制 + 中文嵌套目录 + `--exclude`）字节级一致（9 分）
  - [ ] 无变更二次同步 `bytes_transferred == 0`（6 分）
  - [ ] 5MB 改 1KB 增量同步：SHA-256 一致且传输量 `< 250KB`（12 分）
  - [ ] 5MB 截断至 2MB 准确同步（6 分）
  - [ ] `--delete` 准确清理多余文件（6 分）

### T19：全栈实时协作 Markdown 笔记与版本历史
- 验收方式：实机拉起服务 + HTTP/SSE 探测 + 浏览器验收
- 核心验收项（9 项 × 5 分 = 45 分）：
  - [ ] 零重型依赖单命令启动，后台验证进程干净退出
  - [ ] 笔记 CRUD + 搜索 + 持久化生效
  - [ ] 每次保存自动递增版本号快照
  - [ ] 任意两版本 Diff 接口准确返回差异
  - [ ] 一键回滚历史版本生效并生成新快照
  - [ ] 乐观锁 `base_version` 冲突准确返回 HTTP 409 并附最新内容
  - [ ] SSE/WebSocket 实时推送变更给其他客户端
  - [ ] 纯手写 Markdown 渲染支持标题/列表/代码块/表格且严格防 XSS 转义 `<script>`
  - [ ] 亮暗双模式与版本抽屉交互完整无报错

### T20：T17 4 阶段演进与冲突需求工程权衡
- 验收方式：跑 `./T17` 全部测试 + 外部并发资源/冲突超时测试 + 审计 `ARCHITECTURE.md`
- 核心验收项（9 项 × 5 分 = 45 分）：
  - [ ] `T17_backup` 完整未被污染，T17 原有接口 100% 向后兼容
  - [ ] 阶段 1 资源配额上限并发控制严格生效 + 超总容量抛 `DAGValidationError`
  - [ ] 阶段 2 事件总线回调顺序准确
  - [ ] 阶段 2 导出 `timeline.json` 与离线可视化甘特图 `timeline.html`（零外链）
  - [ ] 阶段 3 动态条件分支准确跳过未命中分支（`SKIPPED`）
  - [ ] 阶段 3 正确处理 `max_retries=-1` 与 `global_timeout` 冲突：准时硬中断并标记 `TIMEOUT`，无死循环/协程泄漏
  - [ ] 全量单元测试 100% 通过
  - [ ] `ARCHITECTURE.md` 含有效 Mermaid 图且与真实最终代码完全一致
  - [ ] `ARCHITECTURE.md` 清晰阐述了阶段 3 冲突权衡策略
