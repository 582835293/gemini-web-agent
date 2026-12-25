# AI Studio & Google Flow 全分类模型速查表

> 本文档收录全部模型直达 `model-id`（含 `New`、`Paid` 与弃用预警，**2026-12-25** 实测核对 AI Studio Playground、Build 与 Gemini Web）。日常主力模型（`gemini-4-neon` / `gemini-helium` / `gemini-nano-banana-3` / `gemini-omni-1.2-flash` / `lyria-4` / `gemini-3.8-flash-tts` / `gemini-transcribe-1` / `deep-research-preview-04-2026`）已内置于主 `SKILL.md`。

## 1. AI Studio 全分类路由表

所有模型均可通过 `https://aistudio.google.com/prompts/new_chat?model=<model-id>` 直达（音乐/配音会自动跳转对应工作台）。除明确标注 **`Paid`** 的模型外，未选 API Key（`key_off`）时可在网页端查看/调用；部分模型（如 `Nano Banana 3`、`Lyria 4`）实测网页端带 `key_off`，但 API 计费侧无免费层。

| 分类 | 模型显示名 | 直达 `model-id` | 核心用途 / 特点与实测状态 |
| :--- | :--- | :--- | :--- |
| **Gemini（推理/校验）** | `Gemini Neon` | `gemini-4-neon` | 旗舰深度推理（\$3/\$15，未标 `Paid`，输出 `1048576`；Build 默认模型，Web 端为深度分析主力） |
| | `Gemini Helium` *(New)* | `gemini-helium` | **极速高能默认主力**（2026-12-18 上线，\$1.50/\$7.50，`key_off` 可用；Thinking 支持 `Minimal/Low/Medium/High/Extra High`；接替 `Hydrogen`，输出省 40%+、速度最高翻倍，Web 端已原地替换原 `Hydrogen` 槽位） |
| | `Gemini Hydrogen` | `gemini-4-hydrogen` | 上一代高速模型（Playground/Build 仍保留作备选，常规任务推荐直接切 `Helium`） |
| | `Gemini Carbon` *(Paid)* | `gemini-4-carbon` | 标记 `Paid`（\$4/\$20），最强长周期工程/科研模型（Web 端为 Ultra 专属锁） |
| | `Gemini 4 Argon` *(已弃用)* | — | **2026-12-15 官方弃用并从 Playground/Build 移除**（API 自动路由至 `Carbon`；CLI 中 `argon` 别名现已重定向至非 Paid `gemini-4-neon`） |
| | `Gemini 3.8 Flash` | `gemini-3.8-flash` | 强推理 Flash（`gemini-flash-latest` 指向此模型） |
| | `Gemini Decision 2` *(New)* | `gemini-decision-2` | 多模态校准 Yes/No/评分决策（2026-12-15，输入 \$0.10/1M，输出免费；直跳页未见 `key_off`，可能走独立 Decisions 工作台或需 Key） |
| | `Gemini Decision 1` | `gemini-decision-1` | 上一代快速校验与 Rubric 评分模型 |
| | `Gemini 3.5 Flash Lite` / `3.1 Flash Lite` / `3.1 Pro Preview` / `3.6 Flash` / `3 Flash Preview` | `gemini-3.5-flash-lite` 等 | 常规轻量或上一代多模态推理（含 `gemini-pro-latest`、`gemini-flash-lite-latest` 别名） |
| | `Gemini Robotics-ER 2` / `Streaming` | `gemini-robotics-er-2-preview` | 空间与视频时序具身推理 |
| **Images（生图改图）** | `Nano Banana 3` | `gemini-nano-banana-3` | **最新默认生图主力**（2026-12-08，`key_off` 可用；**原生 RGBA 透明通道**、图层分解、物体分割、最高 8K、高稳定局部编辑；API 无免费层 \$0.0336/1K） |
| | `Nano Banana 2.1` | `gemini-nano-banana-2.1` | 保留备选（低光阴影偏自然，支持多轮一致改图与 Search 接地） |
| | `Nano Banana Pro` / `2` / `2 Lite` / `Nano Banana` | `gemini-3-pro-image` / `gemini-3.1-flash-image` / `gemini-3.1-flash-lite-image` / `gemini-2.5-flash-image` | 高画质或轻量批量出图 |
| **Video（视频生成）** | `Gemini Omni 1.2 Flash` | `gemini-omni-1.2-flash` | 文/图/视频生成最高 15s 带原生音频视频（`omni1.1` 已移除并自动路由至 `1.2`） |
| | `Genie 4` *(Paid)* | `genie-4` | 标记 `Paid`，实时交互 3D 世界模型（2026-11-19） |
| **Music（音乐创作）** | `Lyria 4` *(New)* | `lyria-4` | **最新默认作曲主力**（`/new_music` 已默认直跳，`key_off` 可用；48 kHz 立体声、45s~5min、支持乐器音频参考与分段/分轨迭代编辑，人声幻觉显著降低；API 无免费层 \$0.10/首） |
| | `Lyria 3.5` | `lyria-3.5` | 保留备选（独特支持**图片输入**生曲，~3min 44.1 kHz） |
| | `Lyria 3 Pro Preview` / `Clip Preview` | `lyria-3-pro-preview` / `lyria-3-clip-preview` | 复杂曲式编排 / 短音乐片段 |
| **Audio（语音/转写）** | `Gemini 3.8 Flash TTS` / `3.8 Flash Lite TTS` | `gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts` | 旗舰配音（Voice Design 捏音色、双人剧本、情绪标签，WAV 导出；API 有免费层） |
| | `Gemini Transcribe 1` | `gemini-transcribe-1` | **最新默认长音频转写**（2026-12-10，最长 8 小时、词级时间戳、说话人分离、\$1.25/\$7.50） |
| | `Gemini 3.5 Transcribe` | `gemini-3.5-transcribe` | 上一代静态长音频结构化转写 |
| | `Gemini 3.1 Flash TTS` / `2.5 Pro/Flash TTS` *(即将停用)* | `gemini-3.1-flash-tts-preview` 等 | 页面已提示 **2027 年 1 月停用警告**，请统一迁移至 `3.8 Flash TTS` |
| **Live（实时互动）** | `Gemini Live 1` *(New)* / `Live Duplex 1` *(New)* | `gemini-live-1` / `gemini-live-duplex-1` | 2026-12-16 新版低延迟实时对话 / 全双工音视频互动 |
| | `Gemini 4 Live` *(Paid)* / `4 Live Translate` | `gemini-4-live` / `gemini-4-live-translate` | `4 Live` 标 `Paid`；`Live Translate` 支持 70+ 语言同声传译 |
| | `Gemini Transcribe Live 1` / `3.5 Transcribe Live` / `3.8 Live` / `3.1 Flash Live` | `gemini-transcribe-live-1` 等 | 实时流式字幕转写与低延迟语音对话 |
| **Agents（智能体）** | `Deep Research Preview` / `Max` | `deep-research-preview-04-2026` / `deep-research-max-preview-04-2026` | 异步长程搜索调研与深度综合报告（Google Search + URL context） |
| | `Antigravity Agent Preview` *(Paid)* | `antigravity-preview-09-2026` | 标记 `Paid` 远端托管代理 |
| **Gemma（开放权重）** | `Gemma 4 31B IT` / `26B A4B IT` | `gemma-4-31b-it` / `gemma-4-26b-a4b-it` | 开放权重长上下文与 MoE 推理对比测试 |

