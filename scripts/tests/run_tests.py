#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_tests.py — check_research.py / check_lesson.py 负样本自检壳（v8.14.0，纯标准库）。

用法：
  python scripts/tests/run_tests.py [--workspace DIR]

check_research 用 8 份故意违规摘要（覆盖失败项 1-5、7、8）＋2 份合格摘要
（常规；某类全丙但已出《人工取件清单》）；
check_lesson 用 14 份故意违规 md/docx（覆盖失败项 1-9，含图位缺说明／表格 7 行／表格 6 行挤爆 8 行／单元格 9 字／孤立 |）＋2 份合格样本；
check_contract 用 1 份合格契约＋2 份违规契约（删环节、课时超范围）＋3 份板书 style_source 契约；
check_consistency 用 1 份合格契约＋md 配对＋2 份违规配对（用时差 1 分钟、漏甲级来源）＋1 份版式来源配对（md 有／md 无）。
check_structure 用 3 条断言：ITEM_COUNT 可读、当前文档声明一致、拿 n+1 能抓出不一致。
build_board_png 用 12 条断言（缩进保真／板头去括号／1:2:1 布局／单块虚线／缩进动像素／{框|…} 解析／图位算 3 行／表格能渲染／表格按自身行数计数／{框|…} 不被当成表格／行首 + 打生成标记／带 + 的图与不带 + 的不同）。
docx 样本用技能内 scripts/build_docx.py 现场生成再拆改，不手搓 OOXML。
extract_enbx 用自造小 enbx 验证逐页状态：初显 / 第1次点击（含同时）/ 第2次点击，及图片。
退出码：0=全部符合预期；1=有样本未被判失败或正样本被误判。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

# Windows 控制台可能是 GBK，测试名里的 ⑪ 等字符会触发 UnicodeEncodeError。
# 只放宽输出错误处理，不改测试判定。
if os.name == "nt":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(errors="backslashreplace")
            except Exception:
                pass

BT = chr(96)
NL = chr(10)
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(os.path.dirname(HERE))
CHECK_RESEARCH = os.path.join(SKILL_DIR, 'scripts', 'check_research.py')
CHECK_LESSON = os.path.join(SKILL_DIR, 'scripts', 'check_lesson.py')
SKILL_MD = os.path.join(SKILL_DIR, 'SKILL.md')
FAILS = []

# 合格样本的正文：非空白字符数远高于 400，且含内容标记，用于通过「非空壳」的机械线。
BODY = (NL.join([
    '## 教学过程',
    '教师：请看课件第3页，先判断电压表应该并联还是串联接入电路。',
    '学生：并联在被测用电器两端，电流从正接线柱流入、负接线柱流出。',
    '电压表读数：先看量程，再看分度值，0～3 V 分度值 0.1 V，0～15 V 分度值 0.5 V。',
    '实验结论：只有一个用电器的电路中，用电器两端电压等于电源两端电压。',
    '板书：一、电压；二、电压表；三、使用规则。',
]) + NL) * 6

NAMES = {
    '教案': ['16.9测试节-教案-%d-21世纪教育网-2026-10-11.md' % i for i in (1, 2, 3)],
    '课件': ['16.9测试节-课件-%d-21世纪教育网-2026-10-11.md' % i for i in (1, 2, 3)],
    '练习': ['16.9测试节-练习-%d-2026-10-11.md' % i for i in (1, 2, 3)],
    '导学案': ['16.9测试节-学案-%d-2026-10-11.md' % i for i in (1, 2)],
    '板书参考': ['16.9测试节-板书-%d-2026-10-11.md' % i for i in (1, 2)],
}
SRC = {'教案': '官方', '课件': '精品', '练习': '官方', '导学案': '官方', '板书参考': '精品'}


def expect(tag, want, cmd, must_fail=None, must_warn=None, must_contain=None):
    child_env = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', env=child_env)
    got = 0 if p.returncode == 0 else 1
    ok = got == want
    extra = ''
    if ok and must_fail is not None:
        needle = '[FAIL] 第%d项' % must_fail
        if needle not in p.stdout:
            ok = False
            extra = '（未看到 %s）' % needle
    if ok and must_warn is not None:
        needle = '[WARN] 第%d项' % must_warn
        if needle not in p.stdout:
            ok = False
            extra = '（未看到 %s）' % needle
    if ok and must_contain is not None:
        if must_contain not in p.stdout:
            ok = False
            extra = '（未看到 %r）' % must_contain
    mark = 'OK ' if ok else 'BAD'
    if not ok:
        FAILS.append(tag)
    print('[%s] %s  期望退出=%d 实际=%d%s' % (mark, tag, want, got, extra))
    if not ok:
        print('--- stdout ---')
        print(p.stdout)
        print('--- stderr ---')
        print(p.stderr[-1500:])
    return p


def build_ws(root, empty=()):
    """写一个最小工作区；empty 里的类型写成空壳文件（正文为空）。返回 ws、章节、各类文件路径。"""
    ws = os.path.join(root, 'ws')
    ch = '第十六章-电压 电阻'
    base = os.path.join(ws, '教学/网络资源')
    for d in ['优秀教案/' + ch + '/md文件', '优秀课件PPT/' + ch + '/md文件',
              '同步优学/九年级上册/' + ch + '/md文件', '板书设计参考/md文件']:
        os.makedirs(os.path.join(base, d), exist_ok=True)
    files = {'教案': [], '课件': [], '练习': [], '导学案': [], '板书参考': []}
    def put(typ, rel, body):
        p = os.path.join(base, rel)
        open(p, 'w', encoding='utf-8').write(body)
        files[typ].append(p)
    for i in (1, 2, 3):
        put('教案', '优秀教案/%s/md文件/16.9测试节-教案-%d-21世纪教育网-2026-10-11.md' % (ch, i),
            '' if '教案' in empty else BODY)
        put('课件', '优秀课件PPT/%s/md文件/16.9测试节-课件-%d-21世纪教育网-2026-10-11.md' % (ch, i),
            '' if '课件' in empty else BODY)
        put('练习', '同步优学/九年级上册/%s/md文件/16.9测试节-练习-%d-2026-10-11.md' % (ch, i),
            '' if '练习' in empty else BODY)
    for i in (1, 2):
        put('导学案', '优秀教案/%s/md文件/16.9测试节-学案-%d-2026-10-11.md' % (ch, i),
            '' if '导学案' in empty else BODY)
        put('板书参考', '板书设计参考/md文件/16.9测试节-板书-%d-2026-10-11.md' % i,
            '' if '板书参考' in empty else BODY)
    open(os.path.join(base, '备课缺口表.md'), 'w', encoding='utf-8').write(
        '# 备课缺口表' + NL + NL + '| 章节 | 节号+节名 | 教案 | 课件 | 练习 | 导学案 | 板书 | 视频 | 缺口摘要 | 最近更新 |' + NL
        + '|---|---|---|---|---|---|---|---|---|---|' + NL
        + '| 第十六章-电压 电阻 | 16.9测试节 | 3—5 / 3 | 3—5 / 3 | 3—5 / 3 | >=2 / 2 | >=2 / 2 | 可选 / 0 | 缺 板书 | 2026-10-11 |' + NL)
    return ws, ch, files


def dims(bad=None, nolink=None):
    lines = []
    for i, d in enumerate(['板书设计', '重点突破', '难点突破', '易错纠正', '过渡语', '讲授思路', '讲授顺序']):
        if d == bad:
            continue
        link = '' if d == nolink else '来源 https://example.com/%d 抓取日期 2026-10-11；' % i
        lines.append('- %s：%s做法：分组；采用。' % (d, link))
    return NL.join(lines)


