# dsh-grade9-physics-lesson-plan-skill

> 版本：v9.9.2

九年级物理教案生成 Skill，基于希沃白板 `.enbx` 或类似课件生成/修改教案。本仓库是技能文件的**权威源**（`SKILL.md` + `references/01–09` + 本说明）；运行入口 `~/.dsh/skills/generate-9th-grade-physics-lesson-plan` 在 Windows 下是指向本仓库本地克隆的目录联接（Linux/WSL 为软链）。

## 功能特点

- 只出详案/逐字稿（1 份 Markdown 工作稿＋1 份 Word 上课稿），默认每课时 40 分钟。
- 备课调研必做（新授课、复习课按 08）：先看实际课件、教材教参、课标、本班学情和作业，先查本地存档；围绕七个方向只找本课真正没底的疑问，一线教学文字材料优先、只用免费内容。结果只留轻量文字证据，并入课程安排，随安排一次确认；取消份数目标、逐份打分、固定七维度摘要和独立摘要。练习课、讲评课仍沿用 07 的旧流程。
- 板书成品化：左板＝主干、右板＝演算与错例（可空），共 1—2 块、每块 ≤8 行、每行 ≤14 字；md 用 board 围栏（`## 左板`／`## 右板`），docx 插入渲染好的板书图。
- 教学目标按核心素养四维度、学生视角、可测可评；重难点就地写；过渡语服务真实逻辑关系。
- 可对 .enbx 副本加原生页（答案点击出现），原件逐字节不动；可修订已有教案。
- 课程安排表（新授课、复习课的新版带 lesson_type）除原有的环节、目标、板书等，还必须有：调研证据、重难点明细（含突破与过关检查）、四维评价证据、新教师五类补丁（可为空）、每段目的和环节用页。旧安排没有 lesson_type 的仍按旧版兼容。
- 外部校验：scripts/check_research.py 只判练习课旧调研；scripts/check_lesson.py 判教案成品 9 失败项（板书规格、内嵌图、版本块、板书旁批、文件名、用时求和、md/docx 时间戳等，v9 生成 docx 时自动调用，失败或调不到会返回非零）；scripts/check_structure.py 判结构一致、交叉引用与 09 台账；回归自检 scripts/tests/run_tests.py。
- 依赖自举：换机器先跑 scripts/check_deps.py。

详细口径以 SKILL.md 与 references/01–09 为准：内容见 01，教学设计细则见 02，文献见 03，维护见 04，资源取件见 05，课件修改见 06，练习课旧调研见 07，新授课／复习课调研见 08，唯一教案检查台账见 09（J01—J48，G1—G8）。

## 使用方法

1. 克隆到 `D:/dsh-workspace/skill-repos/g9-physics`，再用整理技能的 `scripts/skill_link.py link` 把 `~/.dsh/skills/generate-9th-grade-physics-lesson-plan` 建成指向它的目录联接（Windows；Linux/WSL 为软链；不要再放项目级副本，项目级会抢优先级）。
2. 向 Agent 提供 `.enbx` 课件路径或说明课时信息。
3. Agent 加载 `SKILL.md`（入口），按其索引按需读取 `references/`，默认输出详案 Word + Markdown。

## 目录结构

```text
.
├── SKILL.md                    # 入口：触发 / 确认 / 流程 / 硬约束 / 索引
├── references/
│   ├── 01-教案生成要求.md       # 教学内容主体（角色、交付形式、教案结构、需求 1–9、备课调研）
│   ├── 02-教学设计细则.md       # 教学设计、板书规格、标注体系、语言与反思的唯一出处
│   ├── 03-教学研究参考.md       # 文献清单（一句话观点＋链接）
│   ├── 04-技能维护规范.md       # 文件构成、命名、同步、版本、脚本、变更记录
│   ├── 05-教学资源网站.md       # 教学资源取件手册（0–9 章，站点唯一权威）
│   ├── 06-课件修改与排版.md     # 课件（.enbx）修改与排版的执行口径
│   ├── 07-备课调研.md          # 练习课／讲评课沿用的旧调研流程（份数、打分、摘要）
│   ├── 08-备课调研.md          # 新授课、复习课调研（七方向、轻量证据、并入安排一次确认）
│   └── 09-检查台账.md          # 唯一教案检查台账（编号、触发 G1—G8、方式、落点；J01—J48）
├── DEPENDENCIES.md             # 依赖清单与自举说明
├── scripts/                    # check_deps/check_structure/check_research/check_lesson + tests/ 负样本 + dist/ 分发副本
└── README.md                   # 本说明
```

## 维护

- 只改本仓库；改前先打 tag（pre-v<版本>-<批次>）当备份，改后跑：
  - `python ~/.dsh/skills/auto-organize-work-files/scripts/skill_link.py verify`
  - `python ~/.dsh/skills/auto-organize-work-files/scripts/sync_checklist.py --apply`
  - `python scripts/check_structure.py`
  - `python scripts/tests/run_tests.py`
  - 重新生成工作区生成物：`python "D:/dsh-workspace/DSH工作台/工具与方案/教程与脚本/build_lesson_prompt.py"`
  - 课件修改脚本在 `工具与方案/教程与脚本/`（build_enbx_native_pages.py、enbx_verify2.ps1、enbx_shot_ocr.py、expected_pages.json、extract_video_frames.py）
  - 依赖自检与分发同步：`python scripts/check_deps.py --workspace "D:/dsh-workspace/DSH工作台" --sync-dist`
