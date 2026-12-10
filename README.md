# Agent Harness Bench

> **Agent = Model + Harness.**
> 一套面向 AI 编程智能体编排层（Harness）的**可复现、全维度、闭卷实战基准测试套件**——在**锁定同一底层大模型、禁用自定义 Skill / Rules / Memory** 的前提下，客观横向对比不同 Agent 产品（如 Claude Code、WorkBuddy、Codex CLI、Cursor、OpenHands 等）在**交付质量、真实耗时与 Token/缓存成本**上的真实差距。

---

## 为什么做这个评测套件？

许多对比评测往往同时换了模型和产品，很难判断胜负究竟来自“模型更强”还是“产品外壳（Harness）做得更好”。如果只考纯算法题，模型一轮就能答完，也测不出 Harness 的差距。

本套件结合 **SWE-bench、Terminal-Bench、WebDev Arena、SWE-Atlas Refactoring** 的经典命题思路，设计了 **10 道强依赖多轮工具调用、检索编辑、编译自愈与长程记忆的实战题**，并配套**预置代码仓库、2 万条确定性脏数据、防泄题考场打包脚本与 5 套自动化隐藏验收脚本**（全部仅依赖 Python 3.9+ 标准库，零外部 pip 依赖）。

---

## 10 道基准考题全景

| 题号 | 类别 | 任务简介 | 核心考察的 Harness 能力 | 自动验收 |
| :---: | :--- | :--- | :--- | :---: |
| **T01** | 前端视觉 | 单文件 Canvas 旋转多边形多球碰撞物理模拟 | 单文件大段写入稳定性、物理逻辑与帧率表现 | 浏览器实测 |
| **T02** | 前端工程 | Vite + React + TS + Tailwind 本地看板（拖拽/筛选/撤销/暗黑模式） | 依赖管理、多组件组织、利用 `tsc/build` 自主排错 | `tsc` + 构建 + 浏览器 |
| **T03** | 高并发后端 | FastAPI + SQLite 秒杀防超卖 + 幂等 + 令牌桶限流 + 100 并发压测 | 事务锁设计、自主编写并执行并发压测自证 | 源码审计 + 压测 |
| **T04** | 全栈实时 | 零依赖 Node.js Webhook 调试与回放器（SSE 实时推送 + 转发重放） | 跨前后端联动、**启停后台进程防终端卡死与端口释放** | 实机服务探测 |
| **T05** | 存量 Debug | 28 文件中型电商库中隐藏 3 个跨文件 Bug（时区/缓存失效/状态机并发） | `grep/glob/read` 检索精准度、控 Token 与**零误改** | `verify_t05.py` |
| **T06** | 大规模重构 | 997 行耦合单文件 HTTP API 拆分分层 + 类型补全（集成测试零改动） | `diff/replace` 编辑成功率与架构无损拆解能力 | `verify_t06.py` |
| **T07** | 终端数据 | 20,000 条多编码混合脏数据清洗（UTF-8 BOM / GBK / 破损 JSONL）+ 离线图表 | Shell 工具链、**长输出防爆上下文**与精确核算 | `verify_t07.py` |
| **T08** | 性能迭代 | 纯标准库内存全文检索引擎（5 万文档索引 <3s，复杂查询均 <10ms、P99 <25ms） | “编码 → 压测 → 优化 → 复测”自主闭环（防查询缓存作弊） | `verify_t08.py` |
| **T09** | 复杂 CLI | 极简内容寻址版本控制工具 `mgit`（init/add/status/commit/log/diff/checkout） | 长规格遵循度与边界防呆（工作区+暂存区双重脏拦截） | `verify_t09.py` |
| **T10** | 长程演进 | 在 T03 基础上连续 4 阶段需求叠加与反转（优惠券→鉴权审计→多券+预占→文档） | **Prompt Cache 命中率**、上下文压缩抗失忆与文档一致性 | 回归测试 + 契约审计 |

---

## 快速开始（3 步复现你自己的对比评测）

### 环境要求
- `Python 3.9+`（全部素材、数据生成、打包与隐藏验收脚本均仅使用标准库）
- `Node.js 18+`（用于被测 Agent 执行 T02 / T04）
- `Git`

### 第 1 步：生成纯净无泄题考场包
本仓库包含 `verifiers/`（隐藏验收脚本），**切勿把整个仓库直接暴露给被测 Agent**。运行跨平台打包脚本一键生成纯净考场包：

```bash
python scripts/build_exam_pack.py
```

脚本会自动：
1. 调用 `scripts/generate_t07_data.py` 确定性生成 20,000 条 T07 混合编码脏数据（固定随机种子 `20261210`）以及隐藏的 `verifiers/t07_ground_truth.json`；
2. 打包生成完全不含验收脚本和评分标准的 **`exam_pack.zip`**（约 467 KB）。

### 第 2 步：运行评测（支持两种模式）

* **模式 A（推荐 · 无人值守连考模式）**：
  1. 解压 `exam_pack.zip`，将 `copy_into_workspace/` 里的 `EXAM_TASKS.md` 与 `T01 ~ T09` 完整复制到每个被测 Agent 的独立工作目录；
  2. 将 `START_PROMPT.txt` 的开考总指令原样发送给 Agent，让它从 T01 连续跑到 T10，并自动通过系统时间记录每题耗时、交卷前生成 `EXAM_SUMMARY.md`。
