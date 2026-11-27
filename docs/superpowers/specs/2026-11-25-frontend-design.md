# Lumiere 内容引擎 · 前端设计文档

**日期**：2026-11-25
**状态**：已确认，待实施
**作者**：与用户共同讨论确认

---

## 0. Builder Check 决策记录

经独立 builder 审阅 + 产品负责人确认，关键决策如下：

- **K1（resume 长请求）**：选 A 同步等待。fetch 超时设 180s 覆盖最长图片生成（60-90s）。不动后端。
- **K2（approve 期间切换）**：允许。mutation pending 时前端乐观切到 LoadingWorkspace，用户可切到别的任务，请求回来后自动更新对应任务状态。
- **K3（状态分组）**：四组——待选题 / 待审稿 / 进行中 / 已完成。进行中 = topic_selected/review_approved/review_rejected/visuals_extracted。
- **K4（重写次数）**：不设上限。前端用 localStorage 的 review_count 自行累计展示「第 N 版」。
- **K5（失效任务清理）**：自动清理。启动时拉 /state 失败的任务直接从 localStorage 删掉。
- **K6（图片 URL）**：mock 返回 https://placehold.co/... 真实可访问 URL，前端直接 `<img src>` 即可。

**状态机重要修正**（来自 builder check S7）：
`/state` 拉到的 status 只有四种有意义：topics_generated / draft_generated / completed / 空(失效)。其他中间态（topic_selected/review_approved/review_rejected/visuals_extracted）是节点瞬态，前端不会从 /state 观察到——它们只在前端 mutation pending 时作为本地乐观态出现。LoadingWorkspace 由 mutation pending 驱动，不由后端 status 驱动。

**interrupt_info 类型修正**（来自 S2）：用 discriminated union 而非裸 dict。

---

## 1. 意图与动机

后端工作流（选题 → 写作 → 审稿 → 视觉要点 → 图片生成 → 完成）已用 LangGraph + FastAPI 跑通，通过 `start` / `state` / `resume` 三个 HTTP 接口暴露。目前只能用 curl 调用，对内容编辑不友好。

需要一套 React 前端，让内容编辑通过图形界面完成整个工作流：发起任务、选选题、审稿（含驳回重写）、查看最终图文成品。同一个团队、同一份账号、一个界面。

**为什么现在做**：后端已验证通过（glm-5.2 文本生成 + 豆包 Seedream 图片生成均已接入），需要把工具交付到使用者手里。

---

## 2. 目标 / 非目标 / 反目标

### 目标
- 内容编辑能用图形界面跑完整流程：发起 → 选选题 → 审稿 → 看成品
- 能同时管理多个并行任务（左侧列表 + 右侧详情）
- 美妆/小红书调性视觉风格
- 审稿支持「驳回 + 修改意见」循环重写
- 成品区展示 markdown 文章 + 生成的图片
- React 技术栈，结构清晰可扩展

### 非目标（明确不做）
- 不做用户登录/权限系统（同团队、同一份账号）
- 不做微信公众号平台（只做小红书）
- 不做数据看板/统计
- 不做任务历史轨迹回溯（只看当前状态和最终成品，不看「改了 3 版」）
- 不做草稿的手动编辑（草稿只能驳回让 LLM 重写）
- 不做老板视角/作品库（用户明确不需要）

### 反目标（做了就算失败）
- 界面复杂到编辑用不起来（违背「干活工具」定位）
- 流程卡顿、状态错乱（中断态处理失败是硬伤）
- 视觉风格不像美妆内容工具（看着像企业内部 OA）

---

## 3. 约束

- **后端接口固定**：3 个接口、3 个 action，不改后端逻辑（仅补 CORS）
- **后端当前用 MemorySaver**：重启即丢，前端要容忍「重启后任务列表为空」
- **图片生成约 10-30 秒**：approve 后要等待，需要 loading 态
- **LLM 调用可能 30-60 秒**：start 和 reject 重写都要等
- **图片当前可能用 mock**（ark 账户欠费时）：前端要能正常展示占位符图

---

## 4. 方案选择

### 考虑过的方案

