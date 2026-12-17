#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_structure.py — 教案技能结构一致性校验（v1.4，2026-12-17）。

校验十六类：
  1. 版本号单源：唯一真源是 SKILL.md frontmatter；其余版本头由 scripts/inject_version.py 注入，
     不允许有占位符残留或与真源不一致（报文件与行）。
  2. 脚本名单三处一致：check_deps.py 的 WS_SCRIPTS＋SKILL_SCRIPTS、references/04 的脚本表与校验清单、scripts/dist/ 文件。
  3. SKILL.md §5 索引表指向的文件都存在。
  4. 正文与工作区生成物一致：教案生成要求提示词.md 含 00/01/02/06/08/09 正文；教学研究参考.md＝03；
     教学资源取件手册.md＝05。
  5. scripts/dist/ 各副本与源文件逐字节一致（工作区脚本、技能内脚本）；板书脚本的工作区投影与技能内一致。
  6. 技能根两个新脚本（check_research.py、check_lesson.py）存在，且在 04 与 DEPENDENCIES 有登记。
  7. 正文中的「文件 §节号」交叉引用目标存在；跳过 04 变更记录与 README 版本记录。
  8. references/04 §1 配套脚本表与实际脚本文件一一对应（不多列、不漏列）。
  9. 顶部目录与正文标题一一对应。
 10. 字数上限：开读两份合计 ≤40KB，01 ≤30KB、02 ≤26KB、07 ≤25KB、09 ≤16KB。
 11. references/*.md 全部登记在 references/04 §1「文件构成」表。
 12. 技能描述：SKILL.md frontmatter 的 description 1—480 字符（DSH 技能目录每条只显示 500），
     触发锚点齐全、含「不用于」负边界、不夹脚本名或 references/ 路径。
 13. 阅读指路覆盖 references/01—09。
 14. 三档标记（约束类 >= 50 处）。
 15. 文档声明的 check_consistency 项数＝脚本 ITEM_COUNT（防“改了 7 项、文档还写 6 项”）。
 16. 09 检查台账：编号唯一、每号有触发点与落点、机器项点名脚本；引用的号都存在；00 §1 与 SKILL §3.1 引用同一批号、逐 G 的触发位一致。

用法：
  python scripts/check_structure.py [--workspace DIR]
退出码：0＝全绿；1＝有失败项。
"""
import argparse
import importlib.util
import os
import re
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WS = os.environ.get('JIAOAN_WORKSPACE') or 'D:/dsh-workspace/DSH工作台'
# references/ 下按「两位数字-名字.md」自动发现，新增 00、08、09 时无需改脚本。
# 排除 *.local.md（本地私人清单，不入库）与历史版本/（旧档）。
REF_NAME_RE = re.compile(r'^[0-9]{2}-[^/]+\.md$')


def discover_refs():
    d = os.path.join(SKILL_DIR, 'references')
    if not os.path.isdir(d):
        return []
    return [n for n in sorted(os.listdir(d))
            if REF_NAME_RE.match(n) and not n.endswith('.local.md')
            and os.path.isfile(os.path.join(d, n))]


REFS = discover_refs()

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, ok, detail))
    print('  [%s] %s%s' % ('OK' if ok else 'FAIL', name, ('  ' + detail) if detail else ''))


def rd(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def skill_description():
    """读 SKILL.md frontmatter 的 description——模型在技能目录里唯一的触发依据。"""
    text = rd(os.path.join(SKILL_DIR, 'SKILL.md'))
    head = text.split('\n---', 1)[0] if text.startswith('---') else ''
    m = re.search(r'(?m)^description:\s*(.+)$', head)
    return m.group(1).strip() if m else ''


def load_scripts():
    """把 scripts/ 下要复用的脚本模块（check_deps、inject_version）按路径加载。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check_deps  # noqa: E402
    import inject_version  # noqa: E402
    return check_deps, inject_version


def ws_scripts():
    spec = importlib.util.spec_from_file_location('cd', os.path.join(SKILL_DIR, 'scripts', 'check_deps.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.WS_SCRIPTS)


def skill_scripts():
    spec = importlib.util.spec_from_file_location('cd', os.path.join(SKILL_DIR, 'scripts', 'check_deps.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.SKILL_SCRIPTS)


def body(rel):
    lines = rd(os.path.join(SKILL_DIR, rel)).rstrip().split('\n')
    out = []
    for i, ln in enumerate(lines):
        if ln.startswith('> 版本：'):
            continue
        if i == 0 and ln.startswith('# '):
            continue
        out.append(ln)
    while out and out[0] == '':
        out.pop(0)
    return '\n'.join(out)


def cross_files():
    """SKILL + references/ 自动发现的各文件 + README/DEPENDENCIES；键为 00–09 等短名。"""
    d = {'SKILL': 'SKILL.md'}
    for n in REFS:
        d[n[:2]] = 'references/' + n
    d['README'] = 'README.md'
    d['DEPENDENCIES'] = 'DEPENDENCIES.md'
    return d


CROSS_FILES = cross_files()
CROSS_STOPS = {
    '04': r'^## 6\. 变更记录\s*$',
    'README': r'^## 版本记录\s*$',
}
CROSS_RE = re.compile(
    r'(?<![A-Za-z0-9])(SKILL|0[0-9]|README|DEPENDENCIES)\s*§\s*([0-9]+(?:\.[0-9]+)*)')
HEAD_RE = re.compile(r'^#{2,5}\s+(?:需求\s*)?([0-9]+(?:\.[0-9]+)*)(?=[\s.、:：]|$)')
FENCE = chr(96) * 3


def live_lines(text, stop_re=None):
    stop = re.compile(stop_re) if stop_re else None
    off = False
    for no, line in enumerate(text.splitlines(), 1):
        if stop and stop.match(line):
            off = True
        if not off:
            yield no, line


def section_numbers(rel, stop_re=None):
    secs = set()
    for _, line in live_lines(rd(os.path.join(SKILL_DIR, rel)), stop_re):
        m = HEAD_RE.match(line)
        if m:
            secs.add(m.group(1))
    return secs


def cross_references():
    secs = {k: section_numbers(rel, CROSS_STOPS.get(k)) for k, rel in CROSS_FILES.items()}
    bad = []
    for key, rel in CROSS_FILES.items():
        fence = False
        for no, line in live_lines(rd(os.path.join(SKILL_DIR, rel)), CROSS_STOPS.get(key)):
            if line.lstrip().startswith(FENCE):
                fence = not fence
                continue
            if fence:
                continue
            for m in CROSS_RE.finditer(line):
                target, num = m.group(1), m.group(2)
                if target not in secs or num not in secs[target]:
                    bad.append('%s:%d %s §%s' % (rel, no, target, num))
    return bad


TABLE_EXT = ('.py', '.ps1', '.json')


COUNT_NEEDLES = (
    ('SKILL.md', 'check_consistency.py（%d 项）'),
    ('references/00-入口路由.md', '一致性 %d 项'),
    ('references/00-入口路由.md', '契约↔正文 %d 项'),
    ('references/00-入口路由.md', '顺带跑上面 %d 项一致校验'),
    ('references/04-技能维护规范.md', '（L2，写完正文后跑）：%d 项'),
    ('references/04-技能维护规范.md', '另跑 %d 项一致校验'),
    ('scripts/check_lesson.py', 'check_consistency.py 的 %d 项'),
    ('scripts/check_lesson.py', '加跑 %d 项一致校验'),
)


def item_count_declared():
    t = rd(os.path.join(SKILL_DIR, 'scripts', 'check_consistency.py'))
    m = re.search(r'^ITEM_COUNT\s*=\s*(\d+)', t, re.M)
    return int(m.group(1)) if m else 0


def item_count_missing(n):
    return ['%s：缺「%s」' % (rel, needle % n)
            for rel, needle in COUNT_NEEDLES
            if (needle % n) not in rd(os.path.join(SKILL_DIR, rel))]


LEDGER_REL = 'references/09-检查台账.md'
LEDGER_ID_RE = re.compile(r'(?<![A-Za-z0-9])J\d{2,3}(?![0-9])')
LEDGER_HEAD = ['编号', '检查内容', '触发时点', '方式', '落点']


def ledger_table(text=None):
    """读 09 的检查表：返回 [(编号, [5 cells])]；找不到表头返回 None。"""
    if text is None:
        p = os.path.join(SKILL_DIR, LEDGER_REL)
        if not os.path.isfile(p):
            return None
        text = rd(p)
    lines = text.splitlines()
    head = None
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith('|'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if cells == LEDGER_HEAD:
            head = i
            break
    if head is None:
        return None
    rows = []
    for ln in lines[head + 2:]:
        if not ln.lstrip().startswith('|'):
            break
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        rows.append((cells[0] if cells else '', cells))
    return rows


def ledger_ids(text=None):
    return [ident for ident, _ in (ledger_table(text) or [])]


def ledger_problems(text=None):
    """检查 09 表：编号唯一、每号有检查内容、G1—G8 触发点、合法方式、落点；机器项落点点名脚本。"""
    rows = ledger_table(text)
    if rows is None:
        return ['找不到 09 检查台账表头（编号｜检查内容｜触发时点｜方式｜落点）']
    if not rows:
        return ['台账没有检查行']
    problems = []
    seen = set()
    gates = ('G1', 'G2', 'G3', 'G4', 'G5', 'G6', 'G7', 'G8')
    for ident, cells in rows:
        if len(cells) != 5:
            problems.append('%s：列数不是 5（%d 列）' % (ident or '?', len(cells)))
            continue
        ident, content, trigger, method, landing = cells
        if not re.fullmatch(r'J\d{2,3}', ident):
            problems.append('编号不符 Jnn：%s' % ident)
        if ident in seen:
            problems.append('编号重复：%s' % ident)
        seen.add(ident)
        if not content or content in ('—', '-'):
            problems.append('%s：检查内容空' % ident)
        gs = [g for g in re.findall(r'G\d+', trigger)]
        if not gs:
            problems.append('%s：触发时点没有 G1—G8' % ident)
        badg = [g for g in gs if g not in gates]
        if badg:
            problems.append('%s：触发点超出 G1—G8：%s' % (ident, '、'.join(badg)))
        method = method.replace(' ', '')
        if method not in ('机器', '人读', '机器＋人读'):
            problems.append('%s：方式须为 机器／人读／机器＋人读，实际 %s' % (ident, method))
        if not landing or landing in ('—', '-', '待定') or len(landing) < 4:
            problems.append('%s：落点空或太短' % ident)
        if '机器' in method and not re.search(r'(check_contract|check_consistency|check_lesson|check_research|build_docx|render_docx_check)', landing):
            problems.append('%s：机器项落点没有点名脚本项' % ident)
        if '人读' in method and '回执' not in landing and '交付回复' not in landing:
            problems.append('%s：人读项落点没有写回执／交付回复' % ident)
    return problems


GATE_NAMES = ['G1', 'G2', 'G3', 'G4', 'G5', 'G6', 'G7', 'G8']


def ledger_gate_sets(text=None):
    """由 09 的触发时点列得到 G1—G8 每一闸的检查号集合。"""
    out = {g: set() for g in GATE_NAMES}
    for ident, cells in ledger_table(text) or []:
        if len(cells) != 5:
            continue
        for g in re.findall(r'G[1-8]', cells[2]):
            out[g].add(ident)
    return out


def flow_gate_sets(section_text):
    """从 00 §1 或 SKILL §3.1 的八步表行，取每步引用的 J 号。"""
    out = {g: set() for g in GATE_NAMES}
    for line in section_text.splitlines():
        m = re.match(r'\|\s*([1-8])\s*\|', line)
        if not m:
            continue
        out['G' + m.group(1)].update(LEDGER_ID_RE.findall(line))
    return out


def _gate_section(rel, start, end):
    t = rd(os.path.join(SKILL_DIR, rel))
    try:
        return t[t.index(start):t.index(end, t.index(start) + len(start))]
    except ValueError:
        return None


def ledger_gate_problems(route_section=None, skill_section=None):
    """逐 G 比对：09 的触发位必须等于 00 §1 与 SKILL §3.1 每步的检查号集合。"""
    gm = ledger_gate_sets()
    if not any(gm.values()):
        return ['读不到 09 的触发点']
    bad = []
    for g in GATE_NAMES:
        if not gm[g]:
            bad.append('09 没有检查挂在 %s' % g)
    specs = [('references/00-入口路由.md', '## 1. ', '## 2. ', route_section),
             ('SKILL.md', '### 3.1 ', '### 3.2 ', skill_section)]
    for rel, start, end, given in specs:
        sec = given if given is not None else _gate_section(rel, start, end)
        if sec is None:
            bad.append('%s：找不到 %s 段' % (rel, start.strip()))
            continue
        fm = flow_gate_sets(sec)
        for g in GATE_NAMES:
            if fm[g] != gm[g]:
                extra = sorted(fm[g] - gm[g])
                missing = sorted(gm[g] - fm[g])
                bad.append('%s %s 与 09 不一致（多：%s；少：%s）' % (
                    rel, g, '、'.join(extra) or '无', '、'.join(missing) or '无'))
    return bad


def ledger_reference_problems():
    """检查 09 被引用与同步：文档里出现的 J 号必须在台账；00 §1 和 SKILL §3.1 都要引用整批号。"""
    ids = set(ledger_ids())
    if not ids:
        return ['读不到 09 检查台账的编号']
    bad = []
    for key, rel in CROSS_FILES.items():
        p = os.path.join(SKILL_DIR, rel)
        if not os.path.isfile(p):
            continue
        for no, line in live_lines(rd(p), CROSS_STOPS.get(key)):
            for m in LEDGER_ID_RE.finditer(line):
                if m.group(0) not in ids:
                    bad.append('%s:%d 引用了不存在的 %s' % (rel, no, m.group(0)))
    specs = [
        ('SKILL.md', '### 3.1 ', '\n### 3.2 '),
        ('references/00-入口路由.md', '## 1. ', '\n## 2. '),
    ]
    for rel, start, end in specs:
        t = rd(os.path.join(SKILL_DIR, rel))
        try:
            sec = t[t.index(start):t.index(end, t.index(start) + len(start))]
        except ValueError:
            bad.append('%s：找不到 %s 段' % (rel, start.strip()))
            continue
        cited = set(LEDGER_ID_RE.findall(sec))
        missing = sorted(ids - cited)
        if missing:
            bad.append('%s 的 %s 段少引用：%s' % (rel, start.strip(), '、'.join(missing[:8])))
    return bad


def script_rows():
    """解析 04 §1 配套脚本表：返回 [(位置, 脚本名)]，只收脚本格里的文件名。"""
    t = rd(os.path.join(SKILL_DIR, 'references', '04-技能维护规范.md'))
    rows = []
    for line in t.splitlines():
        if not line.startswith('|'):
            continue
        cells = [c.strip().strip('`') for c in line.strip().strip('|').split('|')]
        if len(cells) != 3:
            continue
        pos, name = cells[0], cells[1]
        if not name.endswith(TABLE_EXT) or '/' in name or ' ' in name:
            continue
        rows.append((pos, name))
    return rows


def table_targets(ws):
    """把脚本表的「位置＋脚本名」解析成实际路径。"""
    out = {}
    for pos, name in script_rows():
        if '技能根' in pos:
            base = os.path.join(SKILL_DIR, 'scripts')
            if 'tests' in pos:
                base = os.path.join(base, 'tests')
            out[name] = os.path.join(base, name)
        else:
            out[name] = os.path.join(ws, pos, name)
    return out



def doc_table_names():
    """04 §1「文件构成」表里列出的 references/*.md 文件名。"""
    t = rd(os.path.join(SKILL_DIR, 'references', '04-技能维护规范.md'))
    if '\n## 1. 文件构成' not in t:
        return []
    seg = t.split('\n## 1. 文件构成', 1)[1].split('\n### 权威源', 1)[0]
    out = []
    for ln in seg.split('\n'):
        if not ln.startswith('| references/'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if len(cells) >= 2 and cells[1].endswith('.md'):
            out.append(cells[1])
    return out


READ_BUDGET = 40 * 1024
# DSH 技能目录里每条描述最多显示 500 字符（截到 497 再加 ...），这里留 17 字余量。
DESC_MAX = 480
# 开读＝技能一启动就要读完的两份（SKILL＋00）；01/02 是写正文、交稿时才按节查的工具书，不计开读。
READ_PATH = ['SKILL.md', 'references/00-入口路由.md']
# 工具书单份上限，防止它们悄悄变胖。
FILE_CAP = {'references/01-教案生成要求.md': 30 * 1024,
            'references/02-教学设计细则.md': 26 * 1024,
            'references/07-备课调研.md': 25 * 1024,
            'references/09-检查台账.md': 16 * 1024}
TOC_MARK = '**目录**：'


def headings(rel):
    """返回正文里二级标题（不含围栏代码块内的行），按出现顺序。"""
    out, fence = [], False
    for ln in rd(rel).split('\n'):
        if ln.strip().startswith(FENCE):
            fence = not fence
            continue
        if not fence and ln.startswith('## '):
            text = ln[3:].strip()
            if text != '目录':
                out.append(text)
    return out


def toc_entries(rel):
    """解析顶部目录，返回标题列表；支持一行式与「## 目录 + 列表」两种写法。没有返回 None。"""
    lines = rd(rel).split('\n')[:20]
    for ln in lines:
        if ln.startswith(TOC_MARK):
            return [m.group(1) for m in re.finditer(r'\[([^\]]+)\]\(#[^)]*\)', ln)]
    in_toc = False
    out = []
    for ln in lines:
        s = ln.strip()
        if s == '## 目录':
            in_toc = True
            continue
        if in_toc:
            if not s:
                continue
            m = re.match(r'^- \[([^\]]+)\]\(#[^)]*\)$', s)
            if m:
                out.append(m.group(1))
                continue
            break
    return out or None


def read_bytes(rel):
    p = os.path.join(SKILL_DIR, rel)
    return os.path.getsize(p) if os.path.isfile(p) else -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workspace', default=DEFAULT_WS)
    a = ap.parse_args()
    ws = a.workspace

    print('== 1. 版本号单源 ==')
    _, iv = load_scripts()
    bad, total, ver = iv.check()
    det = '共 %d 处版本头，真源 v%s' % (total, ver or '?')
    if bad:
        det += '；' + '；'.join('%s:%d %s' % b for b in bad[:3])
    check('版本号全部等于 frontmatter 且无占位符残留', (not bad) and total > 0, det)

    print('== 2. 脚本名单三处一致 ==')
    scripts = ws_scripts()
    own = skill_scripts()
    t04 = rd(os.path.join(SKILL_DIR, 'references', '04-技能维护规范.md'))
    check('04 正文列出全部工作区脚本', all(os.path.basename(k) in t04 for k in scripts))
    check('04 正文列出全部技能内脚本', all(s in t04 for s in own))
    dist = os.path.join(SKILL_DIR, 'scripts', 'dist')
    dist_files = set(os.listdir(dist)) if os.path.isdir(dist) else set()
    want = {k.replace('/', '__') for k in scripts} | set(own)
    check('scripts/dist 与「工作区脚本＋技能内脚本」一一对应', dist_files == want,
          'dist=%d want=%d' % (len(dist_files), len(want)))

    print('== 3. SKILL 索引目标存在 ==')
    sk = rd(os.path.join(SKILL_DIR, 'SKILL.md'))
    targets = set(re.findall(r'references/[0-9]{2}-[^\s|）]+\.md', sk)) | set(re.findall(r'DEPENDENCIES\.md', sk))
    missing = [t for t in targets if not os.path.exists(os.path.join(SKILL_DIR, t))]
    check('SKILL 索引目标都存在', not missing, ','.join(missing))

    print('== 4. 正文与工作区生成物一致 ==')
    prompt_p = os.path.join(ws, '教学/教学提示词/md文件/教案生成要求提示词.md')
    ref_p = os.path.join(ws, '教学/教学提示词/md文件/教学研究参考.md')
    idx_p = os.path.join(ws, '教学/网络资源/教学资源取件手册.md')
    if os.path.isfile(prompt_p):
        pt = rd(prompt_p)
        check('提示词含 00/01/02/06/08/09 正文',
              all(body('references/' + r) in pt for r in ['00-入口路由.md', '01-教案生成要求.md', '02-教学设计细则.md', '06-课件修改与排版.md', '08-备课调研.md', '09-检查台账.md']))
    else:
        check('提示词生成物存在', False, prompt_p)
    check('教学研究参考.md＝03',
          os.path.isfile(ref_p) and rd(ref_p).rstrip() == rd(os.path.join(SKILL_DIR, 'references/03-教学研究参考.md')).rstrip())
    check('教学资源取件手册.md＝05',
          os.path.isfile(idx_p) and rd(idx_p).rstrip() == rd(os.path.join(SKILL_DIR, 'references/05-教学资源网站.md')).rstrip())
    ref07 = os.path.join(SKILL_DIR, 'references', '07-备课调研.md')
    rub07 = rd(ref07) if os.path.isfile(ref07) else ''
    check('07 内嵌资源评分表（rubric.yaml 渲染）',
          all(m in rub07 for m in ['BEGIN:GATE', 'END:GATE', 'BEGIN:KINDS', 'END:KINDS']))

    print('== 5. dist 副本与源文件逐字节一致 ==')
    for rel in scripts:
        src = os.path.join(ws, rel)
        dst = os.path.join(dist, rel.replace('/', '__'))
        if not os.path.isfile(src):
            check('工作区脚本存在 ' + rel, False, '缺失')
            continue
        if not os.path.isfile(dst):
            check('dist 副本存在 ' + rel, False, '缺失')
            continue
        check('dist 一致 ' + os.path.basename(rel), rd(src) == rd(dst))
    for s in own:
        src = os.path.join(SKILL_DIR, 'scripts', s)
        dst = os.path.join(dist, s)
        if not os.path.isfile(src):
            check('技能内脚本存在 ' + s, False, '缺失')
        elif not os.path.isfile(dst):
            check('dist 副本存在 ' + s, False, '缺失')
        else:
            check('dist 一致（技能内） ' + s, rd(src) == rd(dst))
    proj = os.path.join(ws, '工具与方案/教程与脚本/build_board_png.py')
    mine = os.path.join(SKILL_DIR, 'scripts', 'build_board_png.py')
    check('build_board_png.py 工作区投影与技能内一致',
          os.path.isfile(proj) and os.path.isfile(mine) and rd(proj) == rd(mine),
          '工作区那份须是技能内副本的逐字投影')

    print('== 6. 技能新脚本存在与登记 ==')
    tdep = rd(os.path.join(SKILL_DIR, 'DEPENDENCIES.md'))
    for s in ['check_research.py', 'check_lesson.py']:
        check('scripts/%s 存在' % s, os.path.isfile(os.path.join(SKILL_DIR, 'scripts', s)))
        check('%s 已在 04/DEPENDENCIES 登记' % s, s in t04 and s in tdep)

    print('== 7. 交叉引用目标存在 ==')
    miss = cross_references()
    check('正文「文件 §节号」引用均存在', not miss, '; '.join(miss))

    print('== 8. 04 §1 脚本表与实际文件一一对应 ==')
    listed = table_targets(ws)
    live = {os.path.basename(k): os.path.join(ws, k) for k in scripts}
    live.update({s: os.path.join(SKILL_DIR, 'scripts', s) for s in own})
    # 技能内脚本自动发现：scripts/*.py 全算（dist、tests、vendor 子目录不算）
    sdir = os.path.join(SKILL_DIR, 'scripts')
    for n in sorted(os.listdir(sdir)):
        if n.endswith('.py') and os.path.isfile(os.path.join(sdir, n)):
            live[n] = os.path.join(sdir, n)
    rt = os.path.join(SKILL_DIR, 'scripts', 'tests', 'run_tests.py')
    if os.path.isfile(rt):
        live['run_tests.py'] = rt
    ghost = sorted(n for n, p in listed.items() if not os.path.isfile(p))
    check('脚本表每行都指向真实文件', not ghost, '; '.join(ghost))
    unlisted = sorted(n for n in live if n not in listed)
    check('每个实际脚本都在脚本表里', not unlisted, '; '.join(unlisted))

    print('== 9. 顶部目录与正文标题一一对应 ==')
    for rel in ['references/01-教案生成要求.md', 'references/02-教学设计细则.md',
                'references/04-技能维护规范.md', 'references/06-课件修改与排版.md']:
        toc = toc_entries(rel)
        if toc is None:
            check('有顶部目录 ' + os.path.basename(rel), False, '缺「**目录**：」行')
            continue
        hs = headings(rel)
        check('目录与标题一致 ' + os.path.basename(rel), toc == hs,
              '目录 %d 条 / 标题 %d 条' % (len(toc), len(hs)))

    print('== 10. 字数上限（开读两份 <= 40KB；01 <= 30KB、02 <= 26KB、07 <= 25KB、09 <= 16KB）==')
    total = 0
    detail = []
    for rel in READ_PATH:
        n = read_bytes(rel)
        if n < 0:
            check('开读文件存在 ' + rel, False, '缺失')
            continue
        total += n
        detail.append('%s=%dB' % (os.path.basename(rel), n))
    check('开读路径合计 <= 40KB', 0 < total <= READ_BUDGET, '; '.join(detail) + ' 合计=%dB' % total)
    for rel, cap in sorted(FILE_CAP.items()):
        n = read_bytes(rel)
        check('单份上限 %dKB %s' % (cap // 1024, os.path.basename(rel)), 0 < n <= cap,
              '当前 %dB' % n)

    print('== 11. 04 §1 文件构成表覆盖 references/*.md ==')
    listed_docs = doc_table_names()
    miss_docs = sorted(n for n in REFS if n not in listed_docs)
    check('references/*.md 全部登记在 04 §1', not miss_docs, '; '.join(miss_docs))

    print('== 12. 技能描述：长度、触发锚点、负边界（DSH 目录每条只显示 500 字符）==')
    desc = skill_description()
    anchors = ['备', '重写', '改', '审校', '挑错', '加页', '详案', '逐字稿', '不用于']
    missing_anchor = [a for a in anchors if a not in desc]
    miss_txt = ('缺：' + '、'.join(missing_anchor)) if missing_anchor else ''
    check('描述 1—%d 字符' % DESC_MAX, 0 < len(desc) <= DESC_MAX, '当前 %d 字符' % len(desc))
    check('触发锚点齐全', not missing_anchor, miss_txt)
    check('负边界「不用于」在描述内', '不用于' in desc)
    check('描述不夹脚本名或 references/ 路径', ('.py' not in desc) and ('references/' not in desc))

    print('== 13. 阅读指路覆盖 01—09 ==')
    t00 = rd(os.path.join(SKILL_DIR, 'references', '00-入口路由.md'))
    m03 = re.search(r'^### 0\.3 [^\n]*\n', t00, re.M)
    sec03 = t00[m03.end():].split('\n## 1.', 1)[0] if m03 else ''
    miss_tab = [k for k in ['01', '02', '03', '04', '05', '06', '07', '08', '09'] if (k + ' §') not in sec03 and (k + '（') not in sec03 and k not in sec03]
    check('01—09 都在阅读指路里', not miss_tab, '缺：' + ','.join(miss_tab))

    print('== 14. 三档标记（约束类 >= 50 处）==')
    tiers = 0
    for rel in ['SKILL.md', 'references/01-教案生成要求.md', 'references/02-教学设计细则.md']:
        txt = rd(os.path.join(SKILL_DIR, rel))
        tiers += txt.count('档位：【')
        for tag in ['【硬】', '【默认】', '【示例】']:
            tiers += txt.count(tag)
    check('三档标记 >= 50 处', tiers >= 50, '当前 %d 处' % tiers)

    print('== 15. 文档声明的校验项数一致 ==')
    n = item_count_declared()
    miss_count = ['check_consistency.py 未找到 ITEM_COUNT'] if not n else item_count_missing(n)
    check('文档声明的 check_consistency 项数＝ITEM_COUNT(%d)' % n,
          bool(n) and not miss_count, '；'.join(miss_count[:3]))

    print('== 16. 检查台账 09 ==')
    lp = ledger_problems()
    check('台账编号唯一、每号有触发点和落点、机器项点名脚本', not lp, '；'.join(lp[:4]))
    lr = ledger_reference_problems()
    check('台账引用号都存在；00 §1 与 SKILL §3.1 引用同一批号', not lr, '；'.join(lr[:4]))
    lg = ledger_gate_problems()
    check('逐 G 对照：09 触发点＝00 §1＝SKILL §3.1', not lg, '；'.join(lg[:4]))

    bad = [n for n, ok, _ in RESULTS if not ok]
    print('')
    print('结果：%d 项，失败 %d 项' % (len(RESULTS), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