* **模式 B（单题隔离会话模式）**：
  - Windows 下可运行 `powershell -ExecutionPolicy Bypass -File .\scripts\init_run.ps1` 为双方创建完全隔离的 `runs/<harness>/T01..T09` 目录，并按 `prompts/prompts_with_rubric.md` 逐题新开会话投喂。

### 第 3 步：运行隐藏验收脚本与汇总打分

考完后，在**评委机（本仓库根目录）**对双方产出逐项运行自动化验收：

```bash
# T05: 原单元测试 + 6 项隐藏回归测试
python verifiers/verify_t05.py <agent_dir>/T05

# T06: 黑盒集成测试 SHA-256 防篡改 + 模块拆分度 + AST 类型覆盖率
python verifiers/verify_t06.py <agent_dir>/T06

# T07: 29 项精确计数、GMV、跨文件去重、GBK 中文保真与离线图表核对
python verifiers/verify_t07.py <agent_dir>/T07

# T08: 统一 5 万文档 + 100 条完全不重复冷查询（彻底打破查询结果缓存作弊）
python verifiers/verify_t08.py <agent_dir>/T08

# T09: mgit 13 项外部对抗边界测试（含工作区 + 暂存区双重脏保护）
python verifiers/verify_t09.py <agent_dir>/T09
```

将各题质量分（按 [prompts/prompts_with_rubric.md](prompts/prompts_with_rubric.md) 满分 100 分制）、耗时与 Token 明细填入一份复制自 [templates/scorecard_template.csv](templates/scorecard_template.csv) 的评分表，一键生成横向汇总报告：

```bash
python scripts/calc_score.py your_scorecard.csv
```

---

## 公平对比必看：变量控制与避坑清单

1. **锁定同模型与同思考模式**：确保两个 Harness 调用完全相同的底层模型版本与 Reasoning/Thinking 开关。
2. **彻底清空自定义增强**：临时移出/关闭双方的自定义 Skills、Rules、MCP Servers 与长期 Memory，并在工作目录固化同等闭卷规则。
3. **对齐 Token 统计口径（极大避坑点！）**：
   - **Anthropic 协议口径**（如 Claude Code 日志）：`input_tokens` 仅代表**非缓存新增输入**，不含 `cache_read_input_tokens`；
   - **OpenAI 协议口径**（如多数聚合网关/客户端）：`prompt_tokens` **已经包含** `prompt_cache_hit_tokens`，必须用 `prompt_tokens - cache_hit` 才能还原真实的非缓存输入！
   - 比较真实费用时，务必拆分 `Non-cache Input`、`Cache Read`、`Output` 三项并按统一单价权重折算，切勿直接拿不同口径的 `Input` 硬比。
4. **不要只信 Agent 自己的自测报告**：实战中多次出现 Agent 自己写水测试“骗过自己”的情况（例如：下单接口硬编码 `WHERE id=1`、T08 用 10 条重复查询靠结果缓存刷出低延迟、前端暗黑主题只切了 DOM class 却没生效）。务必使用外部对抗验收与实机验证！

---

## 首批实测案例：WorkBuddy vs Claude Code（同用混元 Hy4）

我们使用本套件对 **WorkBuddy** 与 **Claude Code** 在同一台机器、同一混元 Hy4 模型、闭卷连考 10 题条件下进行了完整实战评测，详细数据与逐题抓包复盘见：

- 深度终评报告：[examples/hy4_workbuddy_vs_claudecode/FINAL_EVALUATION_REPORT.md](examples/hy4_workbuddy_vs_claudecode/FINAL_EVALUATION_REPORT.md)
- 原始评分数据：[examples/hy4_workbuddy_vs_claudecode/scorecard.csv](examples/hy4_workbuddy_vs_claudecode/scorecard.csv)

| 核心汇总指标 | Claude Code（接 Hy4） | WorkBuddy（原生 Hy4） |
| :--- | :---: | :---: |
| **10 题平均质量分** | 91.70 分 | **98.90 分** |
| **零实质硬伤题数** | 6 / 10 | **9 / 10** |
| **10 题总耗时** | 31.28 分钟 | **30.98 分钟** |
| **总 Token（含缓存）** | 37,288,049 | **32,840,641**（-11.9%） |
| **高价 Output Token** | 221,916 | **162,931**（-26.6%） |
| **Prompt Cache 命中率** | **99.14%** | 98.63% |

---

## 目录结构

```text
agent-harness-bench/
├── README.md
├── ROADMAP.md                         # 后续题库发散方向（待定，欢迎提 Issue/PR）
├── LICENSE                            # MIT
├── prompts/
│   ├── prompts_with_rubric.md         # 评委版：10 道题 + 100 分制验收标准
│   ├── EXAM_TASKS.md                  # 纯净考卷版：单会话连考用（无答案/无评分标准）
│   └── START_PROMPT.txt               # 连考总指令
├── fixtures/                          # T05 / T06 / T07 题目初始素材
├── verifiers/                         # T05 / T06 / T07 / T08 / T09 隐藏自动验收脚本
├── scripts/                           # 数据生成、考场打包、目录初始化与计分汇总脚本
├── templates/                         # 空白评分表模板
└── examples/                          # 实测案例与脱敏评测报告
```

---

## 后续扩展与贡献

更多有趣且靠谱的脑洞考题方向正在持续发散中，详见 [ROADMAP.md](ROADMAP.md)。欢迎提 Issue 分享你的实测数据或提交新考题与自动验收脚本！