**A. 三栏布局（左侧任务列表 + 右侧主工作区）** ← 采用
- 左侧固定任务列表，按状态分组（待选题/待审稿/已完成）
- 右侧按任务状态切换内容（选题器/审稿器/成品查看器）
- 优点：多任务并行清晰、状态一目了然、扩展容易
- 缺点：左侧占空间，窄屏不友好（但这是桌面工具，可接受）

**B. 单栏流程流（一次一个任务，向导式）**
- 一次只显示一个任务的当前步骤，做完一个再开下一个
- 优点：极简、专注
- 缺点：不能并行多任务，与需求冲突——放弃

**C. 看板拖拽（Kanban 风格）**
- 列分「待选题/待审稿/已完成」，卡片在列间拖动
- 优点：视觉化流程
- 缺点：卡片本身不是工作区，点开还要弹层，操作层级深；状态由后端驱动，拖拽是假的——放弃

**D. 时间轴（按任务时间线展开）**
- 所有任务按时间排列，每个任务展开看步骤
- 优点：有历史感
- 缺点：多任务时纵向很长，当前态不突出——放弃

### 最终选择：方案 A

三栏布局最契合「多任务并行 + 各自独立状态」的核心需求。

---

## 5. 技术栈

| 项 | 选择 | 理由 |
|---|---|---|
| 框架 | React 18 | 用户指定 |
| 构建 | Vite 5 | 快、零配置、React 官方推荐 |
| 路由 | React Router 6（可选） | 任务详情可走 URL，MVP 可省 |
| HTTP | 原生 fetch + 轻封装 | 不引入 axios，3 个接口没必要 |
| Markdown 渲染 | react-markdown | 草稿和成品都要渲染 md |
| 样式 | Tailwind CSS 3 | 快速、原子化、和美妆调性契合 |
| 状态管理 | React Context + useReducer | 任务列表 + 当前任务足够，不上 Redux |
| 数据轮询 | react-query (TanStack Query) | 管理任务状态轮询、loading/error 态 |
| 图标 | lucide-react | 轻量、现代 |
| 类型 | TypeScript | 接口类型清晰、避免低级错误 |

**不引入**：Redux（过度工程）、axios（没必要）、UI 组件库（Tailwind 手写够用，组件库会带风格污染）。

---

## 6. 后端配套改动

### 6.1 CORS 配置（必须）

`backend/app/main.py` 加 CORS 中间件，允许 `http://localhost:5173`（Vite 默认端口）：

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 6.2 任务列表接口（用 localStorage 过渡）

当前后端只有 start/state/resume，没有「列出所有 thread」。

- **MVP 阶段**：前端用 localStorage 存 thread_id 列表 + 每个任务的状态摘要。刷新页面从 localStorage 恢复，调 `/state/{thread_id}` 拉最新状态。
- **TODO（切 PostgreSQL 后）**：后端加 `/workflow/list` 接口，从 checkpointer 表里查所有 thread。前端改为调这个接口。

**过渡方案局限**：换设备/换浏览器看不到之前的任务；后端重启后 state 全丢（MemorySaver），前端列表会显示但点进去拿不到数据——要做容错（显示「任务已失效」）。

---

## 7. 界面详细设计

### 7.1 整体布局

```
┌─────────────────────────────────────────────────────────────┐
│  Lumiere 内容引擎                              [+ 新建任务]  │  顶栏 56px
├──────────────┬──────────────────────────────────────────────┤
│              │                                              │
│  任务列表     │              主工作区                        │
│  240px       │              flex-1                          │
│              │                                              │
│  按状态分组: │   按当前任务状态切换:                         │
│  待选题 (n)  │   - topics_generated → TopicSelector         │
│  待审稿 (n)  │   - draft_generated  → DraftReviewer         │
│  已完成 (n)  │   - completed        → ResultViewer          │
│              │   - 其他中间态 → LoadingWorkspace            │
│              │                                              │
└──────────────┴──────────────────────────────────────────────┘
```

### 7.2 任务列表项

每个任务卡片显示：
- 选题方向（topic_direction，前 20 字 + …）
- 状态标签（彩色小圆点 + 文字）
- 创建时间（相对时间：「3 分钟前」）
- 当前任务高亮（左边框粉色 + 浅粉背景）

### 7.3 主工作区三种状态

#### 状态 1：选题（topics_generated）

- 顶部：任务标题（topic_direction）
- 中间：5 个选题单选项（radio 风格，选中粉色高亮）
- 底部：[确认选题] 按钮 → 调 `resume` with `action=select_topic, data=选中文字`
- 确认后 loading → 切换到草稿态

