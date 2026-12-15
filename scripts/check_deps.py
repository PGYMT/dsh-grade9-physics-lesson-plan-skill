#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_deps.py — 教案技能依赖自检与自举（v1.2，2026-10-27）。

用法：
  python check_deps.py --workspace DIR [--install | --sync-dist]
工作区：用 --workspace 或环境变量 JIAOAN_WORKSPACE 指定（本机 D:/dsh-workspace/DSH工作台）。
环境变量：WSL_WINDOWS_ROOT（盘符根，Windows 默认 C:/、WSL 为 /mnt/c）、DSH_HOME（默认 ~/.dsh）。
退出码：0＝必需项全就绪；1＝有必需项缺失。无网络时只报缺，不尝试联网。
"""
import argparse, glob, os, shutil, subprocess, sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WS = os.environ.get('JIAOAN_WORKSPACE') or ''
if os.name == 'nt':
    WIN_ROOT = os.environ.get('WSL_WINDOWS_ROOT') or (os.environ.get('SystemDrive', 'C:') + '/')
else:
    WIN_ROOT = os.environ.get('WSL_WINDOWS_ROOT') or ('/mnt/c' if os.path.isdir('/mnt/c') else '')
DSH_HOME = os.environ.get('DSH_HOME') or os.path.expanduser('~/.dsh')
DIST = os.path.join(SKILL_DIR, 'scripts', 'dist')

# 技能内核心脚本：住在 scripts/ 下，另在 dist/ 留逐字节副本（v9.0.0 收编 docx 脚本后新增）
SKILL_SCRIPTS = {
    'build_docx.py': 'md→docx 主脚本（板书图/旁批白名单/Word过滤/信息头/页脚/生成信息块）',
    'build_board_png.py': 'board 围栏渲染板书 PNG（build_docx.py 直接调用）',
}

# 工作区脚本清单：相对路径 -> 用途
WS_SCRIPTS = {
    '工具与方案/教程与脚本/build_board_png.py': 'board 围栏渲染板书 PNG（技能 scripts/build_board_png.py 的逐字投影）',
    '工具与方案/教程与脚本/extract_enbx.py': '解包 .enbx：文本/动画/素材/视频信息',
    '工具与方案/教程与脚本/build_lesson_prompt.py': '由 01+02+06 生成工作区提示词与 03/05 可读版',
    '工具与方案/教程与脚本/extract_video_frames.py': '课件视频抽帧与封面',
    '工具与方案/教程与脚本/build_enbx_native_pages.py': '给 .enbx 副本加原生页',
    '工具与方案/教程与脚本/enbx_add_pages.py': '通用 .enbx 加页：中间插页 + 字号/高度自检',
    '工具与方案/教程与脚本/enbx_verify2.ps1': 'Windows 侧打开/跳页/截图',
    '工具与方案/教程与脚本/enbx_shot_ocr.py': '截图 OCR 机器层比对',
    '工具与方案/教程与脚本/expected_pages.json': '课件验证预期清单',
}

def ok(m, extra=''): print('  [OK] ' + m + (('  ' + extra) if extra else ''))
def bad(m, fix=''): print('  [缺] ' + m + (('  -> ' + fix) if fix else ''))
def cmd_ok(cmd):
    try:
        return subprocess.run(cmd, capture_output=True).returncode == 0
    except Exception:
        return False

def pillow_state(ws):
    try:
        from PIL import Image  # noqa: F401
        return True, '系统 Pillow 可用'
    except Exception:
        pass
    tag = 'cp%d%d' % sys.version_info[:2]
    pats = [os.path.join(ws, '工具与方案/教程与脚本/vendor', 'pillow-*-%s-*.whl' % tag),
            os.path.join(SKILL_DIR, 'scripts', 'vendor', 'pillow-*-%s-*.whl' % tag)]
    for p in pats:
        for f in glob.glob(p):
            return True, 'vendor wheel 可用：' + os.path.basename(f)
    if shutil.which('uv'):
        hint = 'uv pip install pillow'
    else:
        hint = 'python -m pip install pillow'
    return False, hint + '；或把匹配 cp3NN 的 wheel 放进工作区 工具与方案/教程与脚本/vendor/'

def font_paths():
    paths = []
    if WIN_ROOT:
        paths += [os.path.join(WIN_ROOT, 'Windows/Fonts/simkai.ttf'),
                  os.path.join(WIN_ROOT, 'Windows/Fonts/simhei.ttf')]
    paths += [os.path.expanduser('~/.fonts/NotoSansCJK-Regular.ttc'),
              '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
              '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc']
    return paths

def powershell_path():
    for name in ('powershell.exe', 'powershell'):
        p = shutil.which(name)
        if p:
            return p
    if WIN_ROOT:
        p = os.path.join(WIN_ROOT, 'Windows/System32/WindowsPowerShell/v1.0/powershell.exe')
        if os.path.exists(p):
            return p
    return ''

def check(ws):
    missing = []
    print('== Python 与库 ==')
    print('  Python %s' % sys.version.split()[0])
    pil, note = pillow_state(ws)
    (ok if pil else bad)('Pillow（板书渲染）', note)
    if not pil: missing.append('Pillow')
    print('== 外部命令（可选） ==')
    for c, why in [('ffmpeg', '视频抽帧'), ('ffprobe', '读取视频时长/分辨率'), ('tesseract', '截图 OCR')]:
        (ok if shutil.which(c) else bad)('%s（%s）' % (c, why))
    print('== 字体 ==')
    fonts = font_paths()
    (ok if any(os.path.exists(f) for f in fonts) else bad)('中文字体（simkai/simhei 或 Noto）')
    print('== 工作区脚本 ==')
    ws_missing = []
    for rel, why in WS_SCRIPTS.items():
        p = os.path.join(ws, rel)
        if os.path.exists(p):
            ok(rel)
        else:
            bad('%s（%s）' % (rel, why), 'python %s --install' % os.path.abspath(__file__))
            ws_missing.append(rel)
    print('== 仅 Windows（课件核对用） ==')
    ps = powershell_path()
    (ok if ps else bad)('PowerShell', ps)
    print('== 交叉依赖 ==')
    for p in [os.path.join(DSH_HOME, 'skills/auto-organize-work-files/scripts/organize.py'),
              os.path.join(DSH_HOME, 'skills/auto-organize-work-files/scripts/skill_link.py'),
              os.path.join(DSH_HOME, 'skills/auto-organize-work-files/scripts/sync_checklist.py'),
              os.path.join(SKILL_DIR, 'SKILL.md')]:
        (ok if os.path.exists(p) else bad)(p)
    print('== 技能内核心脚本（docx 链路，另存 dist 副本） ==')
    for s, why in SKILL_SCRIPTS.items():
        p = os.path.join(SKILL_DIR, 'scripts', s)
        if not os.path.exists(p):
            bad(p)
            missing.append(s)
            continue
        ok('%s（%s）' % (s, why))
        if os.path.exists(os.path.join(DIST, s)):
            ok('dist/' + s)
        else:
            bad('dist/' + s, 'python %s --sync-dist' % os.path.abspath(__file__))
            missing.append('dist/' + s)
    print('== 技能脚本（进 scripts/，不进 dist） ==')
    for s in ['check_research.py', 'check_lesson.py']:
        p = os.path.join(SKILL_DIR, 'scripts', s)
        if os.path.exists(p):
            ok(s)
        else:
            bad(p)
            missing.append(s)
    return missing + ws_missing

def install(ws):
    n = 0
    for rel in WS_SCRIPTS:
        src = os.path.join(DIST, rel.replace('/', '__'))
        dst = os.path.join(ws, rel)
        if os.path.exists(dst) or not os.path.exists(src):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst); n += 1; print('  补齐 ' + rel)
    print('已补齐 %d 个' % n)

def sync_dist(ws):
    os.makedirs(DIST, exist_ok=True)
    want = set()
    n = 0
    for rel in WS_SCRIPTS:
        src = os.path.join(ws, rel)
        want.add(rel.replace('/', '__'))
        if not os.path.exists(src):
            continue
        shutil.copy2(src, os.path.join(DIST, rel.replace('/', '__'))); n += 1
    for s in SKILL_SCRIPTS:
        src = os.path.join(SKILL_DIR, 'scripts', s)
        want.add(s)
        if not os.path.exists(src):
            continue
        shutil.copy2(src, os.path.join(DIST, s)); n += 1
    for name in sorted(os.listdir(DIST)):
        if name not in want and os.path.isfile(os.path.join(DIST, name)):
            os.remove(os.path.join(DIST, name))
            print('  移除陈旧副本 ' + name)
    print('已同步 %d 个到 %s' % (n, DIST))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workspace', default=DEFAULT_WS)
    ap.add_argument('--install', action='store_true')
    ap.add_argument('--sync-dist', action='store_true')
    a = ap.parse_args()
    if not a.workspace:
        ap.error('请用 --workspace 或环境变量 JIAOAN_WORKSPACE 指定工作区（例如 D:/dsh-workspace/DSH工作台）')
    if a.sync_dist:
        sync_dist(a.workspace); return 0
    miss = check(a.workspace)
    if a.install:
        install(a.workspace)
        print('')
        print('== 安装后复检 ==')
        miss = check(a.workspace)
    print('')
    print('结果：必需项缺失 %d 项' % len(miss))
    return 1 if miss else 0

if __name__ == '__main__':
    sys.exit(main())