## 2. AI Studio Build (`aistudio.google.com/apps`) & Gemini Web (`gemini.google.com/app`)

- **Build 模式**：`DEFAULT` / `PLAN` / `MAX`；聊天模型：`Gemini Neon (default)`、`Gemini Helium` *(New)*、`Gemini Hydrogen`、`Gemini Carbon` *(Paid)*、`Gemini 3.5 Flash Lite`、`Gemini Flash Latest`、`Gemini Flash-Lite Latest`（`Argon` 已移除）。
- **Gemini Web 下拉槽位**：`自动`（`8c46e95b1a07cecc`）、**`Helium`**（`56fdd199312815e2`，日常帮助，原 `Hydrogen` 槽位）、**`Neon`**（`e6fa609c3fa255c0`，更深入的分析）、`Carbon`（Ultra 专属锁），另含 `思考等级` 子菜单。

## 3. Google Flow (`flow.google.com`) 模型与点数规则

- **图片**：首页已主推 **`Nano Banana 3`**（支持图层与 SVG 编辑；CLI 默认别名 `nano` 指向 `Nano Banana 3`，`nano2.1` 保留 `Nano Banana 2.1`）。不同账号套餐的点数消耗可能不同（免费账号每日通常含基础点数，Pro 含月点数池），生成前请在 Flow 项目面板核对实时点数显示。
- **视频**：`Omni 1.2 Flash` / `Veo 3.1 - Lite`（`Omni 1.1` / `Veo Fast/Quality` 已于 12 月停用）。
- **省点数注意**：Flow 默认生成数量经常是 `x2`，生图与生视频前**务必先改为 `x1`**！

## 4. 选型速记（2026-12 基准）

- **要最强推理/复杂架构/难 Bug**：选 **`Gemini Neon`**（`gemini-4-neon`，非 Paid 最强）；
- **要最快最省 Token/日常研发/子代理并发**：选 **`Gemini Helium`**（`gemini-helium`，全面替代 `Hydrogen`）；
- **要透明底 PNG/UI 素材/精准局部改图**：选 **`Nano Banana 3`**（`gemini-nano-banana-3`）；
- **要 48 kHz 高保真音乐/分轨编辑**：选 **`Lyria 4`**（`lyria-4`）；要图片参考生曲才退回 **`Lyria 3.5`**；
- **要长音频转写**：选 **`Gemini Transcribe 1`**（`gemini-transcribe-1`）。
