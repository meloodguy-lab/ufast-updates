#!/usr/bin/python3 -I
"""Builds the ufast mouse-pointer theme (Xcursor) from small drawings.
gen.py OUT [PREVIEW]   writes OUT/index.theme, OUT/cursor.theme and OUT/cursors/*"""
import os, sys, math, subprocess, tempfile, shutil
OUT = sys.argv[1]
DARK0, DARK1, RIM, ACC, ACC2, RED = '#14505a', '#06171d', '#ffffff', '#58cfc5', '#9ff0e6', '#ff6b6b'
SIZES = (24, 32, 48, 64)
HEAD = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="32" height="32"><defs>
<linearGradient id="g" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="{DARK0}"/><stop offset="1" stop-color="{DARK1}"/></linearGradient>
<linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{ACC2}"/><stop offset="1" stop-color="{ACC}"/></linearGradient>
<filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="0.9"/></filter></defs>'''
def star(cx, cy, r, rot=0, fill='url(#a)', stroke=None, sw=0):
    # the eight-pointed star of two squares (khatam), ufast's own sign
    pts = []
    for k in range(16):
        ang = math.radians(rot + k * 22.5 - 90); rr = r if k % 2 == 0 else r * 0.62
        pts.append(f'{cx + rr * math.cos(ang):.2f},{cy + rr * math.sin(ang):.2f}')
    s = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else ''
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"{s}/>'
def shape(parts, rim=1.7, accent=''):
    """parts: svg elements without paint. Drawn as one body: shadow, white rim around the whole, dark body, then accent."""
    body = ''.join(parts)
    return (f'<g transform="translate(0.7,1.1)" filter="url(#sh)" opacity="0.45" fill="#000" stroke="#000" stroke-width="{rim * 2}" stroke-linejoin="round">{body}</g>'
            f'<g fill="{RIM}" stroke="{RIM}" stroke-width="{rim * 2}" stroke-linejoin="round" stroke-linecap="round">{body}</g>'
            f'<g fill="url(#g)" stroke="none">{body}</g>{accent}')
ARROW = '<path d="M5 3.5 L5 24.5 L10.2 19.6 L13.9 27.6 L17.4 26 L13.8 18.3 L21 18.1 Z"/>'
def arrow(extra=''): return shape([ARROW], accent=star(9.3, 15.2, 2.5) + extra)
def spinner(cx, cy, r, f, n):
    a = 360 * f / n; s = 45 * f / n
    arc0, arc1 = math.radians(a - 90), math.radians(a - 90 + 110)
    x0, y0, x1, y1 = cx + r * math.cos(arc0), cy + r * math.sin(arc0), cx + r * math.cos(arc1), cy + r * math.sin(arc1)
    return (f'<circle cx="{cx}" cy="{cy}" r="{r + 2.4}" fill="{RIM}"/><circle cx="{cx}" cy="{cy}" r="{r + 1.2}" fill="url(#g)"/>'
            f'<path d="M{x0:.2f} {y0:.2f} A{r} {r} 0 0 1 {x1:.2f} {y1:.2f}" fill="none" stroke="{ACC}" stroke-width="1.6" stroke-linecap="round"/>'
            + star(cx, cy, r * 0.62, s, fill=RIM))
def hand(fist=False):
    idx = '<rect x="10.2" y="10.6" width="4.2" height="9" rx="2.1"/>' if fist else '<rect x="10.2" y="2.6" width="4.2" height="15" rx="2.1"/>'
    parts = [idx, '<rect x="14.2" y="10.4" width="3.9" height="9" rx="1.95"/>', '<rect x="17.9" y="11.6" width="3.8" height="8.6" rx="1.9"/>',
             '<rect x="21.5" y="13.3" width="3.4" height="7.6" rx="1.7"/>', '<rect x="10.2" y="15" width="14.7" height="10.6" rx="4"/>',
             '<rect x="5.6" y="13.2" width="4" height="9.4" rx="2" transform="rotate(-38 9 20)"/>', '<rect x="12.2" y="22" width="11" height="6.4" rx="2.6"/>']
    return shape(parts, rim=1.5, accent=star(18.4, 21.2, 2.4))
def dbl(rot, w=5.6, k=5):
    p = f'<polygon points="-11,0 -{k},-{w} -{k},-1.8 {k},-1.8 {k},-{w} 11,0 {k},{w} {k},1.8 -{k},1.8 -{k},{w}"/>'
    return f'<g transform="translate(16 16) rotate({rot})">{p}</g>'
def resize(rot): return shape([dbl(rot)], rim=1.5, accent=f'<circle cx="16" cy="16" r="1.5" fill="{ACC}"/>')
def text():
    d = 'M12.5 6 Q16 6 16 8.5 Q16 6 19.5 6 M16 8.5 L16 23.5 M12.5 26 Q16 26 16 23.5 Q16 26 19.5 26 M13.5 16 L18.5 16'
    return (f'<path d="{d}" fill="none" stroke="#000" stroke-opacity=".45" stroke-width="4.6" stroke-linecap="round" transform="translate(.6 1)" filter="url(#sh)"/>'
            f'<path d="{d}" fill="none" stroke="{DARK1}" stroke-width="4.4" stroke-linecap="round"/><path d="{d}" fill="none" stroke="{RIM}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<circle cx="16" cy="16" r="1.2" fill="{ACC}"/>')
def cross():
    d = 'M16 4 L16 12.5 M16 19.5 L16 28 M4 16 L12.5 16 M19.5 16 L28 16'
    return (f'<path d="{d}" stroke="{DARK1}" stroke-width="4.2" stroke-linecap="round"/><path d="{d}" stroke="{RIM}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<circle cx="16" cy="16" r="2.6" fill="{DARK1}"/><circle cx="16" cy="16" r="1.4" fill="{ACC}"/>')
def nope():
    return (f'<circle cx="16" cy="16" r="10.5" fill="none" stroke="{RIM}" stroke-width="6.4"/><circle cx="16" cy="16" r="10.5" fill="none" stroke="{RED}" stroke-width="3.4"/>'
            f'<path d="M8.6 8.6 L23.4 23.4" stroke="{RIM}" stroke-width="6.4" stroke-linecap="round"/><path d="M8.6 8.6 L23.4 23.4" stroke="{RED}" stroke-width="3.4" stroke-linecap="round"/>')
N = 12
CURSORS = {  # name: (frames, hotspot in the 32 grid, delay ms)
    'left_ptr':   ([arrow()], (5, 3), 0),
    'hand2':      ([hand()], (12.3, 2.8), 0),
    'grabbing':   ([hand(True)], (16, 16), 0),
    'xterm':      ([text()], (16, 16), 0),
    'crosshair':  ([cross()], (16, 16), 0),
    'watch':      ([spinner(16, 16, 8, f, N) for f in range(N)], (16, 16), 60),
    'left_ptr_watch': ([arrow(spinner(23.5, 23.5, 4.6, f, N)) for f in range(N)], (5, 3), 60),
    'sb_h_double_arrow': ([resize(0)], (16, 16), 0),
    'sb_v_double_arrow': ([resize(90)], (16, 16), 0),
    'fd_double_arrow':   ([resize(45)], (16, 16), 0),
    'bd_double_arrow':   ([resize(-45)], (16, 16), 0),
    'fleur':      ([shape([dbl(0, 3.9, 6.6), dbl(90, 3.9, 6.6)], rim=1.3, accent=star(16, 16, 2.6))], (16, 16), 0),
    'crossed_circle': ([nope()], (16, 16), 0),
}
ALIAS = {
    'left_ptr': 'default arrow top_left_arrow x-cursor X_cursor context-menu copy alias question_arrow help whats_this left_arrow right_ptr dnd-none dnd-link dnd-ask link pirate draft_large draft_small',
    'hand2': 'hand1 hand pointer pointing_hand grab openhand e29285e634086352946a0e7090d73106 9d800788f1b08800ae810202380a0822 5aca4d189052212118709018842178c0 9141b49c8149039304290b508d208c40',
    'grabbing': 'closedhand dnd-move dnd-copy 208530c400c041818281048008011002 fcf21c00b30f7e3f83fe0dfd12e71cff',
    'xterm': 'text ibeam vertical-text',
    'crosshair': 'cross tcross cell plus color-picker target dotbox zoom-in zoom-out',
    'watch': 'wait clock',
    'left_ptr_watch': 'progress half-busy 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599 00000000000000020006000e7e9ffc3f',
    'sb_h_double_arrow': 'ew-resize col-resize h_double_arrow size_hor left_side right_side e-resize w-resize split_h sb_left_arrow sb_right_arrow 028006030e0e7ebffc7f7070c0600140 14fef782d02440884392942c11205230',
    'sb_v_double_arrow': 'ns-resize row-resize v_double_arrow size_ver top_side bottom_side n-resize s-resize split_v double_arrow sb_up_arrow sb_down_arrow 00008160000006810000408080010102 2870a09082c103050810ffdffffe0204',
    'fd_double_arrow': 'nwse-resize size_fdiag top_left_corner bottom_right_corner nw-resize se-resize ul_angle lr_angle c7088f0f3e6c8088236ef8e1e3e70000',
    'bd_double_arrow': 'nesw-resize size_bdiag top_right_corner bottom_left_corner ne-resize sw-resize ur_angle ll_angle fcf1c3c7cd4491d801f1e1c78f100000',
    'fleur': 'move all-scroll size_all 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f',
    'crossed_circle': 'not-allowed circle no-drop forbidden 03b6e0fcb3499374a867c041f52298f0',
}
if os.path.exists(OUT): shutil.rmtree(OUT)
os.makedirs(OUT + '/cursors')
open(OUT + '/index.theme', 'w').write('[Icon Theme]\nName=ufast\nComment=ufast mouse pointer\nInherits=Adwaita,DMZ-White\n')
open(OUT + '/cursor.theme', 'w').write('[Icon Theme]\nInherits=ufast\n')
with tempfile.TemporaryDirectory() as T:
    for name, (frames, (hx, hy), delay) in CURSORS.items():
        cfg = []
        for s in SIZES:
            for i, body in enumerate(frames):
                sv, pn = f'{T}/{name}-{i}.svg', f'{T}/{name}-{s}-{i}.png'
                open(sv, 'w').write(HEAD + body + '</svg>')
                subprocess.run(['rsvg-convert', '-w', str(s), '-h', str(s), sv, '-o', pn], check=True)
                cfg.append(f'{s} {round(hx * s / 32)} {round(hy * s / 32)} {pn}' + (f' {delay}' if delay else ''))
        open(f'{T}/{name}.cfg', 'w').write('\n'.join(cfg) + '\n')
        subprocess.run(['xcursorgen', f'{T}/{name}.cfg', f'{OUT}/cursors/{name}'], check=True)
        if len(sys.argv) > 2: os.makedirs(sys.argv[2], exist_ok=True); shutil.copy(f'{T}/{name}-0.svg', f'{sys.argv[2]}/{name}.svg')
        for a in ALIAS.get(name, '').split():
            os.symlink(name, f'{OUT}/cursors/{a}')
print('ok', len(os.listdir(OUT + '/cursors')), 'names')
