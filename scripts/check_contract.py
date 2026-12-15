#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_contract.py — 课时契约格式校验（L1，写正文前跑，纯标准库）。

用法：
  python3 scripts/check_contract.py 课时契约.json [--md 详案.md] [--strict]

10 项（每项带连续「第N项」，供自检回报引用；失败不影响其余项，一次报全）：
  1. 必填齐：旧版六组 15 键；带 lesson_type 的新版 19 键（无 sources，增 5 个新版键）；
  2. 枚举合法：experiment_mode、dimension、kind、type、level、lesson_type、research_evidence 的 aspect／decision、新教师补丁 type 等只能取词表里的值；
  3. 课时长度 20—60 分钟；
  4. segments 的 minutes 之和＝duration_min；
  5. segments 3—12 条；
  6. 板书上限：count 1—2、max_lines ≤8、max_chars ≤14；type 可缺省，写了须是六种版式之一；
  7. 新版查 research_evidence：aspect／question／finding／source／date／decision／usage 齐全，日期格式正确；旧版查 sources 的 url／fetched_date／sha256_16 格式；
  8. objectives 四个维度每维至少 1 条、text 非空；不卡条数、不卡单句字数；
  9. 新版查：每段 purpose、deck_pages；focus_points 八字段齐且 segment 在 segments 里；evaluation_evidence 四维各至少 1 条并落到已有环节；new_teacher_notes 类型合法（可为空）且字段、环节齐。旧版查 sources≥3 且教案／课件／练习各 1；
  10. version_tag 与文件名一致（只在 --strict 时判，给 --md 或 --name 取文件名）。

新版字段（2026-12-16；旧版无 lesson_type 继续按旧规则验，不强制补新版字段）：
  顶层  lesson_type 新授课/复习课
        research_evidence[{aspect, question, finding, source, date, decision, usage}]
        focus_points[{kind 重点/难点, point, why, bottleneck, segment, deck_pages, breakthrough, success_check}]
        evaluation_evidence[{dimension, look_for, student_task, segment, deck_pages}]
        new_teacher_notes[{type, risk, manifestation, fix, segment, deck_pages, basis}]（可为空列表）
  流程  segments[{name, minutes, kind, purpose, deck_pages}]；purpose 是这段时间做什么，deck_pages 是此环节用页（不用课件写 []）
  aspect 词表：重难点 / 易错易混易漏 / 一线突破法 / 时间与详略 / 学生参与 / 板书参考 / 课时常见安排
  decision 词表：采用 / 不采用 / 待定 / 没找到
  新教师补丁 type：错讲 / 漏讲 / 讲不明白 / 不形象具体易懂 / 不能让学生产生兴趣
  旧版字段：身份、目标、流程、板书、材料、来源六组（sources[{url, fetched_date, type, level, sha256_16}]）
 完整定义见 schemas/lesson.schema.json；新版样例见 schemas/example.lesson.json（旧版兼容路径仍保留）。

