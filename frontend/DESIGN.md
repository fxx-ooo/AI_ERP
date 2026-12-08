# Design System: 制造企业 ERP 业务工作台

**Slug / Project ID:** ai-erp-console
**Mode:** Operate（业务人员完成查询 / 溯源 / 写操作任务，不用于说服或展示）
**Kind:** software
**Stack:** Vue 3 + Vite + Pinia + VueRouter + Axios + Element Plus（`docs/04` R-38 已确认）
**Skin:** `azure-minimal` 浅蓝极简（技能 `ui-design-studio` 派生皮肤，已通过 WCAG 校验）
**Source of truth:** `frontend/DESIGN.md` + `src/styles/tokens.css`
**Last updated:** 2026-12-08

> 本文件是视觉真值。新增页面先读本文件。颜色一律「描述性名称 + 精确 hex + 功能角色」。
> 价格与字段名以 `docs/08` v1.2 为准，**界面展示名一律业务化，不暴露接口编号、路径、字段英文与内部裁决号**。

## 1. Visual Theme & Atmosphere

气质是 **Calm / Minimal / Light Blue**：浅蓝灰画布、白纸面板、淡蓝细线、柔和 8px 圆角、几乎不可见的投影。它是给采购、计划、仓管、生产主管每天查单据、看台账、核数字的系统——安静、克制、可扫读，像一张摊开的浅蓝表格，不是仪表盘皮肤，更不是轧钢厂调度台。

刻意避开三类收敛：近黑底 + 荧光强调、暖米色衬线大标题、等大圆角卡片阵 + 重投影。层级靠 1px 淡线与底色差建立。单一强调色为柔和蓝 `#3477A0`；橙与红只作为状态色出现在「写操作 / 警告 / 失败」这类真正需要警惕的地方，不承担导航或装饰。

**唯一记忆点**：每条回答以「业务回执」形态呈现——左侧一道蓝色立线、右上角记录编号、底部是结构化结果表。它把「AI 说的话」变成「可追查的一张单据」，对应全链路审计与来源溯源两条硬要求。其余界面保持安静。

**文案红线**：界面文案只说业务。禁止出现 `M01`~`M12` 模块编号、`/api/v1` 路径、`trace_id`、`perm_code`、`scope_*`、`payload`、`schema`、`Mock`、`SSE`、`U-xx / T-xx / R-xx / §x` 内部裁决号。字段名在数据层保持契约原样，展示层用 `DataTable` 的 `FIELD_LABELS` 与各视图的 `*Label()` 映射成中文。

## 2. Color Palette & Roles

| Descriptive name | Hex | Functional role | Why |
|---|---|---|---|
| Canvas Blue 画布蓝 | `#EAF1F6` | 页面最底层 | 带蓝相的浅灰，比纯白更耐看，长时间看表格不刺眼 |
| Surface Mist 纸面白 | `#F7FAFC` | 侧栏、表头、面板头 | 极浅蓝白，抬起点状层次而不靠阴影 |
| Raised White 浮层白 | `#FFFFFF` | 内容面板、单元格、弹窗 | 数据区从画布上浮起，靠边界而非投影 |
| Accent Blue 强调蓝 | `#3477A0` | 主行动、焦点环、选中态、回执立线 | 白字对比 4.89:1，对画布 4.29:1，柔和却达标 |
| Accent Soft 浅蓝底 | `#DCEAF4` | 悬停、选中行、用户气泡底 | 交互态用同色相浅底，不引入第二强调色 |
| Rule Blue 淡蓝线 | `#DCE8F0` | 分隔线、表格横线、输入框描边 | 明确但不抢内容 |
| Deep Slate 深墨蓝 | `#14263A` | 正文、标题 | 对纸面 14.64:1，密集小字仍清晰；不是 `#0B0B0B` 假黑 |
| Quiet Blue 静蓝 | `#41566B` | 次要说明 | 对纸面 7.24:1 |
| Muted Blue 弱蓝 | `#65798C` | 时间戳、弱化文字 | 对纸面 4.29:1，高于 3:1 红线 |
| Verified Green 核验绿 | `#2E7D32` | 成功 / 已执行 | 只表示状态 |
| Warning Amber 提示橙 | `#B26A00` | 写操作、警告 | 只用于需要再确认一次的地方 |
| Stop Red 止步红 | `#A83B33` | 失败 / 拒绝 / 越权 | 只表示状态 |