#### 状态 2：审稿（draft_generated）

- 顶部：选题 + 「草稿第 N 版」（N = review_feedback 重新生成的次数 + 1）
- 左侧 70%：markdown 渲染的草稿
- 右侧 30%：
  - 修改意见输入框（textarea）
  - [驳回重写] 按钮 → 调 `resume` with `action=reject, data=修改意见`
  - [通过，生成图片] 按钮 → 调 `resume` with `action=approve`
- 两个按钮点击后都进入 loading（LLM 重写或图片生成需 10-60 秒）

#### 状态 3：成品（completed）

- 顶部：选题 + [复制文案] [下载图片] 工具按钮
- 左侧 40%：图片网格（5 张竖图缩略图，点击放大）
- 右侧 60%：markdown 文章渲染

### 7.4 新建任务弹窗

- 选题方向输入框（必填，placeholder：「如：秋冬敏感肌保湿精华」）
- 目标受众下拉（默认 skincare，可选 makeup / haircare 等）
- [开始] 按钮 → 调 `start`，成功后关闭弹窗、新任务进入列表、自动选中

### 7.5 Loading 和错误态

- **LLM 调用中**：按钮变 loading spinner，主工作区显示骨架屏
- **图片生成中**（approve 后）：显示「正在生成图片…」+ 进度提示
- **接口失败**：toast 提示错误信息，可重试
- **任务失效**（后端重启后 state 丢失）：列表项灰显，点击显示「任务已失效，请删除」

---

## 8. 视觉风格

### 配色

| 用途 | 色值 | 说明 |
|---|---|---|
| 主色 | `#FF6B8A` | 柔粉，按钮/选中/品牌色 |
| 主色浅 | `#FFE4EC` | 选中态背景 |
| 背景 | `#FFF8F5` | 暖白，主背景 |
| 卡片 | `#FFFFFF` | 纯白，任务卡片/工作区 |
| 文字主 | `#3D3D3D` | 深灰 |
| 文字次 | `#9B9B9B` | 浅灰，时间/次要信息 |
| 成功 | `#A8B89A` | 莫兰迪绿，已完成标签 |
| 警告 | `#E8A87C` | 暖橙，待审稿标签 |
| 待处理 | `#7BA7D9` | 雾蓝，待选题标签 |
| 边框 | `#F0E6E8` | 淡粉灰 |

### 排版

- 字体：系统字体栈（-apple-system / PingFang SC / Microsoft YaHei）
- 标题：18-20px / 600
- 正文：14px / 400
- 圆角：卡片 12px / 按钮 8px / 标签 4px
- 阴影：`0 2px 8px rgba(0,0,0,0.04)` 柔和

### 小红书调性体现

- 充足留白
- 圆角柔和
- 粉色点缀但不泛滥（主色只在关键交互）
- 图片卡片有圆角 + 轻阴影（像小红书瀑布流卡片）

---

## 9. 项目结构

```
frontend/
├── index.html
├── package.json
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
├── tsconfig.json
├── .env.development                # VITE_API_BASE=http://localhost:8000
├── src/
│   ├── main.tsx                    # 入口 + React Query Provider
│   ├── App.tsx                     # 顶层布局（顶栏 + 侧栏 + 主区）
│   ├── index.css                   # Tailwind 指令 + 全局样式
│   ├── api/
│   │   ├── client.ts               # fetch 封装（baseURL、错误处理）
│   │   └── workflow.ts             # startWorkflow / getTaskState / resumeWorkflow
│   ├── store/
│   │   ├── TaskContext.tsx         # 任务列表 state + actions
│   │   └── useTaskList.ts          # localStorage 持久化 hook
│   ├── hooks/
│   │   ├── useTaskPolling.ts       # 任务状态轮询
│   │   └── useWorkflowMutation.ts  # start/resume 的 mutation 封装
│   ├── components/
│   │   ├── Header.tsx              # 顶栏 + 新建任务按钮
│   │   ├── Sidebar.tsx             # 左侧任务列表
│   │   ├── TaskListItem.tsx        # 单个任务卡片
│   │   ├── NewTaskModal.tsx        # 新建任务弹窗
│   │   ├── workspaces/
│   │   │   ├── TopicSelector.tsx   # 选题界面
│   │   │   ├── DraftReviewer.tsx   # 审稿界面
│   │   │   ├── ResultViewer.tsx    # 成品展示
│   │   │   └── LoadingWorkspace.tsx # 中间态/loading 占位
│   │   ├── MarkdownView.tsx        # markdown 渲染组件
│   │   └── ImageGallery.tsx        # 图片网格 + 点击放大
│   ├── types/
│   │   └── workflow.ts             # 接口/状态类型定义
│   └── utils/
│       ├── time.ts                 # 相对时间格式化
│       └── constants.ts            # 状态映射、配色常量
```

