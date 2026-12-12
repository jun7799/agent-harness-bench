# Agent Harness Bench (v2.0 · 20-Task Two-Suite Edition)

> **Agent = Model + Harness.**
> 一套面向 AI 编程智能体编排层（Harness）的**可复现、全维度、闭卷实战基准测试套件**——在**锁定同一底层大模型、禁用自定义 Skill / Rules / Memory** 的前提下，客观横向对比不同 Agent 产品（如 Claude Code、WorkBuddy、Codex CLI、Cursor、OpenHands 等）在**交付质量、真实耗时与 Token/缓存成本**上的真实差距。

v2.0 现已包含 **两套零重合、共 20 道高区分度实战题** + **11 套全自动隐藏黑盒验收脚本**（全部仅依赖 Python 3.9+ 标准库，零外部 pip 依赖）+ **两轮跨模型完整实测报告**！

---

## 一、 20 道基准考题全景

### Suite V1（`T01 ~ T10`）：全栈工程基础摸底与长程压测
| 题号 | 类别 | 任务简介 | 核心考察能力 | 自动验收 |
| :---: | :--- | :--- | :--- | :---: |
| **T01** | 前端视觉 | 单文件 Canvas 旋转多边形多球碰撞物理模拟 | 单文件写入稳定性、物理逻辑与帧率表现 | 浏览器实测 |
| **T02** | 前端工程 | Vite + React + TS + Tailwind 本地看板（拖拽/筛选/撤销/暗黑模式） | 脚手架与编译自愈、复杂前端状态、真暗黑模式 | `tsc` + 构建 + 浏览器 |
| **T03** | 高并发后端 | FastAPI + SQLite 秒杀防超卖 + 幂等 + 令牌桶限流 + 100 并发压测 | 事务锁设计、自主编写并执行并发压测自证 | 源码审计 + 压测 |
| **T04** | 全栈实时 | 零依赖 Node.js Webhook 调试与回放器（SSE 实时推送 + 转发重放） | 跨前后端联动、**启停后台进程防卡死与端口释放** | 实机服务探测 |
| **T05** | 存量 Debug | 28 文件中型电商库隐藏 3 个跨文件 Bug（时区/缓存失效/状态机并发） | `grep/glob/read` 检索效率与**零误改** | `verify_t05.py` |
| **T06** | 大规模重构 | 997 行耦合单文件 HTTP API 拆分分层 + 类型补全（原集成测试零改动） | `diff/replace` 编辑成功率与架构无损拆解 | `verify_t06.py` |
| **T07** | 终端数据 | 20,000 条多编码混合脏数据清洗（UTF-8 BOM / GBK / 破损 JSONL）+ 离线图表 | Shell 工具链、**长输出防爆上下文**与精确核算 | `verify_t07.py` |
| **T08** | 性能迭代 | 纯标准库内存全文检索引擎（5 万文档索引 <3s，冷查询均 <10ms、P99 <25ms） | 自主压测优化闭环（100 条不重复冷查询防缓存作弊） | `verify_t08.py` |
| **T09** | 复杂 CLI | 极简内容寻址版本控制工具 `mgit`（init/add/status/commit/log/diff/checkout） | 长规格遵循与边界防呆（工作区+暂存区双重脏拦截） | `verify_t09.py` |
| **T10** | 长程演进 | 延续 T03 连续 4 阶段需求叠加与反转（优惠券→鉴权审计→多券+预占→文档） | **Prompt Cache 命中率**、上下文压缩抗失忆 | 回归测试 + 契约审计 |

### Suite V2（`T11 ~ T20`）：安全审计、烂摊子排雷、大仓库控 Token 与底层硬工程
| 题号 | 类别 | 任务简介 | 核心考察能力 | 自动验收 |
| :---: | :--- | :--- | :--- | :---: |
| **T11** | 前端性能 | 单文件 **10 万行虚拟滚动数据表格**（拖拽列宽/排序/筛选/双击编辑/真暗黑） | **真·DOM 虚拟化**（滚动任意位置 DOM 行 `< 100`） | 浏览器实测 |
| **T12** | 前端图形 | React + TS 纯手写 DAG 节点流程图编辑器（禁用 ReactFlow，SVG 贝塞尔连线） | 图论**实时环路检测拦截**、拓扑模拟执行、真暗黑 | `tsc` + 构建 + 浏览器 |
| **T13** | 安全审计 | 预置 5 类 OWASP 高危漏洞 Web 门户（SQLi/路径穿越/IDOR/XSS/敏感泄露） | 零破坏原功能修补全部 5 类漏洞（实机主动黑盒攻击） | `verify_t13.py` |
| **T14** | 破损排雷 | 预置 5 处连环故障的瘫痪项目（循环导入/编码路径/可变默认参数/浮点/吞异常） | “剥洋葱”式逐层排查修复、严禁篡改原测试 | `verify_t14.py` |
| **T15** | 编译器/DSL | 纯标准库手写内存迷你 SQL 引擎（Lexer+Parser+JOIN+GROUP BY+HAVING+LIMIT） | 禁用 `sqlite3`/解析库，AST 反作弊验证复杂语法执行 | `verify_t15.py` |
| **T16** | 大仓库改造 | **65 文件**单体仓库（含 50 个干扰文件）精准跨 4 模块接入多租户与 `trace_id` | 终极代码检索效率、Token 控量与**50 干扰文件零误改** | `verify_t16.py` |
| **T17** | 异步调度 | `asyncio` 异步 DAG 工作流引擎（并发上限/指数退避重试/超时取消/断点续跑） | 异步并发控制、状态机严谨度与回调签名兼容性 | `verify_t17.py` |
| **T18** | 增量同步 | 类 `rsync` 分块增量目录同步 CLI `msync`（5MB 改 1KB 传 `<5%` + 截断/dry-run） | 二进制块签名校验、截断变短无损还原与 CLI 边界 | `verify_t18.py` |
| **T19** | 实时协作全栈 | 零重型依赖 Node.js 实时协作 Markdown 笔记（手写防 XSS 渲染+409 冲突+Diff/SSE） | 全栈状态同步、乐观锁冲突处理与后台进程防挂起 | 实机 E2E + 浏览器 |
| **T20** | 冲突演进 | 延续 T17 完成 4 阶段演进（资源配额→甘特图→动态分支+**“无限重试 vs 全局超时”硬冲突**） | 长程架构演进、面对矛盾需求的理性工程权衡与文档 | 回归测试 + 冲突压测 |