- 详细流程见 `references/04-技能维护规范.md`；与整理技能的分工见其中的第 5 节。

## 版本记录

完整变更记录见仓库根 CHANGELOG.md（04 §6 只留指针）。高层里程碑：

- v9.9.1：审查小修——新写主流程／入口 C 的适用范围、练习／讲评 J49 条件行、J17 触发点改 G4／G6／G7、J32 逐页状态写严、check_structure 加逐 G 对照与人读回执落点校验；

- v9.9.0：检查清单转检查台账（09，J01—J48）；主流程改 8 步、G1—G8 闸门；build_docx 内嵌 check_lesson 失败返回非零；01/02 去重，09 成唯一检查出处；check_structure 增台账校验；工作区提示词纳入 09。

- v9.6.2：开工确认收窄为“档案默认不逐项问，只补缺的 1～2 项”；删除“精简档”，只保留标准/完整，全部仍出详案 md＋docx；profile 去掉 ask_each_time。

- v9.6.1：三轮审查修复 12 项——07 调研命令改对、两处旧编号 08→07、00 触发表补 07 §3／§4、CHANGELOG 56KB 改 40KB、04 版本处数与 03 描述同步、check_structure 第 4 项纳入 00 比对；工作区评价维度文件归档、联动清单 A4 路径改「教学/网络资源」。

- v9.6.0：精简批 1—3——07 资源评价维度并入调研，合成 07-备课调研.md（08 号停用、全仓 08→07）；03 压成文献清单（分时段学情移入 02 §7）；06 九步与 01 需求 7/8 改指针；新增 00 §0.3 阶段触发表与 SKILL 开工自检；约束条目加【硬／默认／示例】三档；check_structure 增至 14 类。

- v8.18.1：第二批收尾——v9 改为显式参数并新增 --help/--dry-run，check_deps 支持 JIAOAN_WORKSPACE/WSL_WINDOWS_ROOT/DSH_HOME 与 PowerShell 自动查找，05 标题去重，03 练习课命名统一，02/01/SKILL 课时长度与 Markdown-only 例外写清，07 补板书关键维，04 补 lint/selftest 命令与 plan --update 口径，README/04 补 check_lesson 9 失败项。

- v8.18.0：结构审计修复——check_lesson 要求板书 1—2 块并核对内嵌图与真实旁批，check_research 兼容日期/全角竖线/来源类型并在 教学/网络资源/ 递归查来源，check_structure 新增正文交叉引用检查，check_deps 安装后复检，run_tests 扩为 35 条；文档同步离线素材包与格式口径。

- v8.17.0：17.1 六轮改稿复盘——引用与结论三问、学生预设两条、提问三检、术语时机、同课时多版本、修订三查留档、改前通用性检查，并给 check_lesson 加用时求和与 md/docx 时间戳校验。

- v8.16.0：取件手册新增 §0 省事通道（教师之家／希沃课件库／湖南智慧教育平台等登录免费下载），剔除死站与纯付费墙站，学科网补 0 储值免费池。

- v8.15.0：图片裁切放大改用 Pillow 命令行（不再依赖 media MCP 工具）；DEPENDENCIES §1 补记 Pillow 的课件截图用途。

- v8.14.0：修复备课调研溯源误判（章节目录名含空格必被截断）、存量摘要迁移缺步骤、「声明目的地」口径与失效交叉引用；新增通用加页脚本 enbx_add_pages.py（支持中间插页，字号 <28 磅与内容 >540px 判 FAIL）。
- v8.13.0：修 6 遍审查发现的缺陷——check_lesson.py 改按「## 板N」计板书行数（不再把一围栏两块合起来误判）、两个校验脚本输出带项号、练习课命名与校验正则统一、07 补关键维 0 分的等级兜底，并同步各文件版本与口径。

- v8.12.0：采纳《网络资源参考价值评价维度》（新增 references/07）——可用性门槛＋分类型有效性打分（甲/乙/丙），中断改按有效数（甲＋乙）；check_research.py 增「逐份判定」块与有效数校验。

- v8.11.0：check_research.py 增第 7 失败项——摘要「可用」数不得超过实际正文达标文件数，某类可用不足时须已出《人工取件清单》；正文达标底线机械化；05 删去实测不可用的 3 个站。

- v8.10.0：references/05 重写为 9 章《教学资源取件手册》；备课调研改为取件手册驱动并加 check_research.py；新增 check_lesson.py（板书规格，v9 生成时自动调用）与负样本自检。

- v8.7.0：备课调研七维度与分课时安排表、视频抽帧；docx 生成信息块与待查/过渡样式；新增 DEPENDENCIES.md 与 scripts/。
- v8.5.0：课件修改与排版纳入技能（references/06）。
- v8.4.0：教学目标对齐课标（四维度、条件/标准、单元定位、评价证据）。
- v8.1.0–v8.3.0：板书成品化、重难点精简、反重复红线、先声明后落地、权威源独立仓库＋软链。
- v8.0.0：备课调研、.enbx 动画还原、板书卡、标注体系、05 资源网站。