---

## 10. 数据流

```
用户操作
   │
   ▼
React Query mutation (调 api/workflow.ts)
   │
   ▼
fetch → http://localhost:8000/api/v1/workflow/{start,state,resume}
   │
   ▼
后端返回新状态
   │
   ▼
更新 TaskContext（任务列表 state）
   │
   ▼
同时写入 localStorage（持久化 thread_id 列表）
   │
   ▼
主工作区根据新状态切换组件
```

### 任务列表持久化（localStorage 过渡）

```typescript
interface StoredTask {
  thread_id: string;
  topic_direction: string;
  status: string;            // 最后已知状态
  created_at: number;        // 创建时间戳
  review_count: number;      // 审稿次数
}
```

前端启动时：从 localStorage 读 `lumiere_tasks` → 对每个 thread_id 调 `/state` 拉最新状态 → 更新列表（拉失败的标记为「失效」）。

---

## 11. 状态映射

后端 status → 前端工作区组件：

| 后端 status | 前端组件 | 说明 |
|---|---|---|
| `topics_generated` | TopicSelector | 等待选题 |
| `topic_selected` | LoadingWorkspace | LLM 写作中 |
| `draft_generated` | DraftReviewer | 等待审稿 |
| `review_approved` | LoadingWorkspace | 图片生成中 |
| `review_rejected` | LoadingWorkspace | LLM 重写中 |
| `visuals_extracted` | LoadingWorkspace | 视觉要点已提炼 |
| `completed` | ResultViewer | 展示成品 |
| （未知/空） | LoadingWorkspace | 容错 loading |

---

## 12. 扩展位（未来）

- 切 PostgreSQL 后：后端加 `/workflow/list`，前端 `useTaskList` 改为调接口
- 加公众号平台：ResultViewer 加 Tab 切换小红书/公众号版
- 加用户系统：在顶栏加登录态，TaskContext 按 user 隔离
- 加图片编辑：ResultViewer 的 ImageGallery 加点击编辑入口
- 换图片模型：前端无感知（image provider 是后端切换）

---

## 13. 实施顺序

1. 脚手架：Vite + React + TS + Tailwind 初始化
2. 后端补 CORS
3. API 封装 + 类型定义
4. TaskContext + localStorage 持久化
5. 顶栏 + 侧栏 + 任务列表
6. NewTaskModal（调 start）
7. TopicSelector（调 resume select_topic）
8. DraftReviewer（调 resume approve/reject）
9. ResultViewer（展示成品）
10. Loading/error 态打磨
11. 视觉细节（配色、圆角、留白）
12. 端到端联调

---

## 附录 A：后端接口契约（前端依赖的）

### POST /api/v1/workflow/start
请求：`{ topic_direction: string, target_audience?: string }`
响应：`{ thread_id, status, generated_topics: string[], message, interrupt_info }`

### GET /api/v1/workflow/state/{thread_id}
响应：`{ values: AgentState, next: string[], interrupt_info }`

### POST /api/v1/workflow/resume/{thread_id}
请求：`{ action: "select_topic"|"approve"|"reject", data?: string }`
响应：`{ thread_id, status, message, next_nodes, is_completed, result?, interrupt_info }`

其中 `result` 仅在 `is_completed=true` 时返回：
`{ article_content: string, visual_points: string[], image_urls: string[] }`

---

## 附录 B：AgentState 关键字段

```typescript
interface AgentState {
  topic_direction: string;
  target_audience: string;
  generated_topics: string[];
  selected_topic: string;
  article_content: string;       // markdown
  review_feedback: string;
  visual_points: string[];
  image_urls: string[];
  status: string;
}
```