def judge_rows(mode=None, fullwidth=False):
    """mode: None=全部乙；none 由调用方略去块；miss=少一条教案行；bing=导学案全部丙。"""
    rows = []
    sep = '｜' if fullwidth else '|'
    for t, ns in NAMES.items():
        for n in ns:
            if mode == 'miss' and t == '教案' and n == NAMES['教案'][0]:
                continue
            g = '丙' if (mode == 'bing' and t == '导学案') else '乙'
            score = '12/18' if t == '教案' else ('11/16' if t == '课件' else ('9/14' if t in ('练习', '导学案') else '8/12'))
            rows.append('- ' + sep.join([n, t, SRC[t], '人教版', '过', score, g,
                                        '借鉴点：%s——采用' % t, '不参考原因：无']))
    return rows


def summary(drop_hash=False, low_jiao=False, bad=None, nolink=None, judge=None,
            fullwidth=False, mapping=None):
    s = ['# 16.9 测试节-调研摘要-20261011', '', '## 七维度', dims(bad, nolink), '', '## 份数统计',
         '教案=%s/3/3/3/官方/达标' % ('1' if low_jiao else '3'),
         '课件=3/3/3/3/精品/达标', '练习=3/3/3/3/官方/达标', '导学案=2/2/2/2/官方/达标',
         '板书参考=2/2/2/2/精品/达标', '视频=0/可选/0/0/不适用/不作硬要求', '']
    if judge != 'none':
        s += ['## 逐份判定'] + judge_rows(judge, fullwidth) + ['']
    if not drop_hash:
        s += ['## 哈希清单', 'abc123def456abcd %s' % NAMES['教案'][0], '']
    target = NAMES['教案'][0] if mapping is None else mapping
    s += ['## 来源映射', 'https://example.com/0 -> %s' % target, '',
          '## 失败站点', '- example.org | /x | 403 | 1 | 2026-10-11 | https://example.com/0', '']
    return NL.join(s)


def research_tests(root):
    print('===== check_research.py =====')
    ws, ch, files = build_ws(root)
    sec = '16.9测试节'
    sd = os.path.join(ws, '教学/网络资源', '优秀教案', ch, 'md文件')
    good = os.path.join(sd, '16.9测试节-调研摘要-20261011.md')
    base = [sys.executable, CHECK_RESEARCH, '--workspace', ws, '--chapter', ch, '--section', sec]
    open(good, 'w', encoding='utf-8').write(summary())
    expect('正样本（应 PASS）', 0, base + ['--summary', good])

    full = os.path.join(sd, '16.9测试节-调研摘要-20261011-full.md')
    open(full, 'w', encoding='utf-8').write(summary(fullwidth=True))
    expect('正样本：逐份判定用全角竖线', 0, base + ['--summary', full])

    compact = os.path.join(sd, '16.9测试节-调研摘要-20261011-compact.md')
    open(compact, 'w', encoding='utf-8').write(
        summary().replace('抓取日期 2026-10-11', '抓取日期 20261011'))
    expect('正样本：七维度日期用 YYYYMMDD', 0, base + ['--summary', compact])

    commercial = os.path.join(sd, '16.9测试节-调研摘要-20261011-commercial.md')
    open(commercial, 'w', encoding='utf-8').write(
        summary().replace('课件=3/3/3/3/精品/达标', '课件=3/3/3/3/商业/达标'))
    expect('负样本：份数统计来源类型非官方/精品', 1, base + ['--summary', commercial], must_fail=5)

    lesson_ref = os.path.join(sd, '16.9测试节-1课时-仅多媒体-详案.md')
    open(lesson_ref, 'w', encoding='utf-8').write('九、参考资料' + NL + 'https://example.com/0' + NL)
    missmap = os.path.join(sd, '16.9测试节-调研摘要-20261011-missmap.md')
    open(missmap, 'w', encoding='utf-8').write(summary(mapping='不存在-教案.md'))
    expect('负样本：来源映射本地文件不存在', 1,
           base + ['--summary', missmap, '--lesson', lesson_ref], must_fail=7)

    crossmap = os.path.join(sd, '16.9测试节-调研摘要-20261011-crossmap.md')
    open(crossmap, 'w', encoding='utf-8').write(summary(mapping=NAMES['课件'][0]))
    expect('正样本：来源映射裸文件名在 教学/网络资源 子目录', 0,
           base + ['--summary', crossmap, '--lesson', lesson_ref])

    noref = os.path.join(sd, '16.9测试节-1课时-仅多媒体-详案-无参考.md')
    open(noref, 'w', encoding='utf-8').write('参考资料' + NL + 'https://example.com/0' + NL)
    expect('负样本：教案无「九、参考资料」', 1, base + ['--summary', good, '--lesson', noref], must_fail=7)

    for tag, text in [
        ('缺七维度', summary(bad='过渡语')),
        ('来源无链接', summary(nolink='讲授思路')),
        ('缺哈希清单', summary(drop_hash=True)),
        ('份数不足', summary(low_jiao=True)),
        ('缺逐份判定块', summary(judge='none')),
        ('逐份判定漏件', summary(judge='miss')),
        ('某类全丙且无《人工取件清单》', summary(judge='bing')),
    ]:
        p = os.path.join(sd, '16.9测试节-调研摘要-20261011-bad.md')
        open(p, 'w', encoding='utf-8').write(text)
        expect('负样本：' + tag, 1, base + ['--summary', p])
    lesson = os.path.join(sd, '16.9测试节-1课时-仅多媒体-详案.md')
    open(lesson, 'w', encoding='utf-8').write('九、参考资料' + NL + 'https://example.com/not-in-mapping' + NL)
    os.remove(good)
    open(good, 'w', encoding='utf-8').write(summary())
    expect('负样本：教案来源不可溯源', 1, base + ['--lesson', lesson])

    # D2 回归：教材「九、参考资料」写 教学/网络资源/ 的实存路径（章节目录名含空格）应 PASS
    real = '教学/网络资源/优秀教案/%s/md文件/%s' % (ch, os.path.basename(files['教案'][0]))
    open(lesson, 'w', encoding='utf-8').write('九、参考资料' + NL + real + NL)
    expect('正样本：教案引用 教学/网络资源 实存路径（章节名含空格）', 0, base + ['--lesson', lesson])
    open(lesson, 'w', encoding='utf-8').write('九、参考资料' + NL + '教学/网络资源/优秀教案/%s/md文件/不存在的文件.md' % ch + NL)
    expect('负样本：教案引用 教学/网络资源 不存在路径', 1, base + ['--lesson', lesson])

    saved = {}
    for p in files['教案']:
        saved[p] = open(p, encoding='utf-8').read()
        open(p, 'w', encoding='utf-8').write('')
    expect('负样本：可用数超过正文达标数（空壳）', 1, base + ['--summary', good])
    for p, t in saved.items():
        open(p, 'w', encoding='utf-8').write(t)

    bing = os.path.join(sd, '16.9测试节-调研摘要-20261011-bing.md')
    open(bing, 'w', encoding='utf-8').write(summary(judge='bing'))
    manual = os.path.join(sd, '16.9测试节-人工取件清单-20261011.md')
    open(manual, 'w', encoding='utf-8').write('# 人工取件清单' + NL)
    expect('正样本：某类全丙但已出《人工取件清单》', 0, base + ['--summary', bing])
    os.remove(manual)