**Dark mode:** 一期不支持，`color-scheme: light` 固定。浅蓝皮肤为白班办公场景设计；暗色适配需单独做对比度实测，不做半成品。

## 3. Typography Rules

- **Heading:** `"PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif`，字重 600，字阶 16 / 19 / 25 / 31px，字距 `-0.01em`。
- **Body:** 同族 16px 起，行高 1.55，正文行长 < 80ch；`text-wrap: pretty` 防孤字。
- **Numbers / data:** `ui-monospace, "SFMono-Regular", Consolas, monospace` + `font-variant-numeric: tabular-nums`。金额按 `docs/08 §7.2` 以字符串渲染，不做浮点运算；日期用 `Intl.DateTimeFormat('zh-CN')`。
- **Rationale:** 中文界面不引入在线字体，避免厂内离线环境加载失败。等宽数字承载单据号，是把「数字要能被核对」变成排版事实。

## 4. Component Stylings（三层 Token 约束）

- **Token 架构：** Primitive（唯一色值层）→ Semantic（`bg.*` / `fg.*` / `accent.*` / `status.*`）→ Component（`btn.*` / `panel.*` / `input.*`）。组件代码只准引用 Semantic / Component 层；出现裸色值视为违规。
- **Buttons:** 6px 圆角，主按钮强调蓝实底、次按钮白底淡蓝描边、幽灵按钮浅蓝悬停；写操作用橙色描边而非实底；危险按钮必须二次确认；禁用态保留位置。最小命中区 44×44px，`:focus-visible` 用 2px 蓝色外环 + 2px 偏移，hover 仅颜色与极浅投影变化，不位移。
- **Cards / Containers:** 8px 圆角、白底、1px 淡蓝描边、`0 1px 2px rgba(20,38,58,.04)` 微投影；容器嵌套最多两层。
- **Inputs / Forms:** 白底、1px 描边、6px 圆角；聚焦时加 3px 浅蓝光晕；`<label>` 永远可见，`autocomplete` / `type` / `inputmode` 明确；错误贴在字段下方。
- **States:** 加载文案以 `…` 结尾并有 `aria-live="polite"`；空态写清「未查询到符合条件的记录」；错误态按 `docs/08 §2.5` 的 `code` 给安全文案 + 可折叠记录编号，不暴露堆栈。
- **Icons:** 内联 SVG 线性图标，装饰性图标 `aria-hidden="true"`，纯图标按钮必须有 `aria-label`。不用 emoji 当图标。

## 5. Layout Principles

- **Grid:** 侧栏固定 232px（1024 以下收窄为图标条）+ 内容区 `minmax(0, 1fr)`；内容区左右 32px（≤820 时 16px），最大宽度 1440px；表格自然列宽，不硬塞等宽卡。
- **Whitespace:** 间距刻度 4 / 8 / 16 / 24 / 32px；一屏一主题，页面标题置顶。
- **Alignment:** 全部左对齐，数字列右对齐——台账里数字必须能按位列竖着核。
- **Breakpoints:** 1240 / 1024 / 960 / 820 / 768 / 390 / 320。960px 起单栏，用 `!important` 覆盖视图内联 `grid-template-columns`，防止中文标题竖排；窄屏表格单元格 `nowrap`，交给横向滚动容器。
- **Motion:** 仅首次入场一次（opacity + translateY 6px，240ms）；hover 微反馈；`prefers-reduced-motion: reduce` 时全部归零；无滚动淡入、无滚动劫持。
- **Depth:** 极浅投影只用于面板、气泡、回执、弹窗；靠 1px 线与底色差建立主要层级。

## Appendix — Design Tokens

CSS 见 `src/styles/tokens.css`（Primitive / Semantic / Component 三层 + 兼容别名），DTCG 见 `src/styles/tokens.json`，皮肤源数据见技能 `ui-design-studio/assets/themes.json` 的 `azure-minimal`。

## Change Log

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-08 | 初始设计系统（Operate / ledger 方向） | 一期前端 T11 从零起步，先定视觉真值再写页面 | agent |
| 2026-12-08 | 换肤为 `azure-minimal` 浅蓝极简 | 用户要求极简风 + 浅蓝基调，移除工业台账深色侧栏与安全橙主视觉；同时全量业务化界面文案 | agent |