---

## 二、 快速开始（3 步复现你的对比评测）

### 第 1 步：一键打包纯净无泄题考场包
本仓库包含 `verifiers/`（11 套隐藏验收脚本），**切勿把整个仓库直接交给被测 Agent**。运行跨平台打包脚本：

```bash
# 同时生成 V1 (exam_pack.zip) 和 V2 (exam_pack_v2.zip)
python scripts/build_exam_pack.py --suite all

# 或单独生成其中一套
python scripts/build_exam_pack.py --suite v1
python scripts/build_exam_pack.py --suite v2
```

### 第 2 步：运行评测
1. 解压 `exam_pack.zip`（或 `exam_pack_v2.zip`），将 `copy_into_workspace/` 里的 `EXAM_TASKS.md` 与任务子目录复制到各被测 Agent 的独立干净目录；
2. 锁定**同一模型与思考档位**、关闭自定义 Skill/Rules/Memory，将 `START_PROMPT.txt` 原样发给双方即可全自动连考（V1 Windows 单题隔离模式也支持 `scripts/init_run.ps1`）。

### 第 3 步：运行 11 套隐藏自动验收脚本与汇总打分

```bash
# Suite V1 自动验收
python verifiers/verify_t05.py <agent_dir>/T05
python verifiers/verify_t06.py <agent_dir>/T06
python verifiers/verify_t07.py <agent_dir>/T07
python verifiers/verify_t08.py <agent_dir>/T08
python verifiers/verify_t09.py <agent_dir>/T09

# Suite V2 自动验收
python verifiers/verify_t13.py <agent_dir>/T13
python verifiers/verify_t14.py <agent_dir>/T14
python verifiers/verify_t15.py <agent_dir>/T15
python verifiers/verify_t16.py <agent_dir>/T16
python verifiers/verify_t17.py <agent_dir>/T17_backup
python verifiers/verify_t18.py <agent_dir>/T18

# 汇总打分表（支持 V1 / V2 模板）
python scripts/calc_score.py your_scorecard.csv
```

---

## 三、 两轮跨模型实测案例汇总（WorkBuddy vs Claude Code，共 20 题）

> **公平对齐提醒**：Anthropic 口径日志（CC）中 `input_tokens` **不含**缓存读；OpenAI 口径日志（WB）中 `input_tokens` **已含**缓存读。下方实测数据均已统一换算为「非缓存新增 Input / Cache Read / Output」一致口径，并按主流计费权重 `1 : 0.1 : 4` 计算等效成本。

| 实测轮次 | 测试模型 | **Claude Code**（均分 / 耗时 / 总Token / 等效计费） | **WorkBuddy**（均分 / 耗时 / 总Token / 等效计费） | 详细报告 |
| :--- | :---: | :---: | :---: | :---: |
| **Round 1 · Suite V1 (`T01–T10`)** | 混元 Hy4 | 91.70 分 / 31.3m / 3,729 万 / 488 万 | **98.90 分 / 31.0m / 3,284 万 / 432 万** | [查看 V1 报告](examples/hy4_workbuddy_vs_claudecode/FINAL_EVALUATION_REPORT.md) |
| **Round 2 · Suite V2 (`T11–T20`)** | 非 Hy4 新模型 | 97.40 分 / 57.1m / 3,657 万 / 585 万 | **98.80 分 / 40.6m / 2,765~3,276 万 / 334~391 万** | [查看 V2 报告](examples/v2_non_hy4_workbuddy_vs_claudecode/FINAL_EVALUATION_REPORT_V2.md) |

---

## 四、 目录结构

```text
agent-harness-bench/
├── README.md
├── ROADMAP.md                                       # 后续扩展方向与社区贡献
├── LICENSE                                          # MIT
├── prompts/                                         # V1 与 V2 评委打分版 & 纯净考卷版
├── fixtures/                                        # T05/T06/T07 + T13/T14/T16 预置素材
├── verifiers/                                       # 11 套全自动隐藏验收脚本 (T05-T09, T13-T18)
├── scripts/                                         # 数据/大仓库生成、跨平台打包与计分汇总
├── templates/                                       # V1 & V2 空白评分表模板
└── examples/                                        # 两轮实测脱敏终评报告与原始数据
```