def base_md(boards=1, rows=4, note=True, boards_per_fence=1, last_rows=None):
    L = ['# 16.9 测试节', '',
         '> 依据：这段只留 md。', '',
         '## 一、教材分析', '教材分析：本节测试分析（短）。', '',
         '## 二、学情分析', '学情分析：学生已有基础（短）。', '',
         '## 三、教学目标', '- 学生能说出电流的方向。', '- 学生能由实物连接抽象出电路图并作出解释。', '',
         '## 四、教学重难点', '重点：电流方向。', '',
         '## 五、教学准备', '- 课件：测试用。', '',
         '## 六、教学过程', '### 环节一 情境导入（约5分钟）', '内容。', '',
         '### 环节二 新授（约30分钟）', '内容。', '', '### 环节三 小结（约5分钟）', '内容。', '']
    L += ['**教师：** 请看课件第1页。', '', '学生： 电流从正极流出。', '',
          '〔待查｜内部追溯只留md〕', '〔过渡｜中间件只留md〕', '〔来源｜出处只留md〕',
          '〔意图｜普通意图只留md〕', '〔追问｜旧标签只留md〕',
          '〔设计意图｜重要意图留Word〕', '']
    if note:
        L += ['〔板书｜板1·1〕', '']
    L.append('## 七、板书完整设计')
    b = 0
    while b < boards:
        L.append(BT * 3 + 'board')
        L.append('# 16.9 测试节')
        for k in range(b, min(b + boards_per_fence, boards)):
            r_n = last_rows if (last_rows is not None and k == boards - 1) else rows
            L.append('## ' + ('左板' if k == 0 else '右板' if k == 1 else '板%d' % (k + 1)))
            L.append('一、测试知识块')
            for r in range(r_n - 1):
                L.append('行%d：内容' % (r + 1))
        L.append(BT * 3)
        L.append('')
        b += boards_per_fence
    L += ['## 八、教学反思预设', '1. 留一份反思预设。', '', '## 九、参考资料', '1. 只留 md 的参考资料。', '']
    return NL.join(L)


def rewrite_docx(src, dst, doc_repl=None, styles_repl=None, drop_media=False):
    with zipfile.ZipFile(src) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            if drop_media and info.filename.startswith('word/media/'):
                continue
            if info.filename == 'word/document.xml' and doc_repl:
                data = doc_repl(data.decode('utf-8')).encode('utf-8')
            if info.filename == 'word/styles.xml' and styles_repl:
                data = styles_repl(data.decode('utf-8')).encode('utf-8')
            zout.writestr(info, data)