退出码：0＝10 项全过；1＝有失败项。
"""
import argparse
import json
import os
import re
import sys

REQUIRED = ['id', 'chapter', 'section', 'title', 'textbook', 'duration_min',
            'experiment_mode', 'version_tag', 'draft', 'objectives', 'segments',
            'boards', 'student_sheets', 'deck_pages', 'sources']
MODES = ['仅多媒体', '教师演示实验', '不涉及实验']
DIMS = ['物理观念', '科学思维', '科学探究', '科学态度与责任']
KINDS = ['导入', '新授', '实验', '练习', '小结', '作业', '讲评']
TYPES = ['教案', '课件', '练习', '导学案', '板书', '视频', '文献', '其他']
BOARD_TYPES = ['提纲', '表格', '图解', '流程', '对比', '综合']
LEVELS = ['甲', '乙', '丙']
ID_RE = re.compile(r'^[0-9]+\.[0-9]+-(第[0-9]+课时|1课时|练习课)$')
SEC_RE = re.compile(r'^[0-9]+\.[0-9]+$')
URL_RE = re.compile(r'^https?://\S+$')
DATE_RE = re.compile(r'^[0-9]{4}-?[0-9]{2}-?[0-9]{2}$')
SHA_RE = re.compile(r'^[0-9a-f]{16}$')

LESSON_TYPES = ['新授课', '复习课']
RESEARCH_ASPECTS = ['重难点', '易错易混易漏', '一线突破法', '时间与详略', '学生参与', '板书参考', '课时常见安排']
DECISIONS = ['采用', '不采用', '待定', '没找到']
PITFALL_TYPES = ['错讲', '漏讲', '讲不明白', '不形象具体易懂', '不能让学生产生兴趣']
V2_NEW_KEYS = ['lesson_type', 'research_evidence', 'focus_points', 'evaluation_evidence', 'new_teacher_notes']
REQUIRED_V2 = [k for k in REQUIRED if k != 'sources'] + V2_NEW_KEYS

RESULTS = []
NO = [0]


def item(name, ok, detail=''):
    NO[0] += 1
    RESULTS.append((name, ok))
    print('  [%s] 第%d项 %s%s' % ('PASS' if ok else 'FAIL', NO[0], name,
                                 ('  ' + detail) if detail else ''))


def brief(v, limit=60):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= limit else s[:limit] + '…'


def as_list(d, key):
    v = d.get(key)
    return v if isinstance(v, list) else []


def as_dict(d, key):
    v = d.get(key)
    return v if isinstance(v, dict) else {}


def nonempty(v):
    return isinstance(v, str) and bool(v.strip())


def page_list_ok(v):
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


def is_v2(d):
    return isinstance(d, dict) and 'lesson_type' in d


def check(d, name=None, strict=False):
    # 1 必填齐（旧六组 15 键；带 lesson_type 的新版 19 键）
    v2 = is_v2(d)
    required = REQUIRED_V2 if v2 else REQUIRED
    missing = [k for k in required if k not in d]
    item('必填齐', not missing,
         '缺：' + '、'.join(missing) if missing else ('新版必填键 %d 个都在' % len(required) if v2 else '15 个必填键都在'))

    # 2 枚举合法
    bad = []
    if d.get('experiment_mode') not in MODES:
        bad.append('experiment_mode=%s' % brief(d.get('experiment_mode')))
    for i, o in enumerate(as_list(d, 'objectives')):
        if not isinstance(o, dict) or o.get('dimension') not in DIMS:
            bad.append('objectives[%d].dimension=%s' % (i, brief((o or {}).get('dimension'))))
    lt = d.get('lesson_type')
    if lt is not None and lt not in LESSON_TYPES:
        bad.append('lesson_type=%s' % brief(lt))
    for i, s in enumerate(as_list(d, 'segments')):
        if not isinstance(s, dict) or s.get('kind') not in KINDS:
            bad.append('segments[%d].kind=%s' % (i, brief((s or {}).get('kind'))))
    for i, ev in enumerate(as_list(d, 'research_evidence')):
        if not isinstance(ev, dict):
            continue
        if ev.get('aspect') not in RESEARCH_ASPECTS:
            bad.append('research_evidence[%d].aspect=%s' % (i, brief(ev.get('aspect'))))
        if ev.get('decision') not in DECISIONS:
            bad.append('research_evidence[%d].decision=%s' % (i, brief(ev.get('decision'))))
    for i, note in enumerate(as_list(d, 'new_teacher_notes')):
        if isinstance(note, dict) and note.get('type') not in PITFALL_TYPES:
            bad.append('new_teacher_notes[%d].type=%s' % (i, brief(note.get('type'))))
    for i, s in enumerate(as_list(d, 'sources')):
        if not isinstance(s, dict) or s.get('type') not in TYPES:
            bad.append('sources[%d].type=%s' % (i, brief((s or {}).get('type'))))
        if not isinstance(s, dict) or s.get('level') not in LEVELS:
            bad.append('sources[%d].level=%s' % (i, brief((s or {}).get('level'))))
    item('枚举合法', not bad,
         '；'.join(bad[:6]) + ('…' if len(bad) > 6 else '') if bad else
         '全部枚举值均在词表内')

    # 3 课时长度
    dur = d.get('duration_min')
    ok3 = isinstance(dur, int) and not isinstance(dur, bool) and 20 <= dur <= 60
    item('课时 20—60 分钟', ok3, '当前 %s' % brief(dur))

    # 4 用时求和
    segs = [s for s in as_list(d, 'segments') if isinstance(s, dict)]
    mins = [s.get('minutes') for s in segs]
    ok4 = (all(isinstance(m, int) and not isinstance(m, bool) for m in mins)
           and isinstance(dur, int) and sum(mins) == dur)
    item('用时求和＝课时', ok4,
         'segments 合计 %s，duration_min %s' % (sum(mins) if all(
             isinstance(m, int) and not isinstance(m, bool) for m in mins) else '有非整数分钟', dur))

    # 5 segments 条数
    n = len(segs)
    item('segments 3—12 条', 3 <= n <= 12, '当前 %d 条' % n)

    # 6 板书上限
    b = as_dict(d, 'boards')
    cnt, ml, mc = b.get('count'), b.get('max_lines'), b.get('max_chars')
    btype = b.get('type')
    ssrc = b.get('style_source')
    ok6 = (isinstance(cnt, int) and 1 <= cnt <= 2 and
           isinstance(ml, int) and 1 <= ml <= 8 and
           isinstance(mc, int) and 1 <= mc <= 14 and
           (btype is None or btype in BOARD_TYPES) and
           (ssrc is None or (isinstance(ssrc, str) and bool(ssrc.strip()))))
    item('板书上限', ok6,
         'count=%s max_lines=%s max_chars=%s type=%s style_source=%s（上限 2／8／14；type 与 style_source 可缺省，填了不能是空串）'
         % (brief(cnt), brief(ml), brief(mc), brief(btype), brief(ssrc)))

    # 7 调研证据（新版）／旧 sources 字段格式（兼容旧稿）
    if v2:
        evs = as_list(d, 'research_evidence')
        bad7 = []
        if not evs:
            bad7.append('research_evidence 为空')
        need7 = ('aspect', 'question', 'finding', 'source', 'date', 'decision', 'usage')
        for i, ev in enumerate(evs):
            if not isinstance(ev, dict):
                bad7.append('research_evidence[%d] 不是对象' % i)
                continue
            for k in need7:
                if not nonempty(ev.get(k)):
                    bad7.append('research_evidence[%d].%s 空或缺失' % (i, k))
            if ev.get('aspect') and ev.get('aspect') not in RESEARCH_ASPECTS:
                bad7.append('research_evidence[%d].aspect=%s' % (i, brief(ev.get('aspect'))))
            if ev.get('decision') and ev.get('decision') not in DECISIONS:
                bad7.append('research_evidence[%d].decision=%s' % (i, brief(ev.get('decision'))))
            if nonempty(ev.get('date')) and not DATE_RE.match(str(ev.get('date'))):
                bad7.append('research_evidence[%d].date=%s' % (i, brief(ev.get('date'))))
        item('调研证据记录', not bad7,
             '；'.join(bad7[:6]) + ('…' if len(bad7) > 6 else '') if bad7 else
             '%d 条记录：aspect／question／finding／source／date／decision／usage 齐全' % len(evs))
    else:
        bad7 = []
        for i, s in enumerate(as_list(d, 'sources')):
            if not isinstance(s, dict):
                bad7.append('sources[%d] 不是对象' % i)
                continue
            if not URL_RE.match(str(s.get('url', ''))):
                bad7.append('sources[%d].url=%s' % (i, brief(s.get('url'))))
            if not DATE_RE.match(str(s.get('fetched_date', ''))):
                bad7.append('sources[%d].fetched_date=%s' % (i, brief(s.get('fetched_date'))))
            if not SHA_RE.match(str(s.get('sha256_16', ''))):
                bad7.append('sources[%d].sha256_16=%s' % (i, brief(s.get('sha256_16'))))
        item('sources 字段格式', not bad7,
             '；'.join(bad7[:6]) + ('…' if len(bad7) > 6 else '') if bad7 else
             'url／fetched_date／sha256_16 格式均合规')

    # 8 objectives 四维齐全（不卡句数字数；用户第4步确认）
    objs = [o for o in as_list(d, 'objectives') if isinstance(o, dict)]
    dims = [o.get('dimension') for o in objs]
    missing_dims = [x for x in DIMS if x not in dims]
    empty = [i for i, o in enumerate(objs) if not str(o.get('text', '')).strip()]
    ok8 = not missing_dims and not empty
    detail8 = []
    if missing_dims:
        detail8.append('缺维度：' + '、'.join(missing_dims))
    if empty:
        detail8.append('空 text：objectives[%d]' % empty[0])
    if not objs:
        detail8.append('objectives 为空')
    item('objectives 四维齐全', ok8, '；'.join(detail8) if detail8 else
         '四维齐全、text 非空；不卡条数、不卡单句字数')

    # 9 新版：明细完整且都落到已有环节；旧版：sources 覆盖
    if v2:
        bad9 = []
        seg_names = [str(x.get('name')) for x in segs if isinstance(x, dict)]
        for i, sg in enumerate(segs):
            if not isinstance(sg, dict):
                continue
            if not nonempty(sg.get('purpose')):
                bad9.append('segments[%d].purpose 空或缺失' % i)
            if not page_list_ok(sg.get('deck_pages')):
                bad9.append('segments[%d].deck_pages 须为字符串列表（不用课件写 []）' % i)
        fps = as_list(d, 'focus_points')
        if not fps:
            bad9.append('focus_points 为空')
        for i, fp in enumerate(fps):
            if not isinstance(fp, dict):
                bad9.append('focus_points[%d] 不是对象' % i)
                continue
            for k in ('kind', 'point', 'why', 'bottleneck', 'segment', 'breakthrough', 'success_check'):
                if not nonempty(fp.get(k)):
                    bad9.append('focus_points[%d].%s 空或缺失' % (i, k))
            if fp.get('kind') not in ('重点', '难点'):
                bad9.append('focus_points[%d].kind=%s' % (i, brief(fp.get('kind'))))
            if nonempty(fp.get('segment')) and fp.get('segment') not in seg_names:
                bad9.append('focus_points[%d].segment 不在 segments' % i)
            if not page_list_ok(fp.get('deck_pages')):
                bad9.append('focus_points[%d].deck_pages 须为字符串列表' % i)
        evals = as_list(d, 'evaluation_evidence')
        got_dims = set()
        for i, evd in enumerate(evals):
            if not isinstance(evd, dict):
                bad9.append('evaluation_evidence[%d] 不是对象' % i)
                continue
            for k in ('dimension', 'look_for', 'student_task', 'segment'):
                if not nonempty(evd.get(k)):
                    bad9.append('evaluation_evidence[%d].%s 空或缺失' % (i, k))
            if evd.get('dimension') not in DIMS:
                bad9.append('evaluation_evidence[%d].dimension=%s' % (i, brief(evd.get('dimension'))))
            else:
                got_dims.add(evd.get('dimension'))
            if nonempty(evd.get('segment')) and evd.get('segment') not in seg_names:
                bad9.append('evaluation_evidence[%d].segment 不在 segments' % i)
            if not page_list_ok(evd.get('deck_pages')):
                bad9.append('evaluation_evidence[%d].deck_pages 须为字符串列表' % i)
        lack_dims = [x for x in DIMS if x not in got_dims]
        if lack_dims:
            bad9.append('评价证据缺维度：' + '、'.join(lack_dims))
        notes = d.get('new_teacher_notes')
        if not isinstance(notes, list):
            bad9.append('new_teacher_notes 须为列表（可为空）')
        else:
            for i, note in enumerate(notes):
                if not isinstance(note, dict):
                    bad9.append('new_teacher_notes[%d] 不是对象' % i)
                    continue
                for k in ('type', 'risk', 'manifestation', 'fix', 'segment', 'basis'):
                    if not nonempty(note.get(k)):
                        bad9.append('new_teacher_notes[%d].%s 空或缺失' % (i, k))
                if note.get('type') not in PITFALL_TYPES:
                    bad9.append('new_teacher_notes[%d].type=%s' % (i, brief(note.get('type'))))
                if nonempty(note.get('segment')) and note.get('segment') not in seg_names:
                    bad9.append('new_teacher_notes[%d].segment 不在 segments' % i)
                if not page_list_ok(note.get('deck_pages')):
                    bad9.append('new_teacher_notes[%d].deck_pages 须为字符串列表' % i)
        item('教学明细与环节对应', not bad9,
             '；'.join(bad9[:6]) + ('…' if len(bad9) > 6 else '') if bad9 else
             '重难点%d条、评价%d条四维齐、新教师补丁%d条；环节目的与课件页齐' % (
                 len(fps), len(evals), len(as_list(d, 'new_teacher_notes'))))
    else:
        srcs = [s for s in as_list(d, 'sources') if isinstance(s, dict)]
        have = set(s.get('type') for s in srcs)
        lack = [t for t in ('教案', '课件', '练习') if t not in have]
        ok9 = len(srcs) >= 3 and not lack
        item('sources ≥3 且教案/课件/练习各 1', ok9,
             '当前 %d 条，类型 %s；缺 %s' % (len(srcs), '、'.join(sorted(x for x in have if x)),
                                             '、'.join(lack) if lack else '无'))

    # 10 version_tag 与文件名一致（--strict 才判）
    if not strict:
        NO[0] += 1
        RESULTS.append(('version_tag 与文件名一致', True))
        print('  [SKIP] 第%d项 version_tag 与文件名一致（未给 --strict）' % NO[0])
    else:
        tag = str(d.get('version_tag', ''))
        sec = str(d.get('section', ''))
        title = str(d.get('title', ''))
        want = sec + title + '-' + tag
        if name:
            base = os.path.basename(name)
            base = re.sub(r'\.(md|docx)$', '', base)
            ok10 = base == want
            detail10 = '文件名 %s，契约拼出 %s' % (base, want)
        else:
            ok10, detail10 = False, '给了 --strict 却没给 --md/--name，无法比对文件名'
        item('version_tag 与文件名一致', ok10, detail10)


def main():
    ap = argparse.ArgumentParser(
        description='课时契约格式校验（L1）：10 项，写正文前跑。',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''字段词表：
  旧版必填 15 键：id chapter section title textbook duration_min experiment_mode
             version_tag draft objectives segments boards student_sheets deck_pages sources
  新版（带 lesson_type）必填 19 键：上述去掉 sources，再加 lesson_type research_evidence
             focus_points evaluation_evidence new_teacher_notes
  lesson_type：新授课 / 复习课
  experiment_mode：仅多媒体 / 教师演示实验 / 不涉及实验
  objectives.dimension：物理观念 / 科学思维 / 科学探究 / 科学态度与责任
  segments.kind：导入 / 新授 / 实验 / 练习 / 小结 / 作业 / 讲评
  segments[].purpose：这段时间做什么（新版必填）
  segments[].deck_pages：此环节用哪些页，不用课件写 []（新版必填）
  focus_points[].kind：重点 / 难点
  evaluation_evidence[].dimension：四维之一，四维各至少 1 条
  new_teacher_notes[].type：错讲 / 漏讲 / 讲不明白 / 不形象具体易懂 / 不能让学生产生兴趣
  research_evidence[].aspect：重难点 / 易错易混易漏 / 一线突破法 / 时间与详略 / 学生参与 / 板书参考 / 课时常见安排
  research_evidence[].decision：采用 / 不采用 / 待定 / 没找到
  旧 sources.type：教案 / 课件 / 练习 / 导学案 / 板书 / 视频 / 文献 / 其他；level：甲 / 乙 / 丙

新版样例见 schemas/example.lesson.json。带 lesson_type 的走新版 19 键与逐项明细；
没带 lesson_type 的旧文件按原六组 15 键、sources≥3 验，不要求补新字段。
''')
    ap.add_argument('contract', help='课时契约 JSON 路径')
    ap.add_argument('--md', help='对应详案 md/docx 路径，--strict 时用来比对文件名')
    ap.add_argument('--name', help='只给文件名同样可，--strict 时用')
    ap.add_argument('--strict', action='store_true', help='启用第 10 项（文件名比对）')
    ns = ap.parse_args()

    try:
        with open(ns.contract, encoding='utf-8') as f:
            d = json.load(f)
    except Exception as e:
        print('  [FAIL] 契约读不了：%s（%s）' % (ns.contract, e))
        print('\n结果：10 项，失败 1 项')
        return 1
    if not isinstance(d, dict):
        print('  [FAIL] 契约顶层必须是对象，当前是 %s' % type(d).__name__)
        print('\n结果：10 项，失败 1 项')
        return 1

    print('== %s ==' % os.path.basename(ns.contract))
    check(d, name=ns.md or ns.name, strict=ns.strict)
    failed = [n for n, ok in RESULTS if not ok]
    print('\n结果：%d 项，失败 %d 项' % (len(RESULTS), len(failed)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
