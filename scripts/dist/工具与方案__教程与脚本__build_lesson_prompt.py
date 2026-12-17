#!/usr/bin/env python3
# 从技能 references 的 01/02 拼装工作区可复制提示词（唯一生成物，勿手工改）。
# 版本：v2.8（2026-12-17）  用法：python build_lesson_prompt.py
# v2.5：提示词正文在 01/02/06 之前并入 references/00-入口路由.md（先定入口再走主干）。
# v2.7：纳入 references/08-备课调研.md（新授课/复习课新调研；07留在技能内给练习课旧流程）。
# v2.8：纳入 references/09-检查台账.md（G1—G8 唯一检查出处；不并入 07/04）。
# 技能版本号从 SKILL.md frontmatter 自动读取，禁止在本脚本内写死。
import os, re, sys
NL = chr(10)
HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.abspath(os.path.join(HERE, '..', '..'))
DEFAULT_SKILL = 'D:/dsh-workspace/skill-repos/g9-physics'


def usage():
    print('用法：python build_lesson_prompt.py [--skill-dir <技能仓库>]')
    print('技能仓库按 --skill-dir、环境变量 JIAOAN_SKILL_DIR、运行入口（目录联接/软链）、默认路径依次回退。')


def resolve_skill(argv):
    cands = []
    if '--skill-dir' in argv:
        i = argv.index('--skill-dir')
        if i + 1 >= len(argv):
            raise SystemExit('错误：--skill-dir 缺少取值')
        cands.append(argv[i + 1])
    env = os.environ.get('JIAOAN_SKILL_DIR')
    if env:
        cands.append(env)
    cands.append(os.path.expanduser('~/.dsh/skills/generate-9th-grade-physics-lesson-plan'))
    cands.append(DEFAULT_SKILL)
    for d in cands:
        if os.path.isfile(os.path.join(d, 'SKILL.md')) and os.path.isdir(os.path.join(d, 'references')):
            return d
    raise SystemExit('找不到技能仓库（需含 SKILL.md 与 references/）：用 --skill-dir 或 JIAOAN_SKILL_DIR 指定')


if '-h' in sys.argv[1:] or '--help' in sys.argv[1:]:
    usage()
    raise SystemExit(0)

SKILL = resolve_skill(sys.argv[1:])
OUT = os.path.join(WS, '教学/教学提示词/md文件/教案生成要求提示词.md')
OUT_REF = os.path.join(WS, '教学/教学提示词/md文件/教学研究参考.md')
OUT_IDX = os.path.join(WS, '教学/网络资源/教学资源取件手册.md')
def rd(p): return open(p, encoding="utf-8").read().rstrip()
def skill_version():
    m = re.search(r"^version:\s*([0-9][^\s]*)\s*$", rd(os.path.join(SKILL, "SKILL.md")), re.M)
    return m.group(1) if m else "unknown"
def copy_verbatim(rel, out):
    data = rd(os.path.join(SKILL, rel)) + NL
    open(out, 'w', encoding='utf-8', newline='\n').write(data)
    return out

def body(rel):
    lines = rd(os.path.join(SKILL, rel)).split(NL)
    out = []
    for i, ln in enumerate(lines):
        if ln.startswith("> 版本："):
            continue
        if i == 0 and ln.startswith("# "):
            continue
        out.append(ln)
    while out and out[0] == "":
        out.pop(0)
    return NL.join(out)
ver = skill_version()
head = [
    "# 教案生成要求提示词（通用版·九年级任意课时）",
    "",
    "> 用途：作为后续生成任意九年级物理课时教案的可复用提示词。",
    "> 版本：v" + ver + "（本文件由 build_lesson_prompt.py 自动生成，请勿手工修改）",
    "> 源文件：技能 references/00-入口路由.md ＋ 09-检查台账.md ＋ 01-教案生成要求.md ＋ 08-备课调研.md ＋ 02-教学设计细则.md ＋ 06-课件修改与排版.md",
    "> 状态：与本文件冲突时，以技能 SKILL.md 与 references 为准。",
    "",
]
body_txt = ("## 入口路由（先看这里）" + NL + NL + body("references/00-入口路由.md") + NL + NL
             + "## 检查台账（G1—G8；唯一检查出处）" + NL + NL
             + body("references/09-检查台账.md") + NL + NL
             + body("references/01-教案生成要求.md") + NL + NL
             + "## 备课调研（新授课／复习课）" + NL + NL
             + body("references/08-备课调研.md") + NL + NL
             + body("references/02-教学设计细则.md") + NL + NL
             + "## 附录：课件修改与排版要求" + NL + NL
             + body("references/06-课件修改与排版.md"))
open(OUT, "w", encoding="utf-8", newline="\n").write(NL.join(head) + NL + body_txt + NL)
print("OK", OUT, os.path.getsize(OUT), "skill v" + ver)
for rel, out in [("references/03-教学研究参考.md", OUT_REF),
                 ("references/05-教学资源网站.md", OUT_IDX)]:
    copy_verbatim(rel, out)
    print("OK", out, os.path.getsize(out))