def lesson_tests(root, ws):
    print('===== check_lesson.py =====')
    build = os.path.join(SKILL_DIR, 'scripts', 'build_docx.py')
    if not os.path.isfile(build):
        print('[SKIP] 找不到 build_docx.py，跳过 check_lesson 测试：' + build)
        return
    ch_dir = os.path.join(root, '教学/教案', '测试章')
    mdd = os.path.join(ch_dir, 'md文件')
    os.makedirs(mdd, exist_ok=True)
    name = '16.9测试节-1课时-仅多媒体-详案'
    md = os.path.join(mdd, name + '.md')
    open(md, 'w', encoding='utf-8').write(base_md())
    env = dict(os.environ, JIAOAN_SKILL_DIR=SKILL_DIR, PYTHONIOENCODING='utf-8')
    p = subprocess.run([sys.executable, build, '--dir', mdd], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    docx = os.path.join(ch_dir, name + '.docx')
    _ok('build_docx.py 正式生成样例退出0', p.returncode == 0)
    _ok('build_docx.py 内嵌 check_lesson 9 项通过', '结果：9 项，失败 0 项' in p.stdout)
    if p.returncode != 0:
        print(p.stdout[-800:])
        print(p.stderr[-800:])
        return
    with zipfile.ZipFile(docx) as z:
        _docxml = z.read('word/document.xml').decode('utf-8')
        _footer = z.read('word/footer1.xml').decode('utf-8')
    _plain = re.sub('<[^>]+>', '', _docxml)
    _ok('Word 保留教材分析/学情分析（短），去掉参考资料',
        all(x in _plain for x in ['教材分析：本节测试分析（短）。', '学情分析：学生已有基础（短）。'])
        and '只留 md 的参考资料' not in _plain)
    _ok('Word 去掉待查/过渡/来源/普通意图/旧临时标签', all(x not in _plain for x in ['〔待查｜', '〔过渡｜', '〔来源｜', '〔意图｜', '〔追问｜']))
    _ok('Word 保留重要设计意图', '〔设计意图｜重要意图留Word〕' in _plain)
    _ok('Word 保留教学反思预设与生成信息块', '八、教学反思预设' in _plain and 'ProvenanceNote' in _docxml)
    _ok('Word 只有教学过程另起页且有信息头、教师行样式', _docxml.count('w:val="Heading1Break"') == 1 and 'w:val="InfoLine"' in _docxml and 'w:val="TeacherLine"' in _docxml)
    _ok('Word 有课题＋页码页脚', 'w:footerReference' in _docxml and 'PAGE' in _footer and 'NUMPAGES' in _footer)

    # build_docx 真门：check_lesson 失败时命令必须返回非零（Word 写出也不算可交付）
    gate_dir = os.path.join(root, '教学/教案', '测试章-闸门')
    gate_mdd = os.path.join(gate_dir, 'md文件')
    os.makedirs(gate_mdd, exist_ok=True)
    gate_md = os.path.join(gate_mdd, name + '.md')
    open(gate_md, 'w', encoding='utf-8').write(base_md(boards=3))
    gate_docx = os.path.join(gate_dir, name + '.docx')
    pg = subprocess.run([sys.executable, build, '--dir', gate_mdd], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    _ok('build_docx.py：check_lesson 失败时返回非零', pg.returncode != 0, 'rc=%s' % pg.returncode)
    _ok('build_docx.py：失败时说明 Word 不算可交付', '不算可交付' in pg.stdout)
    _ok('build_docx.py：失败时 Word 仍写出供修正', os.path.isfile(gate_docx))

    if not os.path.isfile(docx):
        print('[SKIP] build_docx.py 未生成 docx，跳过 check_lesson 测试')
        print(p.stdout[-500:], p.stderr[-500:])
        return

    def run(tag, want, m, d, must_fail=None, must_contain=None):
        if os.path.isfile(m) and os.path.isfile(d):
            t0 = os.path.getmtime(d) - 60
            os.utime(m, (t0, t0))
        expect(tag, want, [sys.executable, CHECK_LESSON, '--md', m, '--docx', d, '--skill', SKILL_MD],
               must_fail=must_fail, must_contain=must_contain)

    run('正样本（应 PASS）', 0, md, docx)

    m0 = os.path.join(mdd, name + '.md')
    open(m0, 'w', encoding='utf-8').write(base_md(boards=0))
    run('负样本：无 board 围栏', 1, m0, docx, must_fail=1)

    m0h = os.path.join(mdd, name + '.md')
    open(m0h, 'w', encoding='utf-8').write(base_md().replace('## 左板', '## 板书'))
    run('负样本：围栏内无 ##板N', 1, m0h, docx, must_fail=1)

    m8b = os.path.join(mdd, name + '.md')
    open(m8b, 'w', encoding='utf-8').write(
        base_md().replace('（约5分钟）', '（约15分钟）', 1))
    run('负样本：无课时声明且合计50分钟', 1, m8b, docx, must_fail=8)

    m1 = os.path.join(mdd, name + '.md')
    open(m1, 'w', encoding='utf-8').write(base_md(boards=3))
    run('负样本：块数>2', 1, m1, docx)

    m2 = os.path.join(mdd, name + '.md')
    open(m2, 'w', encoding='utf-8').write(base_md(boards=1, rows=9))
    run('负样本：某块行数>8', 1, m2, docx)

    m15 = os.path.join(mdd, name + '.md')
    open(m15, 'w', encoding='utf-8').write(base_md().replace('行1：内容', '这是一行超过十四个字的板书测试内容', 1))
    run('负样本：板书某行超过14字（硬规则）', 1, m15, docx, must_fail=2)

    m2b = os.path.join(mdd, name + '.md')
    open(m2b, 'w', encoding='utf-8').write(base_md(boards=2, boards_per_fence=2, rows=8))
    run('正样本：一围栏两板（各8行）', 0, m2b, docx)

    m2c = os.path.join(mdd, name + '.md')
    open(m2c, 'w', encoding='utf-8').write(base_md(boards=2, boards_per_fence=2, rows=4, last_rows=9))
    run('负样本：一围栏两板其一>8行', 1, m2c, docx)

    bad_cases = [('图位缺说明', '[图]'),
                 ('表格 7 行', NL.join(['|甲|乙|'] * 7)),
                 ('单元格 9 字', '|一二三四五六七八九|乙|'),
                 ('表格 6 行挤爆 8 行', NL.join(['|甲|乙|'] * 6)),
                 ('孤立 | 不成对', '甲|乙')]
    for tag, repl in bad_cases:
        mb = os.path.join(mdd, name + '.md')
        open(mb, 'w', encoding='utf-8').write(base_md().replace('行1：内容', repl, 1))
        run('负样本：' + tag, 1, mb, docx, must_fail=2)

    m3 = os.path.join(mdd, name + '.md')
    open(m3, 'w', encoding='utf-8').write(base_md())
    variants = os.path.join(mdd, '变体docx')
    os.makedirs(variants, exist_ok=True)
    d3 = os.path.join(variants, name + '.docx')
    rewrite_docx(docx, d3, drop_media=True)
    run('负样本：缺内嵌板书图', 1, m3, d3, must_fail=3)

    bd = os.path.join(ch_dir, '板书图')
    os.makedirs(bd, exist_ok=True)
    png = os.path.join(bd, 'new.png')
    open(png, 'wb').write(b'x')
    future = os.path.getmtime(md) + 100
    os.utime(png, (future, future))
    run('负样本：板书图单独落盘', 1, m3, docx)
    os.remove(png)

    d5 = os.path.join(variants, name + '.docx')
    rewrite_docx(docx, d5, doc_repl=lambda s: s.replace('ProvenanceNote', 'XrovenanceNote'))
    run('负样本：版本块缺失', 1, m3, d5, must_fail=5)

    warn_ch = os.path.join(root, '教学/教案', '测试章-警告')
    warn_mdd = os.path.join(warn_ch, 'md文件')
    os.makedirs(warn_mdd, exist_ok=True)
    warn_md = os.path.join(warn_mdd, name + '.md')
    warn_docx = os.path.join(warn_ch, name + '.docx')
    open(warn_md, 'w', encoding='utf-8').write(base_md())
    rewrite_docx(docx, warn_docx, doc_repl=lambda s: s.replace('ProvenanceNote', 'XrovenanceNote'))
    t0 = os.path.getmtime(warn_docx) - 60
    os.utime(warn_md, (t0, t0))
    expect('正样本：--warn-only 把版本块降为提示', 0,
           [sys.executable, CHECK_LESSON, '--md', warn_md, '--docx', warn_docx,
            '--skill', SKILL_MD, '--warn-only'], must_warn=5)

    d6 = os.path.join(variants, name + '.docx')
    rewrite_docx(docx, d6, styles_repl=lambda s: s.replace('w:val="C00000"', 'w:val="595959"'))
    run('负样本：板书旁批不红', 1, m3, d6, must_fail=6)

    bad = os.path.join(mdd, '随便一个名字.md')
    open(bad, 'w', encoding='utf-8').write(base_md())
    run('负样本：文件名不合规', 1, bad, docx)

    m8 = os.path.join(mdd, name + '.md')
    open(m8, 'w', encoding='utf-8').write('> 课时：1课时，40分钟。' + NL + base_md().replace('（约5分钟）', '（约6分钟）', 1))
    run('负样本：各环节用时合计≠课时分钟', 1, m8, docx)

    m9 = os.path.join(mdd, name + '.md')
    open(m9, 'w', encoding='utf-8').write(base_md())
    later = os.path.getmtime(docx) + 100
    os.utime(m9, (later, later))
    expect('负样本：md 比 docx 新（忘记重生成）', 1,
           [sys.executable, CHECK_LESSON, '--md', m9, '--docx', docx, '--skill', SKILL_MD])

    # ---- P0 新增：左板／右板、旧写法兼容、空板提示、序号占位符 ----
    m10 = os.path.join(mdd, name + '.md')
    open(m10, 'w', encoding='utf-8').write(base_md(boards=1, rows=5))
    run('正样本：单块「## 左板」5 行', 0, m10, docx)

    m11 = os.path.join(mdd, name + '.md')
    open(m11, 'w', encoding='utf-8').write(base_md(boards=1, rows=5).replace('行4：内容', '## 右板'))
    run('正样本：右板留空（应给提示、不扣分）', 0, m11, docx, must_contain='右板留空')

    m12 = os.path.join(mdd, name + '.md')
    open(m12, 'w', encoding='utf-8').write(
        base_md(boards=2, boards_per_fence=2, rows=4)
        .replace('## 左板', '## 板1（主板）').replace('## 右板', '## 板2（副板）'))
    run('正样本：旧写法「## 板1（主板）／## 板2（副板）」', 0, m12, docx)

    m13 = os.path.join(mdd, name + '.md')
    open(m13, 'w', encoding='utf-8').write(base_md(boards=1, rows=4).replace('## 左板', '## 板书'))
    run('负样本：标题不是板（## 板书）', 1, m13, docx, must_fail=1)

    m14 = os.path.join(mdd, name + '.md')
    open(m14, 'w', encoding='utf-8').write(base_md().replace('〔板书｜板1·1〕', '〔板书｜板1·x〕'))
    run('负样本：旁批序号还是占位符（板1·x）', 1, m14, docx, must_fail=6)



def extract_tests(root):
    print('===== extract_enbx.py 逐页状态 =====')
    tool = os.path.join(SKILL_DIR, 'scripts', 'dist', '工具与方案__教程与脚本__extract_enbx.py')
    if not os.path.isfile(tool):
        print('[SKIP] 找不到 extract_enbx 分发副本：' + tool)
        return
    wdir = os.path.join(root, 'enbx_state')
    os.makedirs(wdir, exist_ok=True)
    enbx = os.path.join(wdir, '小样例.enbx')

    def anim(aid, num, trig):
        return ('<Animations><Animation><Type>FadeIn</Type><Id>%s</Id><Number>%s</Number>'
                '<Category>Appearance</Category><Trigger>%s</Trigger><Duration>5000000</Duration>'
                '</Animation></Animations>') % (aid, num, trig)

    def shape(sid, text, y, a=''):
        return ('<Shape><Id>%s</Id><X>10</X><Y>%s</Y><Width>200</Width><Height>30</Height>'
                '<RichText><Text>%s</Text></RichText>%s</Shape>') % (sid, y, text, a)

    s0 = ('<Slide><Id>s0</Id><Width>960</Width><Height>540</Height><Elements>'
          + shape('st', '先看到的问题', 10)
          + shape('a', '第一下出现', 100, anim('a1', 1, 'Click'))
          + shape('b', '同时出现', 200, anim('a2', 2, 'Before'))
          + ('<Picture><Id>p1</Id><X>10</X><Y>300</Y><Width>100</Width><Height>30</Height>'
             '<PictureName>pic.png</PictureName>' + anim('a3', 3, 'Click') + '</Picture>')
          + shape('c', '第三下出现', 400, anim('a4', 4, 'Click'))
          + '</Elements></Slide>')
    s1 = ('<Slide><Id>s1</Id><Width>960</Width><Height>540</Height><Elements>'
          + shape('d', '第二页的文字', 20) + '</Elements></Slide>')
    with zipfile.ZipFile(enbx, 'w') as z:
        z.writestr('Slides/Slide_0.xml', s0)
        z.writestr('Slides/Slide_1.xml', s1)
    p = subprocess.run([sys.executable, tool, enbx, os.path.join(wdir, 'out')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    _ok('extract_enbx 跑通小样例', p.returncode == 0, p.stdout[-200:] + p.stderr[-200:])
    sf = os.path.join(wdir, 'out', '小样例-逐页状态.md')
    if not os.path.isfile(sf):
        _ok('extract_enbx 生成逐页状态', False, sf)
        return
    st = open(sf, encoding='utf-8').read()
    _ok('逐页状态：初显有静态文字', '【刚放出这页】' in st and '先看到的问题' in st)
    p1 = st.split('## 第 1 页')[1].split('## 第 2 页')[0]
    pre = p1.split('【第 1 次点击】')[0]
    c1 = p1.split('【第 1 次点击】')[1].split('【第 2 次点击】')[0]
    c2 = p1.split('【第 2 次点击】')[1].split('【第 3 次点击】')[0]
    c3 = p1.split('【第 3 次点击】')[1]
    _ok('逐页状态：动画前不把点击后才出现的内容当初显',
        '先看到的问题' in pre and '第一下出现' not in pre and '第三下出现' not in pre)
    _ok('逐页状态：第 1 次点击含同时动画', '第一下出现' in c1 and '同时出现' in c1 and '第三下出现' not in c1)
    _ok('逐页状态：第 2 次点击是图片', '图片：pic.png' in c2 and '第三下出现' not in c2)
    _ok('逐页状态：第 3 次点击有第三种文字', '第三下出现' in c3)
    _ok('逐页状态：第 2 页静态文字', '第二页的文字' in st.split('## 第 2 页')[1])


CHECK_CONTRACT = os.path.join(SKILL_DIR, 'scripts', 'check_contract.py')
CHECK_CONSISTENCY = os.path.join(SKILL_DIR, 'scripts', 'check_consistency.py')


def make_pair(d):
    # 一份最小合法契约：4 环节 5+15+15+5=40 分钟，板书 1 块，来源甲乙丙各 1 条；配套 md 与之一致。
    c = {
        'id': '16.9-1课时', 'chapter': '第十六章 电压 电阻', 'section': '16.9', 'title': '测试节',
        'textbook': '人教版', 'duration_min': 40, 'experiment_mode': '仅多媒体',
        'version_tag': '1课时-详案', 'draft': False,
        'objectives': [
            {'dimension': '物理观念', 'text': '认识电压的作用与单位。'},
            {'dimension': '科学思维', 'text': '能用类比说明电压与水压的异同。'},
            {'dimension': '科学探究', 'text': '能按量程选择规则正确读数。'},
            {'dimension': '科学态度与责任', 'text': '养成先看量程再读数的习惯。'},
        ],
        'segments': [
            {'name': '情境导入', 'minutes': 5, 'kind': '导入'},
            {'name': '认识电压', 'minutes': 15, 'kind': '新授'},
            {'name': '当堂练习', 'minutes': 15, 'kind': '练习'},
            {'name': '课堂小结', 'minutes': 5, 'kind': '小结'},
        ],
        'boards': {'count': 1, 'max_lines': 8, 'max_chars': 14, 'type': '提纲'},
        'student_sheets': [], 'deck_pages': ['第1—9页'],
        'sources': [
            {'url': 'https://a.example/1', 'fetched_date': '2026-10-01', 'type': '教案',
             'level': '甲', 'sha256_16': '0123456789abcdef'},
            {'url': 'https://b.example/2', 'fetched_date': '2026-10-01', 'type': '课件',
             'level': '乙', 'sha256_16': 'fedcba9876543210'},
            {'url': 'https://c.example/3', 'fetched_date': '2026-10-01', 'type': '练习',
             'level': '丙', 'sha256_16': '0000000000000000'},
        ],
    }
    cp = os.path.join(d, '16.9测试节-1课时-详案.lesson.json')
    open(cp, 'w', encoding='utf-8').write(json.dumps(c, ensure_ascii=False, indent=2) + NL)
    md = NL.join([
        '# 16.9 测试节 第1课时 详案',
        '',
        '## 六、教学过程',
        '### 环节一 情境导入（约5分钟）',
        '教师：请看课件第3页。',
        '### 环节二 认识电压（约15分钟）',
        '教师：电压使电路中形成电流。',
        '### 环节三 当堂练习（约15分钟）',
        '学生：完成练习 1—3 题。',
        '### 环节四 课堂小结（约5分钟）',
        '教师：回顾本节要点。',
        '',
        '## 板书设计',
        BT * 3 + 'board',
        '## 板1（主板）',
        '一、电压：使电路形成电流的原因',
        BT * 3,
        '',
        '## 九、参考资料',
        '1. https://a.example/1',
        '2. https://b.example/2',
        '',
    ])
    mp = os.path.join(d, '16.9测试节-1课时-详案.md')
    open(mp, 'w', encoding='utf-8').write(md)
    return cp, mp, c, md



def make_v2(c, d):
    """把旧合格样例扩成新版课程安排（不写 sources，带 lesson_type 与全部明细）。"""
    v = json.loads(json.dumps(c))
    v.pop('sources', None)
    v['lesson_type'] = '新授课'
    v['version_tag'] = '1课时-仅多媒体-详案'
    purposes = ['用生活情境引出本课问题', '认识概念并练会基本规则', '当堂检查并纠错', '对照板书复述主线']
    ppages = [['第1页'], ['第2—4页'], ['第5—6页'], ['第7页']]
    for sg, purpose, pages in zip(v['segments'], purposes, ppages):
        sg['purpose'] = purpose
        sg['deck_pages'] = pages
    v['research_evidence'] = [
        {'aspect': '重难点', 'question': '学生最容易把这两条规则混在哪里？',
         'finding': '先让学生判断接法，再用一道题检查是否分清。',
         'source': '本地测试样稿：第2—4页', 'date': '2026-12-16',
         'decision': '采用', 'usage': '用于环节二'},
        {'aspect': '课时常见安排', 'question': '旧教材是不是也这样排？',
         'finding': '本次没有查到可引用来源，不能假定相同。',
         'source': '本次未找到可引用来源', 'date': '2026-12-16',
         'decision': '没找到', 'usage': '留作待查，不套旧教材'},
    ]
    v['focus_points'] = [
        {'kind': '重点', 'point': '认识电压的作用', 'why': '它是本课后续所有判断的基础',
         'bottleneck': '学生只记住名词，不能解释灯泡为什么亮', 'segment': '认识电压',
         'deck_pages': ['第2—4页'], 'breakthrough': '先看生活情境，再用对比实验让学生说出电压的作用',
         'success_check': '学生能用自己的话解释，并在两幅图中指对电源两端'},
    ]
    v['evaluation_evidence'] = [
        {'dimension': '物理观念', 'look_for': '能说出电压的作用', 'student_task': '解释灯泡为什么会亮',
         'segment': '情境导入', 'deck_pages': ['第1页']},
        {'dimension': '科学思维', 'look_for': '能说出规则背后的原因', 'student_task': '比较两幅接法并说理由',
         'segment': '认识电压', 'deck_pages': ['第2—4页']},
        {'dimension': '科学探究', 'look_for': '能按步骤读出结果', 'student_task': '完成两道当堂练习并说明步骤',
         'segment': '当堂练习', 'deck_pages': ['第5—6页']},
        {'dimension': '科学态度与责任', 'look_for': '能指出一种错误接法及其危害', 'student_task': '说出错误接法的后果',
         'segment': '课堂小结', 'deck_pages': ['第7页']},
    ]
    v['new_teacher_notes'] = [
        {'type': '讲不明白', 'risk': '只重复结论，不解释它为什么成立',
         'manifestation': '学生会背句子却不会判断新情境', 'fix': '回到情境做对比，让学生先预测再说明理由',
         'segment': '认识电压', 'deck_pages': ['第2—4页'], 'basis': '本地测试样稿：第2—4页'},
    ]
    cp = os.path.join(d, '16.9测试节-1课时-仅多媒体-详案.lesson.json')
    open(cp, 'w', encoding='utf-8').write(json.dumps(v, ensure_ascii=False, indent=2) + NL)
    md = NL.join([
        '# 16.9 测试节 详案',
        '', '## 六、教学过程',
        '### 环节一 情境导入（约5分钟）', '教师：请看课件第1页。',
        '### 环节二 认识电压（约15分钟）', '教师：电压使电路中形成电流。',
        '### 环节三 当堂练习（约15分钟）', '学生：完成练习 1—3 题。',
        '### 环节四 课堂小结（约5分钟）', '教师：回顾本节要点。',
        '', '## 板书设计', BT * 3 + 'board', '## 板1（主板）',
        '一、电压：使电路形成电流的原因', BT * 3,
        '', '## 九、参考资料', '1. 本地测试样稿',
        '',
    ])
    mp = os.path.join(d, '16.9测试节-1课时-仅多媒体-详案.md')
    open(mp, 'w', encoding='utf-8').write(md)
    return cp, mp, v


def contract_tests(root):
    print('===== check_contract.py =====')
    d = os.path.join(root, 'contract')
    os.makedirs(d, exist_ok=True)
    cp, mp, c, md = make_pair(d)
    expect('正样本：契约 10 项全过', 0,
           [sys.executable, CHECK_CONTRACT, cp, '--strict', '--md', mp])
    c2 = dict(c)
    c2['segments'] = c['segments'][:3]
    p2 = os.path.join(d, 'drop-segment.json')
    open(p2, 'w', encoding='utf-8').write(json.dumps(c2, ensure_ascii=False))
    expect('负样本：删掉一个环节（用时求和＝课时 不成立）', 1,
           [sys.executable, CHECK_CONTRACT, p2], must_fail=4)
    c3 = dict(c)
    c3['duration_min'] = 10
    p3 = os.path.join(d, 'duration-10.json')
    open(p3, 'w', encoding='utf-8').write(json.dumps(c3, ensure_ascii=False))
    expect('负样本：课时改成 10 分钟（超出 20—60）', 1,
           [sys.executable, CHECK_CONTRACT, p3], must_fail=3)

    # ---- P0 新增：板书 type 三态（缺省／合法／乱写） ----
    c5 = dict(c)
    c5['boards'] = {'count': 1, 'max_lines': 8, 'max_chars': 14}
    p5 = os.path.join(d, 'boards-type-absent.json')
    open(p5, 'w', encoding='utf-8').write(json.dumps(c5, ensure_ascii=False))
    expect('正样本：板书 type 缺省（按提纲式）', 0, [sys.executable, CHECK_CONTRACT, p5])

    c6 = dict(c)
    c6['boards'] = dict(c['boards'], type='表格')
    p6 = os.path.join(d, 'boards-type-tabular.json')
    open(p6, 'w', encoding='utf-8').write(json.dumps(c6, ensure_ascii=False))
    expect('正样本：板书 type＝表格', 0, [sys.executable, CHECK_CONTRACT, p6])

    c4 = dict(c)
    c4['boards'] = dict(c['boards'], type='乱写')
    p4 = os.path.join(d, 'boards-type-bad.json')
    open(p4, 'w', encoding='utf-8').write(json.dumps(c4, ensure_ascii=False))
    expect('负样本：板书 type 写错词', 1, [sys.executable, CHECK_CONTRACT, p4], must_fail=6)

    # ---- P3：版式来源 style_source（非空串过、空串失败） ----
    c8 = dict(c)
    c8['boards'] = dict(c['boards'], style_source='16.3 电阻样板稿，取版式')
    p8 = os.path.join(d, 'boards-style-source.json')
    open(p8, 'w', encoding='utf-8').write(json.dumps(c8, ensure_ascii=False))
    expect('正样本：板书 style_source 写了非空串', 0, [sys.executable, CHECK_CONTRACT, p8])

    c9 = dict(c)
    c9['boards'] = dict(c['boards'], style_source='   ')
    p9 = os.path.join(d, 'boards-style-source-blank.json')
    open(p9, 'w', encoding='utf-8').write(json.dumps(c9, ensure_ascii=False))
    expect('负样本：板书 style_source 只有空格', 1, [sys.executable, CHECK_CONTRACT, p9], must_fail=6)


    # ---- 新版课程安排：带 lesson_type 时走 19 键与明细校验 ----
    cp2, mp2, v2 = make_v2(c, d)
    expect('正样本：新版课程安排 10 项全过（无需旧 sources）', 0,
           [sys.executable, CHECK_CONTRACT, cp2, '--strict', '--md', mp2])
    expect('正样本：新版与 md 一致（旧来源等级项跳过）', 0,
           [sys.executable, CHECK_CONSISTENCY, '--contract', cp2, '--md', mp2])

    v_empty = json.loads(json.dumps(v2))
    v_empty['new_teacher_notes'] = []
    pe = os.path.join(d, 'v2-empty-notes.json')
    open(pe, 'w', encoding='utf-8').write(json.dumps(v_empty, ensure_ascii=False))
    expect('正样本：新教师补丁可为空列表', 0, [sys.executable, CHECK_CONTRACT, pe])

    v_missing = json.loads(json.dumps(v2))
    del v_missing['evaluation_evidence']
    pm = os.path.join(d, 'v2-missing-eval.json')
    open(pm, 'w', encoding='utf-8').write(json.dumps(v_missing, ensure_ascii=False))
    expect('负样本：新版缺 evaluation_evidence', 1, [sys.executable, CHECK_CONTRACT, pm], must_fail=1)

    v_noev = json.loads(json.dumps(v2))
    v_noev['research_evidence'] = []
    pn = os.path.join(d, 'v2-empty-research.json')
    open(pn, 'w', encoding='utf-8').write(json.dumps(v_noev, ensure_ascii=False))
    expect('负样本：新版 research_evidence 为空', 1, [sys.executable, CHECK_CONTRACT, pn], must_fail=7)

    v_seg = json.loads(json.dumps(v2))
    v_seg['focus_points'][0]['segment'] = '不存在的环节'
    ps = os.path.join(d, 'v2-bad-segment.json')
    open(ps, 'w', encoding='utf-8').write(json.dumps(v_seg, ensure_ascii=False))
    expect('负样本：重难点指向不存在的环节', 1, [sys.executable, CHECK_CONTRACT, ps], must_fail=9)

    v_dim = json.loads(json.dumps(v2))
    v_dim['evaluation_evidence'] = v_dim['evaluation_evidence'][:-1]
    pd = os.path.join(d, 'v2-missing-dim.json')
    open(pd, 'w', encoding='utf-8').write(json.dumps(v_dim, ensure_ascii=False))
    expect('负样本：评价证据缺一个维度', 1, [sys.executable, CHECK_CONTRACT, pd], must_fail=9)

    v_pit = json.loads(json.dumps(v2))
    v_pit['new_teacher_notes'][0]['type'] = '不存在的类型'
    pt = os.path.join(d, 'v2-bad-pitfall.json')
    open(pt, 'w', encoding='utf-8').write(json.dumps(v_pit, ensure_ascii=False))
    expect('负样本：新教师补丁类型不在五类内', 1, [sys.executable, CHECK_CONTRACT, pt], must_fail=2)

    v_free = json.loads(json.dumps(v2))
    v_free['objectives'].extend({'dimension': '物理观念', 'text': '这是一条故意写得比较长的目标' * 6} for _ in range(9))
    pf = os.path.join(d, 'v2-free-objectives.json')
    open(pf, 'w', encoding='utf-8').write(json.dumps(v_free, ensure_ascii=False))
    expect('正样本：目标条数可超12、单句可超80字（不固定条数字数）', 0,
           [sys.executable, CHECK_CONTRACT, pf])


def consistency_tests(root):
    print('===== check_consistency.py =====')
    d = os.path.join(root, 'consistency')
    os.makedirs(d, exist_ok=True)
    cp, mp, c, md = make_pair(d)
    expect('正样本：契约与 md 7 项全过', 0,
           [sys.executable, CHECK_CONSISTENCY, '--contract', cp, '--md', mp])
    base = os.path.basename(mp)
    q2d = os.path.join(d, 'neg-minutes')
    os.makedirs(q2d, exist_ok=True)
    q2 = os.path.join(q2d, base)
    open(q2, 'w', encoding='utf-8').write(md.replace('（约15分钟）', '（约16分钟）', 1))
    expect('负样本：某环节用时差 1 分钟', 1,
           [sys.executable, CHECK_CONSISTENCY, '--contract', cp, '--md', q2], must_fail=2)
    q3d = os.path.join(d, 'neg-refs')
    os.makedirs(q3d, exist_ok=True)
    q3 = os.path.join(q3d, base)
    open(q3, 'w', encoding='utf-8').write(md.replace('1. https://a.example/1' + NL, '', 1))
    expect('负样本：参考资料漏掉甲级来源', 1,
           [sys.executable, CHECK_CONSISTENCY, '--contract', cp, '--md', q3], must_fail=4)

    # ---- P3：契约填了版式来源，md 必须有「> 版式来源：…」一行 ----
    c7 = dict(c)
    c7['boards'] = dict(c['boards'], style_source='16.3 电阻样板稿，取版式')
    p7 = os.path.join(d, 'style-source.json')
    open(p7, 'w', encoding='utf-8').write(json.dumps(c7, ensure_ascii=False))
    expect('负样本：契约填了版式来源、md 没写', 1,
           [sys.executable, CHECK_CONSISTENCY, '--contract', p7, '--md', mp], must_fail=7)
    q7d = os.path.join(d, 'style-source-ok')
    os.makedirs(q7d, exist_ok=True)
    q7 = os.path.join(q7d, base)
    open(q7, 'w', encoding='utf-8').write(md.replace(
        '## 板书设计', '> 版式来源：16.3 电阻样板稿，取版式' + NL + NL + '## 板书设计', 1))
    expect('正样本：md 写了版式来源，与契约一致', 0,
           [sys.executable, CHECK_CONSISTENCY, '--contract', p7, '--md', q7])

def _ok(tag, cond, detail=''):
    """进程内断言：与 expect() 同样的 [OK ]/[BAD] 口径。"""
    if not cond:
        FAILS.append(tag)
    print('[%s] %s%s' % ('OK ' if cond else 'BAD', tag, detail))
    return cond


def structure_tests():
    print('===== check_structure.py 文档项数 =====')
    import importlib.util
    p = os.path.join(SKILL_DIR, 'scripts', 'check_structure.py')
    spec = importlib.util.spec_from_file_location('lesson_check_structure', p)
    cs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cs)
    n = cs.item_count_declared()
    _ok('结构检查：ITEM_COUNT 是正整数', isinstance(n, int) and n > 0, '  n=%s' % n)
    _ok('结构检查：当前文档的项数声明与 ITEM_COUNT 一致', not cs.item_count_missing(n))
    _ok('结构检查：项数不一致能抓出（用 n+1 模拟）', bool(cs.item_count_missing(n + 1)))
    head = '| 编号 | 检查内容 | 触发时点 | 方式 | 落点 |' + NL + '|---|---|---|---|---|' + NL
    good = head + '| J01 | 测试 | G1 | 人读 | lesson.json；回执 J01 |' + NL
    _ok('台账：当前 09 表通过结构校验', not cs.ledger_problems())
    _ok('台账：最小合法行通过', not cs.ledger_problems(good))
    _ok('台账：重复编号能抓出', any('重复' in p for p in cs.ledger_problems(good + '| J01 | 重复 | G1 | 人读 | lesson.json；回执 J01 |' + NL)))
    _ok('台账：缺触发点能抓出', any('触发' in p for p in cs.ledger_problems(head + '| J01 | 测试 | 无 | 人读 | lesson.json；回执 J01 |' + NL)))
    _ok('台账：缺落点能抓出', any('落点' in p for p in cs.ledger_problems(head + '| J01 | 测试 | G1 | 人读 | |' + NL)))
    _ok('台账：机器项没有脚本落点能抓出', any('机器项' in p for p in cs.ledger_problems(head + '| J01 | 测试 | G1 | 机器 | lesson.json |' + NL)))
    _ok('台账：引用号和 00/SKILL 同批校验当前通过', not cs.ledger_reference_problems())
    _ok('台账：人读项落点没回执能抓出', any('人读' in p for p in cs.ledger_problems(head + '| J01 | 测试 | G1 | 人读 | md 六、教学过程 |' + NL)))
    _ok('台账：逐 G 对照当前通过', not cs.ledger_gate_problems())
    _s00 = cs._gate_section('references/00-入口路由.md', '## 1. ', '## 2. ')
    _ssk = cs._gate_section('SKILL.md', '### 3.1 ', '### 3.2 ')
    _bad00 = (_s00 or '').replace('J01', 'J98', 1)
    _ok('台账：把 J01 从 G1 挪走能抓出', bool(cs.ledger_gate_problems(route_section=_bad00, skill_section=_ssk)))


def render_tests(root):
    print('===== build_board_png.py 渲染 =====')
    sys.path.insert(0, os.path.join(SKILL_DIR, 'scripts'))
    try:
        import hashlib
        import build_board_png as bb
        Image, _, _ = bb._pillow()
    except Exception as e:
        print('[SKIP] 渲染测试：%s' % e)
        return
    d = os.path.join(root, 'render')
    os.makedirs(d, exist_ok=True)
    SCREEN = (231, 234, 236)
    DASH = (198, 202, 196)
    F = BT * 3

    def render(name, text):
        out = os.path.join(d, name)
        shutil.rmtree(out, ignore_errors=True)
        p = os.path.join(d, name + '.md')
        open(p, 'w', encoding='utf-8').write(text)
        r = bb.render_boards(p, out)
        return r[0]['path'] if r else ''

    # ① 缩进保真
    lines = ['## 左板', '一、电阻', '    判据：导体本身的性质']
    blk = bb.parse_block(lines)
    _ok('渲染① 缩进保真：行首空格不被吃掉（4 空格＝2 级）',
        blk['panels'][0]['lines'] == lines[1:] and bb.line_indent(lines[2]) == 2)

    # ② 板头去括号
    _ok('渲染② 板头去括号：板1（主板）→左板、板2（副板）→右板',
        bb.head_label('板1（主板）') == '左板' and bb.head_label('板2（副板）') == '右板'
        and bb.head_label('左板') == '左板' and bb.head_label('右板') == '右板')

    body = '一、电阻' + NL + '    判据：导体本身的性质' + NL
    two = F + 'board' + NL + '# 板书' + NL + '## 左板' + NL + body + '## 右板' + NL + '三、导电性' + NL + F + NL
    p2 = render('two', two)
    img = Image.open(p2).convert('RGB')

    def row_runs(im, y):
        runs, cur, start = [], None, 0
        for x in range(im.width):
            px = im.getpixel((x, y))
            if px != cur:
                if cur is not None:
                    runs.append((cur, start, x - 1))
                cur, start = px, x
        runs.append((cur, start, im.width - 1))
        return runs

    # ③ 布局 1:2:1（板头灰字会把底色断成几段，取第一条完整行）
    ok3 = False
    for y in range(100, img.height - 10):
        rs = row_runs(img, y)
        screen = [r for r in rs if r[0] == SCREEN]
        boards = [r for r in rs if r[0] == bb.BG]
        if not screen or len(boards) < 2:
            continue
        sw = screen[0][2] - screen[0][1] + 1
        bw = boards[0][2] - boards[0][1] + 1
        if bw < 100:
            continue
        ok3 = abs(sw - 2 * bw) <= 4 and img.width >= 1200
        break
    _ok('渲染③ 布局 1:2:1：屏幕宽＝板宽×2，总宽 ≥1200 px', ok3, '  总宽=%d' % img.width)

    # ④ 单块：右槽虚线空框，总宽不变
    one = F + 'board' + NL + '# 板书' + NL + '## 左板' + NL + body + F + NL
    img1 = Image.open(render('one', one)).convert('RGB')
    cmap = dict((c, n) for n, c in img1.crop((img1.width // 2, 90, img1.width, img1.height)).getcolors(1 << 24))
    _ok('渲染④ 单块：右槽画虚线空框，总宽与双块相同',
        img1.width == img.width and cmap.get(DASH, 0) > 20 and cmap.get(bb.BG, 0) == 0,
        '  宽=%d/%d' % (img1.width, img.width))

    # ⑤ 缩进真的动像素
    pa = render('ind0', F + 'board' + NL + '## 左板' + NL + '判据：导体本身的性质' + NL + F + NL)
    pb = render('ind1', F + 'board' + NL + '## 左板' + NL + '  判据：导体本身的性质' + NL + F + NL)
    ha = hashlib.sha256(open(pa, 'rb').read()).hexdigest()
    hb = hashlib.sha256(open(pb, 'rb').read()).hexdigest()
    _ok('渲染⑤ 缩进真的动像素：同一行加 2 空格，哈希不同', ha != hb)

    # ⑥ {框|…}
    _ok('渲染⑥ {框|…} 解析成 box 记号', bb.segs('{框|看下不看上}') == [('box', '看下不看上')])

    # ⑦ 图位算 3 行（与 check_lesson 同一口径）
    sys.path.insert(0, os.path.join(SKILL_DIR, 'scripts'))
    import check_lesson as cl
    _ok('渲染⑦ 图位 [图：…] 折算 3 行',
        cl.board_unit_stats(['一、电阻', '[图：电路图]'])[0] == 4)

    # ⑧ 表格两行能渲染，尺寸与普通行不同
    tab = F + 'board' + NL + '## 左板' + NL + '|串联|并联|' + NL + '|电流相同|电压相等|' + NL + F + NL
    plain = F + 'board' + NL + '## 左板' + NL + '串联、并联 电流相同 电压相等' + NL + F + NL
    it = Image.open(render('tab', tab))
    ip = Image.open(render('plain', plain))
    _ok('渲染⑧ 表格两行能渲染，尺寸与普通行不同', it.size != ip.size,
        '  表格=%s 普通=%s' % (it.size, ip.size))

    # ⑨ 表格按自身行数计入 8 行上限（1 行标题 + 2 行表 = 3 行）
    _ok('渲染⑨ 表格按自身行数计入行数上限',
        cl.board_unit_stats(['二、器材', '|甲|乙|', '|丙|丁|'])[0] == 3)

    # ⑩ 记号行里的 | 不算表格（{框|R＝U/I} 别被当成表格判错）
    _ok('渲染⑩ {框|…} 里的竖线不当成表格',
        cl.board_unit_stats(['{框|R＝U/I}']) == (1, []))

    # ⑪ 行首「+ 」＝课堂当场生成：解析时打标记，标记不进板面
    blk2 = bb.parse_block(['## 左板', '+ 判据：导体本身的性质', '- 一、电阻'])
    _ok('渲染⑪ 行首 + 解析成课堂当场生成、标记不进板面',
        blk2['panels'][0]['gen'] == [True, False]
        and blk2['panels'][0]['lines'] == ['判据：导体本身的性质', '一、电阻'])

    # ⑫ 有 + 与没 + 的板书图不是同一张（淡黄竖条真的画上去了）
    g1 = F + 'board' + NL + '## 左板' + NL + '+ 判据：导体本身的性质' + NL + F + NL
    g0 = F + 'board' + NL + '## 左板' + NL + '判据：导体本身的性质' + NL + F + NL
    h1 = hashlib.sha256(open(render('gen1', g1), 'rb').read()).hexdigest()
    h0 = hashlib.sha256(open(render('gen0', g0), 'rb').read()).hexdigest()
    _ok('渲染⑫ 带 + 的板书图画了淡黄竖条（与不带 + 的不同）', h1 != h0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workspace', default=os.environ.get('JIAOAN_WORKSPACE') or 'D:/dsh-workspace/DSH工作台')
    a = ap.parse_args()
    root = tempfile.mkdtemp(prefix='jiaoan_tests_')
    try:
        research_tests(root)
        lesson_tests(root, a.workspace)
        extract_tests(root)
        contract_tests(root)
        consistency_tests(root)
        structure_tests()
        render_tests(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print('')
    if FAILS:
        print('结果：%d 个样本未达预期：%s' % (len(FAILS), '，'.join(FAILS)))
        return 1
    print('结果：全部样本判定符合预期')
    return 0


if __name__ == '__main__':
    sys.exit(main())
