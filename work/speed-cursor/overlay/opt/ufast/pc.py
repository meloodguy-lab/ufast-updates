#!/usr/bin/python3
# ufast on a computer: the desktop (the same ufast pages), its browser, web apps, and the bridge to the machine.
import sys, os, hashlib, json, base64, threading, secrets, subprocess, re, time, shutil, signal, ctypes, html, mimetypes, socket, select, queue
import shlex
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import quote, unquote, urlparse, parse_qs
import sec, kit, film, tv, keep, dress, care, mon, pull
from pathlib import Path
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtWidgets import *

# The start-up picture again, from the first moment, while the heavy parts load. It goes when the page has drawn its own.
class Veil(QWidget):
    def __init__(s, o=None): super().__init__(o, Qt.WindowType.Widget if o else Qt.WindowType.FramelessWindowHint); s.setWindowRole('ufast-shell'); s.setWindowTitle('ufast'); s.setGeometry(QGuiApplication.primaryScreen().geometry()); s.show()
    def paintEvent(s, e):
        q = QPainter(s); q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); q.fillRect(s.rect(), QColor('#050817')); h, l = (QPixmap(f'/usr/share/plymouth/themes/ufast/{n}.png') for n in ('halo', 'logo')); x, y = s.width() // 2, s.height() // 2
        q.drawPixmap(s.rect(), h); q.drawPixmap(x - l.width() // 2, y - 72 - l.height() // 2, l)
# Takes away the system's start-up picture, which lies over everything until the desktop has drawn itself.
def lift():
    p = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'ufast-splash'
    try: n = int(p.read_text()); p.unlink(); os.kill(n, 15)
    except (OSError, ValueError): pass
# No special powers for the programs started from here: their sandbox refuses to run with any (see «session»).
try: ctypes.CDLL(None).prctl(47, 4, 0, 0, 0)
except Exception: pass
app = veil = None
if __name__ == '__main__':
    os.environ.setdefault('QT_QPA_PLATFORMTHEME', 'gtk3'); QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts); app = QApplication(sys.argv); veil = Veil()
    for _ in range(3): app.processEvents(); time.sleep(.02)

from PyQt6.QtWebEngineCore import *
from PyQt6.QtWebEngineWidgets import QWebEngineView

HERE = Path(__file__).resolve().parent
SITE = Path(os.environ.get('UFAST_SITE', HERE / 'site'))
HOME = Path.home()
DATA = HOME / '.local/share/ufast'
DOWN = HOME / 'التنزيلات'
for d in (DATA, DOWN, HOME / 'المستندات', HOME / 'الصور'): d.mkdir(parents=True, exist_ok=True)
PORT = 8137
ORIGIN = f'http://127.0.0.1:{PORT}'
TOKEN = secrets.token_urlsafe(24)
BAR = 90
WEBS = {w[0]: w for w in json.load(open(HERE / 'webs.json', encoding='utf-8'))}
SITES = []     # sites the person added as apps: the same shape as WEBS
FIRST = ['com.whatsapp', 'com.google.android.youtube', 'com.instagram.android', 'com.twitter.android', 'com.snapchat.android', 'com.zhiliaoapp.musically', 'org.telegram.messenger']
HUB = 'https://dl.flathub.org/repo/flathub.flatpakrepo'
CHROME = 'com.google.Chrome'
LIVE = os.path.exists('/run/ufast/live')
# Without a real graphics card, glass and motion would be drawn by the processor, so they are left out.
def plain():
    D = {os.path.basename(os.path.realpath(p)) for p in Path('/sys/class/drm').glob('card[0-9]/device/driver')}
    return not D - {'virtio-pci', 'virtio_gpu', 'virtio_pci', 'bochs-drm', 'simple-framebuffer', 'qxl', 'cirrus', 'ast', 'mgag200', 'vboxvideo', 'hyperv_drm'}
# Some virtual computers have a graphics card in name only; the drawing library then says that the processor draws.
def soft():
    try:
        from PyQt6.QtOpenGL import QOpenGLVersionFunctionsFactory as F, QOpenGLVersionProfile
        c = QOpenGLContext(); o = QOffscreenSurface(); o.create(); p = QOpenGLVersionProfile(); p.setVersion(2, 0)
        if not c.create() or not c.makeCurrent(o): return True
        n = F.get(p, c).glGetString(0x1F01); c.doneCurrent(); return bool(re.search('llvmpipe|softpipe|swrast|LLVM', n))
    except Exception as e: print('card', repr(e), file=sys.stderr); return False
# A graphics driver that once left the desktop empty is remembered, and drawing stays simple until the driver changes.
MARK = DATA / 'plain-drawing'
CARD = ' '.join(sorted(os.path.basename(os.path.realpath(p)) for p in Path('/sys/class/drm').glob('card[0-9]/device/driver'))) + ' ' + os.uname().release
LITE = os.environ['UFAST_LITE'] != '0' if os.environ.get('UFAST_LITE') else plain() or bool(app) and soft()
LITE = LITE or MARK.is_file() and MARK.read_text() == CARD
LOCALE = QLocale(QLocale.Language.Arabic)

def run(*a, t=20, **k):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=t, **k)
    except Exception as e: return subprocess.CompletedProcess(a, 1, '', str(e))

def load(name, d):
    try: return json.load(open(DATA / name, encoding='utf-8'))
    except Exception: return d
def store(name, v):
    t = DATA / (name + '.tmp'); t.write_text(json.dumps(v, ensure_ascii=False), encoding='utf-8'); os.replace(t, DATA / name)

class Bus(QObject):
    do = pyqtSignal(object)      # run something on the window thread
    js = pyqtSignal(str)         # tell the desktop page something
bus = Bus()
ui = lambda f: bus.do.emit(f)
tell = lambda name, *a: bus.js.emit(f'window.{name.split(".")[0]}&&{name}(' + ','.join(json.dumps(x, ensure_ascii=False) for x in a) + ')')
say = lambda title, body='': tell('PC.say', title, body)
ar = lambda t: str(t).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))

# ---------------------------------------------------------------- programs
# A program that came as a file, from the browser or a stick. An AppImage is unpacked into a folder of its own, so it needs nothing else and
# starts quickly; then it has a name, a picture and a place like every other program. The file itself is not needed any more.
class Pkg:
    AT = DATA / 'own'; MENU = HOME / '.local/share/applications'; src = {}; lock = threading.Lock()
    @staticmethod
    def kind(p): return {'.appimage': 'app', '.deb': 'deb', '.flatpakref': 'ref', '.flatpakrepo': 'repo', '.exe': 'exe', '.msi': 'exe'}.get(Path(p).suffix.lower(), '')
    @classmethod
    def info(c, f): return {'k': c.kind(f), 'p': str(f), 'n': f.name, 'z': f.stat().st_size, 'from': c.src.get(str(f), '')}
    @classmethod
    def home(c, stem): d = c.AT / stem[4:]; return str(d) if stem.startswith('app-') and stem[4:] and (d / 'AppRun').exists() else ''
    @classmethod
    def unpack(c, f, d):
        import struct
        with open(f, 'rb') as h:
            e = h.read(64)
            if len(e) < 64 or e[:4] != b'\x7fELF': return 'bad'
            if e[4] != 2 or struct.unpack_from('<H', e, 18)[0] != 62: return 'arch'
            off = struct.unpack_from('<Q', e, 40)[0] + struct.unpack_from('<H', e, 58)[0] * struct.unpack_from('<H', e, 60)[0]; h.seek(off); m = h.read(4)
        if m == b'hsqs': r = run('unsquashfs', '-no-progress', '-no-xattrs', '-o', str(off), '-d', str(d), str(f), t=900)
        else:
            # Packed in another way: the file unpacks itself, beside the place it is meant for.
            w = Path(str(d) + '.w'); shutil.rmtree(w, ignore_errors=True); w.mkdir(parents=True); f.chmod(f.stat().st_mode | 0o100)
            try: subprocess.run([str(f), '--appimage-extract'], cwd=w, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
            except (OSError, subprocess.SubprocessError): pass
            g = next((x for x in (w / 'squashfs-root', w / 'AppDir') if x.exists()), None) or next((x for x in w.iterdir() if x.is_dir()), None)
            if g: g.resolve().rename(d) if w in g.resolve().parents else None
            shutil.rmtree(w, ignore_errors=True)
        return '' if (d / 'AppRun').exists() else 'bad'
    @staticmethod
    def pic(d, n):
        L = [d / '.DirIcon', *(d / f'{n}.{e}' for e in ('svg', 'png')), *sorted(d.glob('usr/share/icons/hicolor/*/apps/' + re.sub(r'[*?\[\]]', '', n or '-') + '.*'), key=lambda p: -int((re.match(r'\d+', p.parts[-3]) or [9999])[0]))]
        for p in L:
            try:
                q = p.resolve(strict=True)
                if d.resolve() not in q.parents or q.stat().st_size > 4e6: continue
                b = q.read_bytes()
            except OSError: continue
            if b[:4] == b'\x89PNG': return b, 'png'
            if b[:400].lstrip()[:4] in (b'<svg', b'<?xm') and b'<svg' in b[:4000]: return b, 'svg'
    @classmethod
    def add(c, a):
        import configparser
        f = Files.safe(a['p'])
        if c.kind(f) != 'app' or not f.is_file(): return {'why': 'bad'}
        if shutil.disk_usage(HOME).free < f.stat().st_size * 4 + 2e8: return {'why': 'room'}
        with c.lock:
            c.AT.mkdir(parents=True, exist_ok=True); t = c.AT / '.new'; shutil.rmtree(t, ignore_errors=True)
            try:
                w = c.unpack(f, t)
                if w: return {'why': w}
                n, k = re.split(r'[-_ ]v?\d|[-_ ](?:linux|x86)', f.stem, flags=re.I)[0], ''; x = next(iter(sorted(t.glob('*.desktop'))), None)
                if x:
                    try: p = configparser.RawConfigParser(strict=False); p.optionxform = str; p.read(x, encoding='utf-8'); e = p['Desktop Entry']; n = e.get('Name[ar]') or e.get('Name') or n; k = e.get('Icon') or ''
                    except (configparser.Error, KeyError, OSError, UnicodeError): pass
                n = ' '.join(n.split())[:60] or 'برنامج'; i = re.sub(r'[^a-z0-9]+', '-', (x.stem if x else f.stem).lower()).strip('-')[:50] or 'x' + secrets.token_hex(4)
                b = c.pic(t, k); r = (t / 'AppRun'); d = c.AT / i; o = c.AT / '.old'; shutil.rmtree(o, ignore_errors=True)
                if not r.is_symlink(): r.chmod(r.stat().st_mode | 0o500)
                if d.exists(): d.rename(o)
                t.rename(d); shutil.rmtree(o, ignore_errors=True); g = ''
                if b: g = str(c.AT / f'{i}.{b[1]}'); Path(g).write_bytes(b[0])
                c.MENU.mkdir(parents=True, exist_ok=True); (c.MENU / f'app-{i}.desktop').write_text(f'[Desktop Entry]\nType=Application\nName={n}\nExec="{d}/AppRun" %U\nIcon={g}\n', encoding='utf-8')
            except (OSError, shutil.Error) as e: print('own', repr(e), file=sys.stderr); return {'why': 'bad'}
            finally: shutil.rmtree(t, ignore_errors=True)
        run('sync', '-f', str(d), t=600); Apps.more_apps(); return {'ok': 1, 'id': 'apt.app-' + i, 'n': n}
    @classmethod
    def drop(c, i):
        s = i.removeprefix('apt.app-')
        if not re.fullmatch(r'[a-z0-9-]+', s): return
        def work():
            (c.MENU / f'app-{s}.desktop').unlink(missing_ok=True); shutil.rmtree(c.AT / s, ignore_errors=True); [(c.AT / f'{s}.{e}').unlink(missing_ok=True) for e in ('png', 'svg')]; Apps.more_apps(); tell('PHONE.fresh')
        threading.Thread(target=work, daemon=True).start()

class Apps:
    mine = load('apps.json', None)
    flat = {}
    jobs = {}
    lock = threading.Lock()
    CAT = {'Game': 'Games', 'AudioVideo': 'Multimedia', 'Audio': 'Multimedia', 'Video': 'Multimedia', 'Graphics': 'Graphics', 'Development': 'Development', 'Education': 'Science & Education', 'Science': 'Science & Education', 'Office': 'Productivity', 'Network': 'Internet', 'Utility': 'Tools', 'System': 'System', 'Settings': 'System', 'InstantMessaging': 'Messaging', 'Chat': 'Messaging', 'Finance': 'Finance Manager', 'News': 'News'}
    @classmethod
    def start(c):
        if c.mine is None: c.mine = list(FIRST); store('apps.json', c.mine)
        SITES[:] = load('sites.json', []); WEBS.update({w[0]: w for w in SITES})
        c.easy(); c.scan()
    # Flatpak writes a program as thousands of small files and asked the disk to confirm every one of them. On a USB stick that held an install
    # at the same number for many minutes, and nothing could stop it. The system writes them out by itself, and once more when the install ends.
    @staticmethod
    def easy():
        f = HOME / '.local/share/flatpak/repo/config'
        try:
            t = f.read_text()
            if '[core]\n' in t and '\nfsync=' not in t: n = f.with_suffix('.new'); n.write_text(t.replace('[core]\n', '[core]\nfsync=false\n', 1)); os.replace(n, f)
        except OSError: pass
    @classmethod
    def scan(c):
        r = run('flatpak', 'list', '--user', '--app', '--columns=application,name')
        c.flat = dict(l.split('\t', 1) for l in r.stdout.splitlines() if '\t' in l)
    # Programs added with apt or by hand.
    own = {}
    @classmethod
    def more_apps(c):
        import configparser
        R = {}
        for d in ('/usr/share/applications', '/usr/local/share/applications', '/var/lib/snapd/desktop/applications', str(HOME / '.local/share/applications')):
            for f in Path(d).glob('*.desktop') if os.path.isdir(d) else ():
                if f.name in BASE or not re.fullmatch(r'[\w.\-+]+', f.stem): continue
                try:
                    p = configparser.RawConfigParser(strict=False); p.optionxform = str; p.read(f, encoding='utf-8'); e = p['Desktop Entry']
                    if e.get('Type') == 'Application' and e.get('NoDisplay', '').lower() != 'true' and e.get('Terminal', '').lower() != 'true' and e.get('Exec'): R['apt.' + f.stem] = [e.get('Name[ar]') or e.get('Name') or f.stem, e.get('Icon') or '', str(f), Pkg.home(f.stem)]
                except Exception: pass
        if R != c.own: c.own = R; return True
    @staticmethod
    def stream():
        for d in (HOME / '.local/share/flatpak/appstream/flathub/x86_64/active',):
            if d.exists(): return d
    @classmethod
    def list(c):
        return [[i, v[0], 0] for i, v in c.own.items()] + [[i, WEBS[i][3], 0] for i in c.mine if i in WEBS] + [[i, n, 0] for i, n in c.flat.items() if not any(WEBS.get(m, ['', '', ''])[2] == 'd' for m in c.mine) or i != CHROME]
    @classmethod
    def has(c, ids):
        m = set(c.mine) | set(c.flat) | set(c.own); return {i: 1 for i in ids.split(',') if i in m or i[:4] == 'apt.' and c.entry(i)}
    # A program of the system itself: its entry in the menu, when it is installed.
    @staticmethod
    def entry(i): f = Path('/usr/share/applications') / (i[4:] + '.desktop'); return f if re.fullmatch(r'[\w.\-+]+', i) and f.is_file() else None
    @classmethod
    def icon(c, i):
        if not re.fullmatch(r'[\w.\-+]+', i): return None
        if i in c.own:
            n = c.own[i][1]
            for p in [Path(n)] if n.startswith('/') else [Path(f'/usr/share/icons/{t}/{z}/apps/{n}.{e}') for t in ('hicolor', 'Adwaita') for z, e in (('scalable', 'svg'), ('256x256', 'png'), ('128x128', 'png'), ('64x64', 'png'), ('48x48', 'png'), ('32x32', 'png'))] + [Path(f'/usr/share/pixmaps/{n}{e}') for e in ('', '.png', '.svg', '.xpm')]:
                if p.is_file() and p.suffix in ('.svg', '.png'): return p.read_bytes(), 'image/svg+xml' if p.suffix == '.svg' else 'image/png'
        if i[:4] == 'apt.' and (HERE / 'store/uic' / (i[4:] + '.webp')).exists(): return (HERE / 'store/uic' / (i[4:] + '.webp')).read_bytes(), 'image/webp'
        if i[:4] == 'apt.' and i not in c.own: return None
        p = HERE / 'icons' / i
        if i.startswith('site.'): p = DATA / 'sites' / i
        if i.startswith('site.') and not p.exists(): return (SITE / 'icons/web.webp').read_bytes(), 'image/webp'
        if i.startswith('site.'): b = p.read_bytes(); return b, 'image/svg+xml' if b[:200].lstrip()[:4] in (b'<svg', b'<?xm') else 'image/png'
        if p.exists(): return p.read_bytes(), 'image/webp'
        s = c.stream()
        for p in ([s / 'icons/128x128' / (i + '.png'), s / 'icons/64x64' / (i + '.png')] if s else []) + [HOME / f'.local/share/flatpak/exports/share/icons/hicolor/{z}/apps/{i}.{e}' for z, e in (('scalable', 'svg'), ('256x256', 'png'), ('128x128', 'png'), ('64x64', 'png'))]:
            if p.exists(): return p.read_bytes(), 'image/svg+xml' if p.suffix == '.svg' else 'image/png'
        if i in c.own: return (SITE / 'icons/phone.webp').read_bytes(), 'image/webp'
        # Not on the disk yet: Flathub's own copy of the picture, kept for next time. Without one the page shows the first letter.
        k = HOME / '.cache/ufast/appicon' / (i + '.png')
        if k.exists(): return k.read_bytes(), 'image/png'
        if i in c.nopic: return None
        import urllib.request, urllib.error
        for z in ('128x128', '64x64'):
            try:
                with urllib.request.urlopen(urllib.request.Request(f'https://dl.flathub.org/repo/appstream/x86_64/icons/{z}/{i}.png', headers={'User-Agent': 'ufast'}), timeout=8) as r: b = r.read(600000)
            except urllib.error.HTTPError: continue
            except Exception: return None
            if b[:4] == b'\x89PNG': k.parent.mkdir(parents=True, exist_ok=True); k.write_bytes(b); return b, 'image/png'
        c.nopic.add(i); return None
    nopic = set()
    @classmethod
    def remote(c):
        if 'flathub' in run('flatpak', 'remotes', '--user', '--columns=name').stdout.split(): return True
        r = run('flatpak', 'remote-add', '--user', '--if-not-exists', 'flathub', HUB, t=60); c.easy(); return r.returncode == 0
    # The list of programs: read from Flathub's signed directory, kept as one file for the store page.
    @classmethod
    def update(c):
        def work():
            tell('STORE.ev', {'t': 'index', 'p': 5})
            # Flatpak says nothing while it brings the list, so what has arrived on the disk is measured.
            done = threading.Event(); at = HOME / '.local/share/flatpak'
            def look():
                while not done.wait(1.5):
                    try: tell('STORE.ev', {'t': 'index', 'p': 5 + min(70, int(run('du', '-sm', str(at)).stdout.split()[0]) * .62)})
                    except Exception: pass
            ok = c.remote()
            if ok and not c.stream(): threading.Thread(target=look, daemon=True).start()
            ok = ok and run('flatpak', 'update', '--user', '--appstream', 'flathub', t=600).returncode == 0; done.set()
            tell('STORE.ev', {'t': 'index', 'p': 80})
            try: n = c.build()
            except Exception as e: print('store', e, file=sys.stderr); n = 0
            tell('STORE.ev', {'t': 'fresh', 'last': 1} if ok and n else {'t': 'err', 'm': 'تعذّر تنزيل قائمة البرامج. تحقق من الإنترنت ثم أعد المحاولة.'})
        threading.Thread(target=work, daemon=True).start()
    @classmethod
    def build(c):
        import gzip; from xml.etree.ElementTree import iterparse
        s = c.stream(); f = s and next((s / x for x in ('appstream.xml.gz', 'appstream.xml') if (s / x).exists()), None)
        if not f: return 0
        if (DATA / 'h.json').exists() and (DATA / 'h.json').stat().st_mtime > f.stat().st_mtime: return 1
        L = []; D = {}; lang = '{http://www.w3.org/XML/1998/namespace}lang'
        with (gzip.open if f.suffix == '.gz' else open)(f, 'rb') as h:
            for _, e in iterparse(h):
                if e.tag != 'component': continue
                if e.get('type') in ('desktop', 'desktop-application'):
                    def pick(t):
                        b = ''
                        for x in e.findall(t):
                            if x.get(lang) == 'ar': return (x.text or '').strip()
                            if x.get(lang) in (None, 'en') and not b: b = (x.text or '').strip()
                        return b
                    b = e.find('bundle'); i = b.text.split('/')[1] if b is not None and b.text else (e.findtext('id') or '').removesuffix('.desktop')
                    cats = [x.text for x in e.findall('categories/category')]; cs = []
                    for k in cats:
                        v = c.CAT.get(k)
                        if v and v not in cs: cs.append(v)
                    if 'Games' in cs: cs = ['Games']
                    r = e.find('releases/release'); at = int(r.get('timestamp') or 0) if r is not None else 0
                    d = e.find('description'); sh = [x.text for x in e.findall('screenshots/screenshot/image') if x.text and x.get('type') == 'thumbnail'][:0] or [x.findtext('image') for x in e.findall('screenshots/screenshot')][:4]
                    L.append([i, pick('name') or i, pick('summary'), cs or ['Tools'], '', (r.get('version') if r is not None else '') or '', 1, 0, at * 1000, len(L), 0, 0])
                    D[i] = {'d': ' '.join(''.join(d.itertext()).split())[:1500] if d is not None else '', 's': [x for x in sh if x], 'l': e.findtext('project_license') or '', 'by': e.findtext('developer/name') or e.findtext('developer_name') or ''}
                e.clear()
        L.sort(key=lambda a: -a[8]); store('more.json', D); store('h.json', L); c.more = D; return len(L)
    # What an install downloads: the program, and the shared base it needs when that is not here yet.
    @classmethod
    def size(c, i):
        if not re.fullmatch(r'[\w.\-]+', i or '') or not c.remote(): return 0
        def ask(r):
            o = re.sub(r'\x1b\[[0-9;]*m', '', run('flatpak', 'remote-info', '--user', 'flathub', r, t=40, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout).replace('\xa0', ' '); m = re.search(r'Download:\s*([\d.,]+)\s*(\w+)', o); b = re.search(r'Runtime:\s*(\S+)', o)
            return float(m[1].replace(',', '')) * {'kB': 1e3, 'MB': 1e6, 'GB': 1e9}.get(m[2], 1) if m else 0, b[1] if b else ''
        n, b = ask(i)
        if n and b and '\t'.join(b.split('/')[::2]) not in run('flatpak', 'list', '--user', '--runtime', '--columns=application,branch').stdout: n += ask('runtime/' + b)[0]
        return int(n)
    more = umore = None
    @classmethod
    def info(c, i):
        if i[:4] == 'apt.':
            if c.umore is None: c.umore = json.load(open(HERE / 'store/umore.json', encoding='utf-8'))
            return c.umore.get(i, {})
        if c.more is None: c.more = load('more.json', None) or json.load(open(HERE / 'store/more.json', encoding='utf-8'))
        return c.more.get(i, {})
    @classmethod
    def cmd(c, cmd, i):
        w = WEBS.get(i)
        if cmd == 'update': c.update()
        elif cmd == 'open': c.open(i)
        elif cmd == 'cancel':
            # The answer comes at once; the work behind it is told to stop, and made to stop if the disk keeps it from listening.
            j = c.jobs.get(i)
            if j and j.hold: tell('PC.say', 'لا يمكن الإلغاء الآن', 'اكتمل التنزيل، ويُثبَّت البرنامج في هذه اللحظة. تستطيع حذفه بعدها.')
            elif j: j.off = True; c.jobs.pop(i, None); tell('STORE.ev', {'t': 'app', 'id': i, 's': 'none'}); threading.Thread(target=j.stop, daemon=True).start()
        elif cmd == 'install' and i[:4] == 'apt.': threading.Thread(target=c.deb, args=(i,), daemon=True).start()
        elif cmd == 'install' and w and (w[2] != 'd' or CHROME in c.flat):
            if i not in c.mine: c.mine.append(i); store('apps.json', c.mine)
            tell('STORE.ev', {'t': 'app', 'id': i, 's': 'done'})
        elif cmd == 'install' and (w or re.fullmatch(r'[\w.\-]+', i)): threading.Thread(target=c.get, args=(CHROME if w else i, i), daemon=True).start()
        elif cmd == 'remove':
            if i in c.own and c.own[i][3]: Pkg.drop(i)
            elif i in c.own: tell('PC.term', 'sudo apt remove $(dpkg -S ' + json.dumps(c.own[i][2]) + ' | cut -d: -f1)')
            elif w:
                c.mine = [x for x in c.mine if x != i]; store('apps.json', c.mine)
                if i.startswith('site.'): SITES[:] = [x for x in SITES if x[0] != i]; WEBS.pop(i, None); store('sites.json', SITES); (DATA / 'sites' / i).unlink(missing_ok=True)
                tell('STORE.ev', {'t': 'inst'})
            elif i in c.flat:
                def work(): run('flatpak', 'uninstall', '--user', '-y', i, t=300); c.scan(); tell('STORE.ev', {'t': 'inst'})
                threading.Thread(target=work, daemon=True).start()
    class Job:
        def __init__(s): s.p = None; s.off = s.hold = False; s.sudo = False
        def stop(s):
            for g in ('TERM', 'KILL'):
                if not s.p or s.p.poll() is not None: return
                try: run('sudo', '-n', 'kill', '-' + g, '--', f'-{s.p.pid}') if s.sudo else os.killpg(s.p.pid, getattr(signal, 'SIG' + g))
                except OSError: return
                try: s.p.wait(3)
                except subprocess.TimeoutExpired: pass
    # What the table says each part weighs, so that the number moves with what really arrives and not with the count of parts.
    @staticmethod
    def parts(t): return {int(k): float(v.replace(',', '')) * {'k': 1e3, 'M': 1e6, 'G': 1e9}.get(u, 1) for k, v, u in re.findall(r'^\s*(\d+)\.\s.*?([\d.,]+)\s([kMG]?)(?:B|bytes)\b[^\n]*$', t, re.M)}
    @classmethod
    def get(c, ref, i):
        if i in c.jobs: return
        j = c.jobs[i] = c.Job(); ev = lambda **k: None if j.off else (setattr(j, 'said', {**getattr(j, 'said', {}), **k}), tell('STORE.ev', {'t': 'app', 'id': i, **k}))
        ev(s='down', p=0, m='أتصل بالمصدر')
        if not c.remote(): c.jobs.get(i) is j and c.jobs.pop(i); return ev(s='fail', m='لا يوجد اتصال بمصدر البرامج. تحقق من الإنترنت.')
        c.easy()
        if j.off: return
        import pty
        m, s = pty.openpty(); p = j.p = subprocess.Popen(['nice', '-n', '10', 'ionice', '-c', '2', '-n', '7', 'flatpak', 'install', '--user', '-y', 'flathub', ref], stdout=s, stderr=s, stdin=subprocess.DEVNULL, start_new_session=True, env={**os.environ, 'LC_ALL': 'C.UTF-8', 'TERM': 'xterm', 'COLUMNS': '160'}); os.close(s); last = (0, ''); tail = head = ''; W = None; mb = lambda b: ar(round(b / 1048576))
        while True:
            try: b = os.read(m, 4096).decode('utf-8', 'replace')
            except OSError: break
            if not b: break
            b = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', b).replace('\xa0', ' '); tail = (tail + b)[-1500:]
            if W is None: head = (head + b.replace('\r', '\n'))[-60000:]
            q = re.findall(r'(?:Installing|Updating)(?: (\d+)/(\d+))?…[^\r\n%]*?(\d{1,3})%\s*(?:([\d.,]+) ([kMG]?B|bytes)/s)?', b)
            if q:
                x, y, k, sp, un = q[-1]; x, y, k = int(x or 1), int(y or 1), int(k)
                if W is None: W = c.parts(head); W = W if y and set(range(1, y + 1)) <= set(W) else {}
                if W: z = sum(W[n] for n in range(1, y + 1)) or 1; g = sum(W[n] for n in range(1, min(x, y + 1))) + W.get(x, 0) * k / 100; v = int(g * 100 / z); t = f'{mb(g)} من {mb(z)} م.ب'
                else: v = int((x - 1 + k / 100) / max(y, 1) * 100); t = f'الجزء {ar(x)} من {ar(y)}'
                if sp and un in ('MB', 'kB') and float(sp.replace(',', '')) > 0: t += '، ' + ar(sp).replace('.', '٫') + (' م.ب' if un == 'MB' else ' ك.ب') + ' في الثانية'
                now = (max(last[0], min(v, 99)), t)
                if now != last: last = now; ev(s='down', p=now[0], m=t)
        p.wait(); os.close(m)
        if j.off: return
        c.jobs.pop(i, None); c.scan()
        if p.returncode == 0:
            if i in WEBS and i not in c.mine: c.mine.append(i); store('apps.json', c.mine)
            ev(s='done'); run('sync', '-f', str(HOME), t=1800)
        else:
            print(tail, file=sys.stderr); free = shutil.disk_usage(next(d for d in (HOME / '.local/share/flatpak', HOME) if d.exists())).free; low = re.search('No space left|not enough|min-free-space|insufficient', tail, re.I) or free < 3e8
            ev(s='none') if p.returncode < 0 else ev(s='fail', m='المساحة لا تكفي لهذا البرنامج. المتاح ' + ar(round(free / 1e9, 1)).replace('.', '٫') + ' ج.ب. احذف برنامجًا لا تستعمله ثم أعد المحاولة.' if low else 'انقطع التنزيل. تأكد من الإنترنت ثم أعد المحاولة، ويكمل من حيث وقف.' if re.search('resolve|connect|timed? ?out|network|curl', tail, re.I) else 'لم يكتمل التثبيت: ' + (tail.replace('\r', '\n').strip().splitlines() or ['سبب غير معروف'])[-1][-160:])
    # A program from Ubuntu's own directory, with the parts it needs. apt checks the signatures.
    @classmethod
    def deb(c, i):
        k = str(c.info(i).get('k', ''))
        if i in c.jobs or not re.fullmatch(r'[a-z0-9][a-z0-9+.\-]+', k): return
        j = c.jobs[i] = c.Job(); j.sudo = True; ev = lambda **a: None if j.off else tell('STORE.ev', {'t': 'app', 'id': i, **a})
        def end(**a): c.jobs.get(i) is j and c.jobs.pop(i); ev(**a)
        ev(s='down', p=0, m='أجهّز التثبيت')
        # With a password on this computer the terminal asks for it.
        if run('sudo', '-n', 'true').returncode: end(s='none'); return tell('PC.term', f'sudo apt update; sudo apt install {k}')
        E = {'LC_ALL': 'C.UTF-8'}; go = lambda *a: ['sudo', '-n', 'env', 'DEBIAN_FRONTEND=noninteractive', 'LC_ALL=C.UTF-8', 'apt-get', '-o', 'APT::Status-Fd=1', '-o', 'DPkg::Lock::Timeout=60', '-o', 'Dpkg::Use-Pty=0', '-o', 'Dpkg::Options::=--force-unsafe-io', '-o', 'Dpkg::Options::=--force-confold', *a]
        L = Path('/var/lib/apt/lists'); old = max((f.stat().st_mtime for f in L.glob('*InRelease')), default=0); err = ''
        def do(cmd, lo, hi, t0):
            nonlocal err
            p = j.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, text=True, errors='replace'); last = None
            for l in p.stdout:
                q = re.match(r'(dl|pm)status:[^:]*(?::[a-z0-9]+)?:([\d.]+):(.*)', l)
                if not q: err = (err + l)[-3000:] if l[:2] in ('E:', 'W:') or 'rror' in l else err; continue
                pm = q[1] == 'pm'; j.hold = pm; v = int(hi * .6 + float(q[2]) * hi * .4 / 100) if pm else int(lo + float(q[2]) * ((hi * .6 if hi > 50 else hi) - lo) / 100); now = (v, 'أثبّته في النظام' if pm else t0)
                if now != last: last = now; ev(s='down', p=min(v, 99), m=now[1])
            return p.wait()
        if time.time() - old > 86400 * 3: do(go('update'), 0, 15, 'أحدّث قائمة Ubuntu')
        if j.off: return
        r = do(go('install', '-y', k), 15, 100, 'أنزّله مع ما يحتاجه')
        if r and not j.off and re.search('Unable to locate|404|Unable to fetch|no installation candidate', err): j.hold = False; err = ''; do(go('update'), 0, 15, 'أحدّث قائمة Ubuntu'); r = 1 if j.off else do(go('install', '-y', k), 15, 100, 'أنزّله مع ما يحتاجه')
        if j.off: return
        c.more_apps()
        if r == 0: end(s='done'); run('sync', '-f', '/', t=1800); return
        print('apt', k, err[-900:], file=sys.stderr); low = re.search('No space left|enough free space', err) or shutil.disk_usage('/').free < 2e8
        end(s='fail', m='المساحة لا تكفي لهذا البرنامج.' if low else 'انقطع التنزيل. تأكد من الإنترنت ثم أعد المحاولة.' if re.search('resolve|connect|timed? ?out|Unable to fetch|Unable to locate', err, re.I) else 'لم يكتمل التثبيت: ' + ([x for x in err.strip().splitlines() if x[:2] == 'E:'] or ['سبب غير معروف'])[-1][-160:])
    @classmethod
    def open(c, i):
        w = WEBS.get(i); n = w[3] if w else c.own[i][0] if i in c.own else c.flat.get(i)
        if i[:4] == 'apt.' and i not in c.own and c.entry(i):
            # A program that lives in the terminal.
            q = re.search(r'^Exec=(.+)$', c.entry(i).read_text('utf-8', 'replace'), re.M); return tell('PC.term', re.sub(r'\s%[a-zA-Z]', '', q[1])) if q else None
        if n and not (w and w[2] != 'd'): tell('PC.opening', n)
        if w and w[2] == 'd': c.launch(i, n, ['flatpak', 'run', CHROME, '--app=' + w[1]])
        elif w: ui(lambda: WebApp.show_app(i))
        elif i in c.own and c.own[i][3]: c.launch(i, n, [c.own[i][3] + '/AppRun'], env={'APPDIR': c.own[i][3]})
        elif i in c.own: c.launch(i, n, ['gio', 'launch', c.own[i][2]])
        elif i in c.flat: c.launch(i, n, ['flatpak', 'run', i])
        else: tell('PC.failed', i, WEBS.get(i, [i] * 4)[3], 'البرنامج غير مثبّت الآن. ثبّته من المتجر ثم افتحه.', '')
    # Starts a program and watches its first minute. One that stops at once is mended when that is possible, and otherwise reported with
    # its own reason; the desktop never just says «opening» and leaves it at that.
    @classmethod
    def launch(c, i, n, cmd, step=0, env=None):
        def work():
            if cmd[0] == 'flatpak' and not step: mon.Warm.opened(cmd[2])
            # What the program says goes through a pipe into memory: only its last words are kept, for the reason of a failure.
            # It was a file on the stick before, written for as long as the program ran, and a chatty program kept the stick busy.
            seen = {w[0] for w in wm.wins}; r, wo = os.pipe(); tail = bytearray()
            def drain():
                with open(r, 'rb', 0) as g:
                    while b := g.read(65536):
                        tail.extend(b)
                        if len(tail) > 12000: del tail[:-6000]
            try: p = subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=wo, stderr=wo, env={**os.environ, **(Gpu.env(i) if step == 0 else {}), **(env or {})})
            except OSError as e: os.close(r); os.close(wo); return tell('PC.failed', i, n, str(e), '')
            os.close(wo); d = threading.Thread(target=drain, daemon=True); d.start()
            try: rc = p.wait(60)
            except subprocess.TimeoutExpired: return None if any(w[0] not in seen for w in wm.wins) else tell('PC.slow', i, n)
            if rc == 0 or any(w[0] not in seen for w in wm.wins): return tell('PC.opened')
            d.join(2); t = bytes(tail)[-6000:].decode('utf-8', 'replace'); print('run', i, rc, t[-900:], file=sys.stderr); flat = cmd[0] == 'flatpak'
            if step == 0 and flat and re.search('not installed|runtime/|No such ref|missing|deploy', t, re.I):
                tell('PC.mend', n); run('flatpak', 'repair', '--user', t=600); run('flatpak', 'update', '--user', '-y', i if not WEBS.get(i) else CHROME, t=900); return c.launch(i, n, cmd, 1, env)
            if step < 2 and re.search(r'GLX|EGL|vulkan|libGL|GPU|gpu process|dri|glx|OpenGL', t): tell('PC.mend', n); return c.launch(i, n, cmd, 2, {**(env or {}), 'LIBGL_ALWAYS_SOFTWARE': '1', 'GSK_RENDERER': 'cairo', 'QT_QUICK_BACKEND': 'software'})
            L = [x for x in t.splitlines() if x.strip() and not re.search('warning|deprecat|debug', x, re.I)]; tell('PC.failed', i, n, 'المساحة ممتلئة. احذف ملفات أو برامج ثم أعد المحاولة.' if 'No space left' in t else 'أُغلق البرنامج فور فتحه.', (L or [f'رمز الخروج {rc}'])[-1][-220:])
        threading.Thread(target=work, daemon=True).start()
    # A file from the code studio, written for the terminal to run.
    @staticmethod
    def code(a):
        n = os.path.basename(str(a.get('n', ''))).strip(); d = HOME / 'المستندات/البرمجة'
        if not re.fullmatch(r'[\w\-. ()\u0600-\u06ff]{1,80}', n) or n.startswith('.'): return ''
        d.mkdir(parents=True, exist_ok=True); (d / n).write_text(str(a.get('t', ''))[:2000000], encoding='utf-8'); import shlex; return shlex.quote(str(d / n))
    # Any site as an app of its own: its name, its picture, its own window and its own place on the desktop.
    @classmethod
    def site(c, a):
        import urllib.request; from urllib.parse import urljoin
        u = str(a.get('url', '')).strip(); u = u if re.match('https?://', u) else 'https://' + u; h = urlparse(u).hostname or ''
        if not re.fullmatch(r'([a-z0-9\-]+\.)+[a-z\-0-9]{2,}', h): return {'ok': 0, 'm': 'العنوان غير صحيح. اكتبه مثل: example.com'}
        get = lambda x, z: urllib.request.urlopen(urllib.request.Request(x, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/134 Safari/537.36'}), timeout=12)
        i = 'site.' + h.removeprefix('www.'); t = ''
        try:
            with get(u, 0) as r: u2, t = r.geturl(), r.read(600000).decode('utf-8', 'replace')
        except urllib.error.HTTPError: u2 = u          # it answers, only not to a plain reader
        except Exception: return {'ok': 0, 'm': 'لم أصل إلى هذا الموقع. تأكد من العنوان ومن الإنترنت.'}
        n = str(a.get('name', '')).strip()[:40] or html.unescape(re.sub(r'\s+', ' ', (re.search(r'<title[^>]*>(.*?)</title>', t, re.S | re.I) or [0, h])[1])).strip()[:30] or h; P = []
        for l in re.findall(r'<link\b[^>]*>', t, re.I):
            rel = re.search(r'rel=["\']?([^"\'>]+)', l, re.I); x = re.search(r'href=["\']?([^"\'\s>]+)', l, re.I); z = re.search(r'sizes=["\']?(\d+)', l, re.I)
            if rel and x and 'icon' in rel[1].lower() and 'mask' not in rel[1].lower(): P.append((180 if 'apple' in rel[1].lower() and not z else int(z[1]) if z else 170 if '.svg' in x[1] else 32, urljoin(u2, html.unescape(x[1]))))
        (DATA / 'sites').mkdir(exist_ok=True)
        for _, x in sorted(P, reverse=True)[:4] + [(0, urljoin(u2, '/apple-touch-icon.png')), (0, urljoin(u2, '/favicon.ico'))]:
            try:
                with get(x, 0) as r: b = r.read(600000)
                q = QImage.fromData(b)
                if b.lstrip()[:4] in (b'<svg', b'<?xm') and b'<svg' in b: (DATA / 'sites' / i).write_bytes(b); break
                if q.width() >= 16: B = QBuffer(); B.open(QIODevice.OpenModeFlag.WriteOnly); q.scaled(192, 192, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(B, 'PNG'); (DATA / 'sites' / i).write_bytes(bytes(B.data())); break
            except Exception: continue
        w = [i, u, '', n, '', 'Internet', h]; SITES[:] = [x for x in SITES if x[0] != i] + [w]; WEBS[i] = w; store('sites.json', SITES)
        if i not in c.mine: c.mine.append(i); store('apps.json', c.mine)
        tell('STORE.ev', {'t': 'inst'}); return {'ok': 1, 'id': i, 'n': n}

# ---------------------------------------------------------------- the machine
class Machine:
    net = {}
    @staticmethod
    def nm(*a, t=30): return run('nmcli', *a, t=t, env={**os.environ, 'LC_ALL': 'C.UTF-8'})
    @staticmethod
    def cut(l): return [x.replace('\\:', ':').replace('\\\\', '\\') for x in re.split(r'(?<!\\):', l)]
    @classmethod
    def state(c, _=None):
        bat = None
        for p in Path('/sys/class/power_supply').glob('BAT*'):
            try: bat = [int((p / 'capacity').read_text()), (p / 'status').read_text().strip() != 'Discharging']
            except Exception: pass
        v = run('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@', t=3).stdout; m = re.search(r'([\d.]+)', v)
        net = 'none'
        for l in c.nm('-t', '-f', 'TYPE,STATE,CONNECTION', 'device').stdout.splitlines():
            t = c.cut(l)
            if len(t) > 2 and t[1] == 'connected' and t[0] in ('wifi', 'ethernet'): net = t[0] + ':' + t[2]
        b = next(iter(Path('/sys/class/backlight').glob('*')), None); br = None
        if b:
            try: br = round(int((b / 'brightness').read_text()) / int((b / 'max_brightness').read_text()) * 100)
            except Exception: pass
        rf = {}
        for p in Path('/sys/class/rfkill').glob('rfkill*'):
            try: rf[(p / 'type').read_text().strip()] = (p / 'soft').read_text().strip() == '0' and (p / 'hard').read_text().strip() == '0'
            except OSError: pass
        return {'rf': rf, 'bat': bat, 'vol': round(float(m[1]) * 100) if m else None, 'mute': 'MUTED' in v, 'net': net, 'bright': br, 'bt': bool(list(Path('/sys/class/bluetooth').glob('hci*'))), 'lang': Keys.get(), 'live': LIVE}
    @classmethod
    def vol(c, v): run('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0'); run('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', f'{max(0, min(100, int(v))) / 100}'); return 1
    @classmethod
    def bright(c, v):
        b = next(iter(Path('/sys/class/backlight').glob('*')), None)
        if b: run('busctl', 'call', 'org.freedesktop.login1', '/org/freedesktop/login1/session/auto', 'org.freedesktop.login1.Session', 'SetBrightness', 'ssu', 'backlight', b.name, str(int(int((b / 'max_brightness').read_text()) * max(5, min(100, int(v))) / 100)))
        return 1
    @classmethod
    def wifi(c, _=None):
        if 'wifi' not in [c.cut(l)[0] for l in c.nm('-t', '-f', 'TYPE', 'device').stdout.splitlines()]: return None
        S = {}
        for l in c.nm('-t', '-f', 'IN-USE,SSID,SIGNAL,SECURITY', 'device', 'wifi', 'list').stdout.splitlines():
            t = c.cut(l)
            if len(t) >= 4 and t[1] and (t[1] not in S or t[0] == '*'): S[t[1]] = [t[1], int(t[2] or 0), bool(t[3] and t[3] != '--'), t[0] == '*']
        return sorted(S.values(), key=lambda x: (-x[3], -x[1]))
    @classmethod
    def join(c, a):
        r = c.nm('--wait', '25', 'device', 'wifi', 'connect', a['s'], *(['password', a['p']] if a.get('p') else []), t=40)
        if r.returncode and a.get('p'): c.nm('connection', 'delete', a['s'])
        return r.returncode == 0
    @staticmethod
    def screens(_=None):
        o = run('xrandr').stdout; n = None; L = []; cur = ''
        for l in o.splitlines():
            m = re.match(r'(\S+) connected', l)
            if m:
                if n: break
                n = m[1]; continue
            m = re.match(r'\s+(\d+x\d+)\s.*?(\*)?', l)
            if n and m:
                if '*' in l: cur = m[1]
                if m[1] not in L and int(m[1].split('x')[0]) >= 1024: L.append(m[1])
        return {'out': n, 'cur': cur, 'all': L[:14]}
    @staticmethod
    def size(v):
        s = Machine.screens()
        if v in s['all'] and v != s['cur']:
            store('screen.json', v); z = run('/usr/lib/ufast/screen').stdout.strip()
            # A new size of drawing starts with the desktop, so it starts again; pages and settings are kept.
            if z and float(z) != desk.devicePixelRatioF(): threading.Timer(.6, lambda: ui(lambda: app.exit(0))).start()
        return 1
    @staticmethod
    def about(_=None):
        mem = int(re.search(r'MemTotal:\s+(\d+)', open('/proc/meminfo').read())[1]) / 1048576; cpu = re.search(r'model name\s+: (.*)', open('/proc/cpuinfo').read()); d = shutil.disk_usage(HOME)
        return {'cpu': cpu[1] if cpu else '', 'mem': round(mem, 1), 'free': d.free, 'all': d.total, 'kernel': os.uname().release, 'chrome': qWebEngineChromiumVersion(), 'live': LIVE}
    last = (0, 0)
    @classmethod
    def load(c, _=None):
        v = [int(x) for x in open('/proc/stat').readline().split()[1:9]]; idle, tot = v[3] + v[4], sum(v); d = tot - c.last[1]; p = max(0, min(100, 100 - 100 * (idle - c.last[0]) / d)) if c.last[1] and d > 0 else None; c.last = (idle, tot)
        m = {k: int(x) * 1024 for k, x in re.findall(r'(MemTotal|MemAvailable):\s+(\d+)', open('/proc/meminfo').read())}; k = shutil.disk_usage(HOME); u = re.search(r'model name\s+: (.*)', open('/proc/cpuinfo').read()); r = {'name': re.sub(r'\((R|TM)\)|\bCPU\b|\bProcessor\b', '', u[1]).replace('  ', ' ').strip() if u else '', 'cpu': p, 'mem': [m['MemTotal'] - m['MemAvailable'], m['MemTotal']], 'disk': [k.total - k.free, k.total], 'up': float(open('/proc/uptime').read().split()[0])}
        for b in Path('/sys/class/power_supply').glob('BAT*'):
            try: r.update(bat=int((b / 'capacity').read_text()), chg=(b / 'status').read_text().strip() == 'Charging')
            except (OSError, ValueError): pass
        return r
    # USB sticks open by themselves when plugged in.
    @staticmethod
    def usb():
        was = None
        while True:
            if Apps.more_apps(): tell('PHONE.fresh')
            now = sorted(p.parent.name + '/' + p.name for p in Path('/sys/block').glob('sd*/sd*'))
            if now != was:
                if was is not None: time.sleep(1.5)
                for d in Machine.disks(all=1):
                    if d['rm'] and not d['busy']:
                        for q in d['parts']:
                            if run('udisksctl', 'mount', '-b', '/dev/' + q, '--no-user-interaction').returncode == 0 and was is not None: say('وُصل قرص خارجي', 'افتح «ملفات الجهاز» لتصفحه.')
                was = now
            time.sleep(2)
    @staticmethod
    def power(v):
        # The page has gone dark; what lies under it goes dark too, so nothing flashes on the way out.
        if v in ('poweroff', 'reboot'): run('xsetroot', '-solid', '#000000', t=3)
        if v in ('poweroff', 'reboot', 'suspend'): run('systemctl', v)
        return 1
    # Saving power, balanced, or fast.
    @staticmethod
    def mode(v=None):
        b = 'org.freedesktop.UPower.PowerProfiles'; a = (b, '/org/freedesktop/UPower/PowerProfiles', b); L = ('power-saver', 'balanced', 'performance')
        if v in L: run('busctl', 'set-property', *a, 'ActiveProfile', 's', v)
        o = run('busctl', 'get-property', *a, 'ActiveProfile', 'Profiles', t=6).stdout; m = re.search(r'^s "([\w-]+)"', o)
        return {'cur': m[1] if m else '', 'all': [x for x in L if f'"{x}"' in o]}
    # ---- disks and setting ufast up on this computer (only from the disc or USB stick)
    @staticmethod
    def disks(_=None, all=0):
        try: J = json.loads(run('lsblk', '-J', '-b', '-o', 'NAME,SIZE,MODEL,TYPE,RO,RM,MOUNTPOINTS,LABEL,FSTYPE').stdout)['blockdevices']
        except Exception: return []
        L = []
        for d in J:
            if d['type'] != 'disk' or d['ro'] or d['size'] < (0 if all else 8e9): continue
            k = d.get('children') or []; busy = any(m for x in [d] + k for m in (x.get('mountpoints') or []) if m)
            L.append({'n': d['name'], 's': d['size'], 'm': (d['model'] or '').strip(), 'rm': d['rm'], 'busy': busy, 'parts': [x['name'] for x in k if x.get('fstype')], 'has': [x.get('label') or x.get('fstype') or '' for x in k]})
        return L
    @staticmethod
    def setup(v):
        if not LIVE or v not in [d['n'] for d in Machine.disks() if not d['busy']]: return 0
        def work():
            p = subprocess.Popen(['sudo', '-n', '/usr/lib/ufast/setup-disk', '/dev/' + v], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); last = ''
            for l in p.stdout:
                l = l.strip(); last = l or last
                if l.startswith('@'): tell('PC.setup', *l[1:].split(' ', 1))
                else: print(l, file=sys.stderr)
            tell('PC.setup', '100' if p.wait() == 0 else 'fail', last)
        threading.Thread(target=work, daemon=True).start(); return 1

# What the person chose, put back at every start.
class Prefs:
    v = {'zoom': 100, 'night': 0, 'off': 0, 'rot': 'normal', 'kb': 'us,ara', 'tap': 1, 'nat': 0, 'speed': 0, 'left': 0, **load('prefs.json', {})}
    @classmethod
    def set(c, a): c.v.update({k: x for k, x in a.items() if k in c.v}); store('prefs.json', c.v); c.apply(a); return c.v
    @classmethod
    def apply(c, a=None):
        a = a or c.v; v = c.v; out = Machine.screens()['out']
        if 'night' in a and out: k = max(0, min(100, int(v['night']))) / 100; run('xrandr', '--output', out, '--gamma', f'1:{1 - .22 * k:.2f}:{1 - .5 * k:.2f}')
        if 'rot' in a and out and v['rot'] in ('normal', 'left', 'right', 'inverted'): run('xrandr', '--output', out, '--rotate', v['rot'])
        if 'off' in a: m = max(0, int(v['off'])) * 60; run('xset', *(['dpms', str(m), str(m), str(m)] if m else ['-dpms']))
        if 'kb' in a and re.fullmatch(r'[a-z]{2,3}(,[a-z]{2,3}){0,2}', str(v['kb'])): run('setxkbmap', '-layout', v['kb'], '-option', '', '-option', 'grp:alt_shift_toggle')
        if 'zoom' in a: ui(lambda: desk.setZoomFactor(max(75, min(200, int(v['zoom']))) / 100))
        if {'tap', 'nat', 'speed', 'left'} & set(a):
            for i in run('xinput', 'list', '--id-only').stdout.split():
                p = run('xinput', 'list-props', i).stdout
                for n, x in (('libinput Tapping Enabled', int(v['tap'])), ('libinput Natural Scrolling Enabled', int(v['nat'])), ('libinput Accel Speed', max(-1, min(1, float(v['speed']) / 100))), ('libinput Left Handed Enabled', int(v['left']))):
                    if n + ' (' in p: run('xinput', 'set-prop', i, n, str(x))
    get = classmethod(lambda c, _=None: c.v)

class Net:
    nm = Machine.nm
    @classmethod
    def info(c, _=None):
        D = []
        for l in Machine.nm('-t', '-f', 'DEVICE,TYPE,STATE,CONNECTION', 'device').stdout.splitlines():
            t = Machine.cut(l)
            if len(t) < 4 or t[1] not in ('wifi', 'ethernet'): continue
            i = {}
            for q in Machine.nm('-t', '-f', 'GENERAL.HWADDR,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS', 'device', 'show', t[0]).stdout.splitlines():
                k, _, x = q.partition(':'); k = k.split('[')[0]; i[k] = (i[k] + '، ' if k in i else '') + x.replace('\\:', ':')
            D.append({'d': t[0], 't': t[1], 'on': t[2] == 'connected', 'c': t[3], 'ip': i.get('IP4.ADDRESS', ''), 'gw': i.get('IP4.GATEWAY', ''), 'dns': i.get('IP4.DNS', ''), 'mac': i.get('GENERAL.HWADDR', '')})
        S = [Machine.cut(l) for l in Machine.nm('-t', '-f', 'NAME,UUID,TYPE', 'connection', 'show').stdout.splitlines()]
        return {'dev': D, 'radio': Machine.nm('radio', 'wifi').stdout.strip() == 'enabled', 'saved': [[s[0], s[1]] for s in S if len(s) > 2 and s[2] == '802-11-wireless' and s[0] != 'Hotspot'],
                'hot': [Machine.cut(l)[1] for l in Machine.nm('-s', '-t', '-f', '802-11-wireless.ssid,802-11-wireless-security.psk', 'connection', 'show', 'Hotspot').stdout.splitlines()] if any(s[0] == 'Hotspot' for s in S) else None}
    @classmethod
    def radio(c, on): Machine.nm('radio', 'wifi', 'on' if on else 'off'); return 1
    @classmethod
    def forget(c, u): return Machine.nm('connection', 'delete', 'uuid', u).returncode == 0
    @classmethod
    def drop(c, d): return Machine.nm('device', 'disconnect', d).returncode == 0
    @classmethod
    def hidden(c, a): return Machine.nm('--wait', '30', 'device', 'wifi', 'connect', a['s'], *(['password', a['p']] if a.get('p') else []), 'hidden', 'yes', t=45).returncode == 0
    @classmethod
    def spot(c, a):
        if not a: return Machine.nm('connection', 'down', 'Hotspot').returncode == 0
        return Machine.nm('--wait', '20', 'device', 'wifi', 'hotspot', 'ssid', a['s'], 'password', a['p'], t=30).returncode == 0
    # A family resolver (1.1.1.3) answers nothing for adult and harmful sites.
    @classmethod
    def dns(c, a):
        f = {'family': '1.1.1.3 1.0.0.3', 'fast': '1.1.1.1 1.0.0.1', 'auto': ''}.get(a['k'], a.get('v', ''))
        if f and not re.fullmatch(r'[\d. ]{7,60}', f): return False
        r = Machine.nm('connection', 'modify', a['c'], 'ipv4.dns', f, 'ipv4.ignore-auto-dns', 'yes' if f else 'no', 'ipv6.ignore-auto-dns', 'yes' if f else 'no').returncode
        return r == 0 and Machine.nm('connection', 'up', a['c']).returncode == 0

class Blue:
    MAC = re.compile(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}')
    @staticmethod
    def ctl(*a, t=20): return run('bluetoothctl', *a, t=t, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout
    @classmethod
    def state(c, _=None):
        if not list(Path('/sys/class/bluetooth').glob('hci*')): return None
        s = c.ctl('show', t=5); L = []
        for l in c.ctl('devices', t=5).splitlines():
            m = re.match(r'Device (\S+) (.*)', l)
            if not m or not c.MAC.fullmatch(m[1]): continue
            i = c.ctl('info', m[1], t=5); g = lambda k: f'{k}: yes' in i; b = re.search(r'Battery Percentage: \S+ \((\d+)\)', i); k = re.search(r'Icon: (\S+)', i)
            named = m[2].replace('-', ':') != m[1]
            if named or g('Paired'): L.append([m[1], m[2], g('Paired'), g('Connected'), int(b[1]) if b else None, k[1] if k else ''])
        n = re.search(r'Alias: (.*)', s)
        return {'on': 'Powered: yes' in s, 'name': n[1] if n else '', 'seen': 'Discoverable: yes' in s, 'l': sorted(L, key=lambda x: (not x[3], not x[2], x[1]))}
    @classmethod
    def power(c, on):
        if on: run('rfkill', 'unblock', 'bluetooth'); time.sleep(.6)
        c.ctl('power', 'on' if on else 'off')
        if not on: run('rfkill', 'block', 'bluetooth')
        return 1
    @classmethod
    def scan(c, _=None): c.ctl('--timeout', '9', 'scan', 'on', t=14); return c.state()
    @classmethod
    def seen(c, on): c.ctl('discoverable', 'on' if on else 'off'); return 1
    said = queue.Queue()
    @classmethod
    def answer(c, *a):
        while not c.said.empty(): c.said.get()
        tell('PC.code', *a)
        try: return c.said.get(timeout=40)
        except queue.Empty: return ''
    # Pairs. When both devices show a code, the user says whether it is the same; an old device may ask for its number.
    @classmethod
    def pair(c, m):
        if not c.MAC.fullmatch(m): return False
        p = subprocess.Popen(['bluetoothctl', '--agent', 'KeyboardDisplay'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env={**os.environ, 'LC_ALL': 'C.UTF-8'}); w = lambda x: (p.stdin.write(x + '\n'), p.stdin.flush())
        k = threading.Timer(75, p.kill); k.daemon = True; k.start(); ok = False; step = 0; done = set(); buf = ''
        try:
            while d := os.read(p.stdout.fileno(), 4096):
              # Questions come without a line end.
              *L, buf = re.split(r'\r?\n|(?<=yes/no\):)|(?<=PIN code:)', buf + d.decode('utf-8', 'replace'))
              for l in L:
                l = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]|[\x01\x02\r]', '', l)
                # The system forgets a device half a minute after the search, so it is looked for again before pairing.
                if step == 0 and 'Agent registered' in l: step = 1; w('pairable on'); w('devices'); w('scan on')
                elif step == 1 and f'Device {m}' in l: step = 2; w('pair ' + m)
                q = re.search(r'(?:Passkey|PIN code|passkey)\D*(\d{4,6})', l); t = l.split('(')[0]
                if re.search(r'Confirm passkey|Accept pairing|Authorize service|Enter PIN code', l):
                    if t in done: continue
                    done.add(t)
                    if 'Enter PIN' in l: w(c.answer('pin') or '0000')
                    else: w('yes' if 'Confirm' not in l or not q or not int(q[1]) or c.answer('same', q[1]) else 'no')
                elif q and q[1] not in done: done.add(q[1]); tell('PC.code', 'type', q[1])
                if 'Pairing successful' in l or 'AlreadyExists' in l: ok = True; break
                if 'Failed to pair' in l: raise EOFError
              if ok: break
        except EOFError: pass
        finally: k.cancel(); p.kill()
        if ok: c.ctl('trust', m); c.ctl('connect', m, t=20)
        return ok
    @classmethod
    def do(c, a):
        if a['do'] not in ('connect', 'disconnect', 'remove') or not c.MAC.fullmatch(a['m']): return False
        o = c.ctl(a['do'], a['m'], t=25); return 'successful' in o.lower() or 'removed' in o.lower()

class Snd:
    OWN = [('HDMI|DisplayPort', 'سماعة الشاشة'), ('Headphone', 'سماعة الرأس'), ('Headset', 'سماعة الرأس'), ('Speaker', 'سماعة الجهاز'), ('Mic', 'ميكروفون الجهاز')]
    @classmethod
    def name(c, p, out):
        d = p.get('node.description') or p.get('node.name') or ''
        if not re.match(r'alsa_(in|out)put\.(pci|platform)', p.get('node.name') or ''): return d
        return next((a for k, a in c.OWN if re.search(k, d + ' ' + (p.get('device.profile.description') or ''))), 'سماعة الجهاز' if out else 'ميكروفون الجهاز')
    @staticmethod
    def list(_=None):
        try: J = json.loads(run('pw-dump', t=5).stdout)
        except Exception: return None
        cur = {}
        for k, n in (('Audio/Sink', '@DEFAULT_AUDIO_SINK@'), ('Audio/Source', '@DEFAULT_AUDIO_SOURCE@')): m = re.match(r'id (\d+)', run('wpctl', 'inspect', n, t=4).stdout); cur[k] = int(m[1]) if m else 0
        R = {'Audio/Sink': [], 'Audio/Source': []}
        for o in J:
            p = (o.get('info') or {}).get('props') or {}; k = p.get('media.class')
            if k in R: R[k].append([o['id'], Snd.name(p, k == 'Audio/Sink'), o['id'] == cur[k]])
        for L in R.values():
            for x in [x for x in L if sum(y[1] == x[1] for y in L) > 1]: x[1] += ' ' + ar(1 + sum(y[1].startswith(x[1] + ' ') for y in L))
        m = re.search(r'([\d.]+)', run('wpctl', 'get-volume', '@DEFAULT_AUDIO_SOURCE@', t=4).stdout)
        return {'out': R['Audio/Sink'], 'in': R['Audio/Source'], 'mic': round(float(m[1]) * 100) if m else None}
    @staticmethod
    def use(i): return run('wpctl', 'set-default', str(int(i))).returncode == 0
    @staticmethod
    def mic(v): run('wpctl', 'set-volume', '@DEFAULT_AUDIO_SOURCE@', f'{max(0, min(100, int(v))) / 100}'); return 1

class Box:
    @staticmethod
    def time(_=None):
        o = dict(l.split('=', 1) for l in run('timedatectl', 'show').stdout.splitlines() if '=' in l); return {'tz': o.get('Timezone', ''), 'ntp': o.get('NTP') == 'yes', 'ok': o.get('NTPSynchronized') == 'yes', 'host': socket.gethostname()}
    @staticmethod
    def tz(v): r = re.fullmatch(r'[A-Za-z_+\-/0-9]+', v or '') and run('timedatectl', 'set-timezone', v).returncode == 0; r and (time.tzset(),); return bool(r)
    @staticmethod
    def ntp(on): return run('timedatectl', 'set-ntp', 'true' if on else 'false').returncode == 0
    @staticmethod
    def clock(v): return bool(re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d', v)) and run('timedatectl', 'set-time', v + ':00').returncode == 0
    @staticmethod
    def host(v): return bool(re.fullmatch(r'[a-z0-9][a-z0-9\-]{0,30}', v)) and run('hostnamectl', 'set-hostname', v).returncode == 0
    @staticmethod
    def haspw(_=None): return run('sudo', '-n', '-k', 'true').returncode != 0
    # The computer's password: guards installing with sudo. Until one is set, sudo asks nothing.
    @staticmethod
    def passwd(a):
        new = a.get('n') or ''
        if len(new) < 4 or '\n' in new or ':' in new[:0]: return 'short'
        if Box.haspw(): r = run('sudo', '-k', '-S', '-p', '', '/usr/lib/ufast/account', input=(a.get('o') or '') + '\n' + new + '\n')
        else: r = run('sudo', '-n', '/usr/lib/ufast/account', input=new + '\n')
        return 'ok' if r.returncode == 0 else 'wrong'
    @staticmethod
    def space(_=None):
        s = lambda p: int((run('ionice', '-c3', 'nice', '-n19', 'du', '-sbx', str(p), t=60).stdout or '0').split()[0] or 0) if p.exists() else 0
        d = shutil.disk_usage(HOME); return {'all': d.total, 'free': d.free, 'l': [['البرامج المثبّتة', s(HOME / '.local/share/flatpak')], ['التنزيلات', s(DOWN)], ['الصور', s(HOME / 'الصور')], ['المستندات', s(HOME / 'المستندات')], ['ملفات مؤقتة', s(HOME / '.cache')], ['المحذوفات', s(HOME / '.local/share/Trash')]]}
    # Why is it slow? The kernel's own count of how long programs waited for the processor, the memory and the disk in the last minute,
    # the programs that take the most, and how fast the stick reads now. Told in plain words; nothing leaves the computer.
    @staticmethod
    def slow(_=None):
        w = {}
        for k in ('cpu', 'memory', 'io'):
            try: w[k] = float(re.search(r'some .*?avg60=([\d.]+)', open('/proc/pressure/' + k).read())[1])
            except (OSError, TypeError): w[k] = None
        m = {k: int(x) * 1024 for k, x in re.findall(r'(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)', open('/proc/meminfo').read())}; tick = os.sysconf('SC_CLK_TCK'); page = os.sysconf('SC_PAGE_SIZE')
        def look():
            o = {}
            for q in Path('/proc').glob('[0-9]*'):
                try: t = (q / 'stat').read_text(); f = t[t.rindex(')') + 2:].split(); o[q.name] = (t[t.index('(') + 1:t.rindex(')')], int(f[11]) + int(f[12]), int(f[21]) * page)
                except (OSError, ValueError): pass
            return o
        a = look(); time.sleep(2); b = look(); c, r = {}, {}
        for i, (n, t, z) in b.items():
            n = 'ufast' if n.startswith(('QtWebEngine', 'python3')) else n; r[n] = r.get(n, 0) + z
            if i in a: c[n] = c.get(n, 0) + (t - a[i][1]) / tick / 2 / (os.cpu_count() or 1) * 100
        v = None
        try:
            with open('/run/ufast/medium/ufast/system.squashfs', 'rb', 0) as f:
                z = os.fstat(f.fileno()).st_size; got = 0; t = time.time()
                while got < 24 << 20 and time.time() - t < 4:
                    at = secrets.randbelow(max(1, z >> 20)) << 20; os.posix_fadvise(f.fileno(), at, 1 << 20, os.POSIX_FADV_DONTNEED); f.seek(at); got += len(f.read(1 << 20))
                v = got / (time.time() - t) / 1048576
        except OSError: pass
        top = lambda d, k: [[n, round(x, k) if k else int(x)] for n, x in sorted(d.items(), key=lambda x: -x[1])[:3]]
        return {'w': w, 'mem': [m['MemTotal'] - m['MemAvailable'], m['MemTotal']], 'swap': [m['SwapTotal'] - m['SwapFree'], m['SwapTotal']], 'cpu': top(c, 1), 'ram': top(r, 0), 'read': v and round(v, 1), 'up': int(float(open('/proc/uptime').read().split()[0]))}
    # The bin is emptied here, by its own two folders: the desktop's usual tool for it needs a service that ufast does not carry.
    @staticmethod
    def bin():
        for d in ('files', 'info', 'expunged'):
            d = HOME / '.local/share/Trash' / d
            if d.is_symlink() or not d.is_dir(): continue
            for x in d.iterdir():
                try: shutil.rmtree(x) if x.is_dir() and not x.is_symlink() else x.unlink()
                except OSError as e: print('bin', repr(e), file=sys.stderr)
    @staticmethod
    def clean(_=None):
        # The engine's own store is never emptied while it runs: that cut every open page, the desktop first of all, off from the system beneath
        # it, and the pictures and most buttons were gone until a restart. It is emptied at the next start, before anything uses it.
        store('sweep.json', 1)
        for d in ('ufast/appicon', 'thumbnails', 'pip', 'mesa_shader_cache'): shutil.rmtree(HOME / '.cache' / d, ignore_errors=True)
        threading.Thread(target=lambda: (Box.bin(), run('flatpak', 'uninstall', '--user', '--unused', '-y', t=600)), daemon=True).start(); return 1
    @staticmethod
    def clip(t=None):
        if t is not None: return (subprocess.run(['xclip', '-selection', 'clipboard'], input=t, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), 1)[1]
        return run('xclip', '-o', '-selection', 'clipboard', t=3).stdout

# Real shells for the terminal window.
class Term:
    all = {}; n = 0
    @classmethod
    def new(c, a):
        import pty, fcntl, termios, struct
        c.n += 1; i = str(c.n); pid, fd = pty.fork()
        if pid == 0:
            g = lambda k: re.sub(r'[^ -~]', '', str(a.get(k) or ''))[:60]
            os.chdir(HOME); e = {**os.environ, 'TERM': 'xterm-256color', 'COLORTERM': 'truecolor', 'LANG': 'ar_SA.UTF-8', 'LC_MESSAGES': 'C.UTF-8', 'LC_TIME': 'C.UTF-8', 'LC_NUMERIC': 'C.UTF-8', 'LANGUAGE': 'en', 'UFAST_TERM': '2', 'UFAST_KEY': g('key'), 'UFAST_LANG': 'en' if a.get('lang') == 'en' else 'ar', 'UFAST_HIJRI': g('hj'), 'UFAST_PRAYER': g('pr')}; e.pop('LC_ALL', None)
            sh = ['bash', '--rcfile', str(HERE / 'shellrc'), '-i']
            os.execvpe('bash', ['bash', '-c', a['run'] + f'; echo; UFAST_QUIET=1 exec {shlex.join(sh)}'] if a.get('run') else sh, e)
        c.all[i] = (pid, fd); c.size({'i': i, **a}); return i
    @classmethod
    def size(c, a):
        import fcntl, termios, struct
        t = c.all.get(a['i']); t and fcntl.ioctl(t[1], termios.TIOCSWINSZ, struct.pack('HHHH', int(a.get('h') or 24), int(a.get('w') or 80), 0, 0)); return 1
    @classmethod
    def write(c, a): t = c.all.get(a['i']); t and os.write(t[1], a['d'].encode()); return 1
    @classmethod
    def end(c, i):
        t = c.all.pop(i, None)
        if t:
            try: os.kill(t[0], signal.SIGHUP); os.close(t[1]); os.waitpid(t[0], os.WNOHANG)
            except OSError: pass
        return 1

class Tunes:
    # Sounds and films of the person, for the player. They are only read, and only those found here can be asked for.
    X = {**dict.fromkeys('.mp3 .m4a .aac .ogg .oga .opus .flac .wav'.split(), 0), **dict.fromkeys('.mp4 .m4v .webm .mkv .mov .3gp'.split(), 1)}; T = {'.mkv': 'video/webm', '.mov': 'video/mp4', '.opus': 'audio/ogg', '.m4a': 'audio/mp4', '.flac': 'audio/flac', '.oga': 'audio/ogg'}; all = {}
    @classmethod
    def put(c, f): i = hashlib.sha256(str(f).encode(errors='surrogateescape')).hexdigest()[:16]; c.all[i] = Path(f); return i
    @classmethod
    def scan(c, _=None, most=6000, t=6.):
        end = time.time() + t; use = [m for l in open('/proc/mounts') if (m := l.split()[1].replace('\\040', ' ')).startswith(('/media/', '/run/media/'))]; Q = [(str(HOME), 0)] + [(m, 0) for m in use]; L = []; more = 0
        while Q:
            d, n = Q.pop(0)
            if len(L) >= most or time.time() > end: more = 1; break
            try: E = list(os.scandir(d))
            except OSError: continue
            for e in E:
                if e.name.startswith(('.', '$')) or e.name in ('snap', 'node_modules', 'System Volume Information', 'ufast-updates'): continue
                try:
                    if e.is_dir(follow_symlinks=False): n < 7 and Q.append((e.path, n + 1)); continue
                    v = c.X.get(os.path.splitext(e.name)[1].lower())
                    if v is None: continue
                    z = e.stat()
                    if z.st_size < 4096: continue
                except OSError: continue
                L.append([c.put(e.path), e.name, 'ملفاتي' if d == str(HOME) else os.path.basename(d), z.st_size, int(z.st_mtime * 1000), v])
        return {'l': L[:most], 'more': more}

class Files:
    KIND = {'image': 'صورة', 'video': 'فيديو', 'audio': 'صوت'}
    @staticmethod
    def safe(p):
        q = Path(os.path.abspath(p or HOME)); r = Path(os.path.realpath(q))
        for b in (HOME, Path('/media'), Path('/run/media')):
            if r == b or b in r.parents: return r
        raise ValueError('outside')
    @classmethod
    def ls(c, p):
        d = c.safe(p); L = []
        for x in sorted(d.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            if x.name.startswith('.'): continue
            try: s = x.stat()
            except OSError: continue
            L.append([x.name, x.is_dir(), s.st_size, int(s.st_mtime * 1000), (mimetypes.guess_type(x.name)[0] or '')])
        use = [m for l in open('/proc/mounts') if (m := l.split()[1].replace('\\040', ' ')).startswith(('/media/', '/run/media/'))]
        return {'at': str(d), 'home': str(HOME), 'up': str(d.parent) if d != HOME and str(d) not in use else None, 'l': L[:3000], 'usb': use}
    @classmethod
    def open(c, p):
        f = c.safe(p); t = mimetypes.guess_type(f.name)[0] or ''
        if f.is_file() and Pkg.kind(f): tell('PC.pkg', Pkg.info(f)); return 1
        if f.is_file() and f.suffix.lower() in Tunes.X: v = Tunes.X[f.suffix.lower()]; i = Tunes.put(f); tell('MP.file', i, f.name, 'ملفاتي' if f.parent == HOME else f.parent.name, f.stat().st_size, v); return 1
        if t.split('/')[0] in ('image', 'video', 'audio', 'text') or t in ('application/pdf', 'application/json'): ui(lambda: browser().tab(QUrl.fromLocalFile(str(f)))); return 1
        return 1 if run('xdg-open', str(f)).returncode == 0 else 0
    @classmethod
    def trash(c, p):
        f = c.safe(p)
        if f in (HOME, DOWN) or f.parent == Path('/media'): return 0
        return 1 if run('gio', 'trash', str(f)).returncode == 0 else 0
    @classmethod
    def mkdir(c, a): (c.safe(a['at']) / Path(a['n']).name).mkdir(exist_ok=True); return 1
    @classmethod
    def paste(c, a):
        s = c.safe(a['f']); t = c.safe(a['at']) / s.name; k = 1
        while t.exists(): t = c.safe(a['at']) / f'{s.stem} ({k}){s.suffix}'; k += 1
        if s in t.parents: return 0
        if a.get('cut'): shutil.move(str(s), str(t))
        elif s.is_dir(): shutil.copytree(s, t)
        else: shutil.copy2(s, t)
        return 1
    @staticmethod
    def eject(p): return 1 if run('udiskctl', 'x').returncode == 0 or run('umount', p).returncode == 0 else 0

# Keyboard language: Arabic and English in one layout set.
class Keys:
    x = None
    @classmethod
    def open(c):
        if c.x is None:
            c.l = ctypes.CDLL('libX11.so.6'); c.l.XOpenDisplay.restype = ctypes.c_void_p; c.x = c.l.XOpenDisplay(None)
        return ctypes.c_void_p(c.x)
    lk = threading.Lock()
    @classmethod
    def get(c):
        with c.lk:
            b = (ctypes.c_ubyte * 32)(); c.l and 0 if c.x else c.open(); c.l.XkbGetState(c.open(), 0x100, b); return b[0]
    @classmethod
    def flip(c, _=None):
        g = 0 if c.get() else 1
        with c.lk: c.l.XkbLockGroup(c.open(), 0x100, g); c.l.XSync(c.open(), 0)
        return g

# ---- system updates: a tiny squashfs layer dropped on the stick overrides the base, so a fix is a small file, not a whole new disc.
class Up:
    DIR = '/run/ufast/medium/ufast-updates'
    # The desktop says that it is well some time after it opened. «watch» waits for this word before it trusts a new version.
    @staticmethod
    def well(_=None):
        try: (Path(os.environ.get('XDG_RUNTIME_DIR') or '/run/user/1000') / 'ufast-well').write_text('1')
        except OSError as e: print('well', repr(e), file=sys.stderr)
        return 1
    # A version that did not work here and was set aside: told once
    @staticmethod
    def fell(_=None):
        for f in (Up.DIR + '/fell', '/var/lib/ufast/fell'):
            try: return open(f, encoding='utf-8').read().strip()
            except OSError: pass
        return ''
    @staticmethod
    def _find():
        roots = [DOWN, HOME, Path('/run/ufast/medium')]
        for base in (Path('/media'), Path('/run/media')):
            try:
                for u in base.iterdir():
                    roots.append(u)
                    try: roots += [x for x in u.iterdir() if x.is_dir()]
                    except OSError: pass
            except OSError: pass
        found = {}
        for r in roots:
            try:
                for f in os.listdir(r):
                    if f.startswith('ufast-upd-') and f.endswith('.squashfs'): found.setdefault(f, str(Path(r) / f))
            except OSError: pass
        return found
    @staticmethod
    def info(_=None):
        try: ver = open('/opt/ufast/version').read().strip()
        except OSError: ver = ''
        inst = sorted(x for x in os.listdir(Up.DIR) if x.endswith('.squashfs')) if os.path.isdir(Up.DIR) else []
        avail = [[k, v] for k, v in Up._find().items() if k not in inst]
        try: keep = any(l.split()[1] == '/run/ufast/data' and l.split()[2] != 'tmpfs' for l in open('/proc/mounts'))
        except OSError: keep = False
        return {'ver': ver, 'inst': inst, 'avail': avail, 'live': os.path.exists('/run/ufast/live'), 'keep': keep, 'saving': os.path.exists('/run/ufast/saving'), 'room': os.path.exists('/run/ufast/medium/ufast-data.img')}
    lk = threading.Lock()
    @staticmethod
    def install(a):
        if not Up.lk.acquire(blocking=False): return {'ok': False, 'why': 'busy'}
        try: return Up._install(a)
        finally: Up.lk.release()
    @staticmethod
    def online(a):
        if not Up.lk.acquire(blocking=False): return {'ok': False, 'why': 'busy'}
        try: return Up._online(a)
        finally: Up.lk.release()
    @staticmethod
    def _install(a):
        p = (a or {}).get('path') or ''
        if not p.endswith('.squashfs') or not os.path.isfile(p): return {'ok': False, 'why': 'type'}
        r = run('sudo', '-n', '/usr/lib/ufast/guard', 'update', p, t=900)
        return {'ok': r.returncode == 0, 'name': os.path.basename(p), 'why': '' if r.returncode == 0 else {6: 'sig', 7: 'ro', 8: 'again', 9: 'iso', 10: 'room'}.get(r.returncode, 'fail')}
    @staticmethod
    def remove(a):
        r = run('sudo', '-n', '/usr/lib/ufast/guard', 'updrm', os.path.basename((a or {}).get('name', '') or 'x'), t=30)
        return {'ok': r.returncode == 0}
    # Lists from the server come in an envelope signed by the maker. Where the server is may change: a signed list says so, and that is remembered.
    HUB = 'https://raw.githubusercontent.com/meloodguy-lab/ufast-updates/main/'; OK = re.compile(r'https://[a-z0-9.-]+/[\w./-]*')
    @classmethod
    def base(c):
        try: h = (DATA / 'hub').read_text().strip()
        except OSError: h = ''
        return h if c.OK.fullmatch(h) and h.endswith('/') else c.HUB
    @staticmethod
    def true(name, d, sig):
        import tempfile
        if len(sig) != 64: return False
        def num(v): v = v.lstrip(b'\0') or b'\0'; v = (b'\0' if v[0] > 127 else b'') + v; return b'\x02' + bytes([len(v)]) + v
        b = num(sig[:32]) + num(sig[32:])
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / 'm').write_bytes(f'ufast-file-1\n{name}\n'.encode() + d.encode()); (t / 's').write_bytes(b'\x30' + bytes([len(b)]) + b)
            return run('openssl', 'dgst', '-sha256', '-verify', '/usr/lib/ufast/update.pub', '-signature', str(t / 's'), str(t / 'm'), t=15).returncode == 0
    @classmethod
    def feed(c, name):
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request(c.base() + 's/' + name, headers={'User-Agent': 'ufast'}), timeout=15) as r: o = json.loads(r.read(1_000_000).decode('utf-8'))
        if not c.true(name, o['d'], base64.b64decode(o['s'])): raise PermissionError('signature')
        o = json.loads(o['d']); h = str(o.get('home', ''))
        if name == 'latest' and h != c.base() and c.OK.fullmatch(h) and h.endswith('/'): (DATA / 'hub').write_text(h)
        return o
    @staticmethod
    def _newer(a, b):
        f = lambda v: [int(x) for x in re.findall(r'\d+', str(v))]
        return f(a) > f(b)
    @staticmethod
    def check(_=None):
        # Ask the update server (public GitHub) if there's a newer version — like «Windows Update».
        import urllib.request, urllib.error
        try: cur = open('/opt/ufast/version').read().strip()
        except OSError: cur = ''
        try:
            m = Up.feed('latest')
        except PermissionError: return {'ok': False, 'why': 'sig'}
        except urllib.error.HTTPError as e:
            if e.code == 404: return {'ok': True, 'cur': cur, 'new': '', 'avail': False, 'notes': '', 'file': '', 'sha256': '', 'size': 0}
            return {'ok': False, 'why': 'net'}
        except Exception: return {'ok': False, 'why': 'net'}
        new = str(m.get('version', ''))
        bad = bool(new) and Up.fell().split('|')[0] == new
        return {'ok': True, 'cur': cur, 'new': new, 'bad': bad and Up._newer(new, cur), 'avail': bool(new) and not bad and Up._newer(new, cur),
                'notes': str(m.get('notes', ''))[:4000], 'file': os.path.basename(str(m.get('file', ''))), 'sha256': str(m.get('sha256', '')).lower(), 'size': m.get('size', 0)}
    # where the speed check reads: the present update file, a few seconds of it
    @staticmethod
    def piece():
        try: f = os.path.basename(str(Up.feed('latest').get('file', '')))
        except Exception: f = ''
        return Up.base() + ('updates/' + f if re.fullmatch(r'ufast-upd-[\w.-]+\.squashfs', f) else 'latest.json')
    @staticmethod
    def _online(a):
        # Download the small update over https, verify its SHA-256, then hand it to the safe installer.
        import urllib.request, hashlib
        a = a or {}; file = os.path.basename(a.get('file', '') or ''); sha = (a.get('sha256', '') or '').lower()
        if not re.fullmatch(r'ufast-upd-[\w.-]+\.squashfs', file) or not re.fullmatch(r'[0-9a-f]{64}', sha): return {'ok': False, 'why': 'sha'}
        tmp = str(DATA / file)
        try:
            n = [0, 0.]; z = int(a.get('size') or 0)
            with open(tmp, 'wb') as f:
                def give(d):
                    f.write(d); n[0] += len(d)
                    if z and time.time() - n[1] > .4: n[1] = time.time(); tell('PC.upn', min(99, round(n[0] / z * 100)))
                pull.pull(Up.base() + 'updates/' + file, give)
            tell('PC.upn', 100)
        except Exception:
            try: os.remove(tmp)
            except OSError: pass
            return {'ok': False, 'why': 'net'}
        h = hashlib.sha256()
        with open(tmp, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''): h.update(chunk)
        if h.hexdigest() != sha:
            os.remove(tmp); return {'ok': False, 'why': 'sha'}
        r = run('sudo', '-n', '/usr/lib/ufast/guard', 'update', tmp, t=900)
        try: os.remove(tmp)
        except OSError: pass
        return {'ok': r.returncode == 0, 'name': file, 'why': '' if r.returncode == 0 else {6: 'sig', 7: 'ro', 8: 'again', 9: 'iso', 10: 'room'}.get(r.returncode, 'fail')}

# The graphics card. NVIDIA's own driver is large, so it comes only when asked for, as a layer on the stick that is woken at the next start.
class Gpu:
    LAYER = Path(Up.DIR); busy = {}; HEAVY = {'com.valvesoftware.Steam', 'com.heroicgameslauncher.hgl', 'net.lutris.Lutris', 'com.usebottles.bottles', 'org.blender.Blender', 'com.obsproject.Studio', 'org.godotengine.Godot', 'org.kde.kdenlive', 'org.prismlauncher.PrismLauncher', 'com.blackmagic.Resolve'}
    @staticmethod
    def now():
        try: return Path('/run/ufast/gpu').read_text().strip()
        except OSError: return ''
    @staticmethod
    def cards():
        L = []
        for d in sorted(Path('/sys/bus/pci/devices').glob('*')) if Path('/sys/bus/pci/devices').is_dir() else []:
            try:
                if not (d / 'class').read_text().startswith('0x03'): continue
                v, i = (d / 'vendor').read_text().strip()[2:], (d / 'device').read_text().strip()[2:]; n = run('lspci', '-mm', '-s', d.name, t=8).stdout; q = re.findall(r'"([^"]*)"', n); m = re.search(r'\[(.+)\]', q[2]) if len(q) > 2 else None
                L.append({'v': v, 'id': i, 'n': (m[1] if m else q[2] if len(q) > 2 else v + ':' + i), 'by': q[1].split(' ')[0] if len(q) > 1 else '', 'drv': (d / 'driver').resolve().name if (d / 'driver').exists() else '', 'main': (d / 'boot_vga').exists() and (d / 'boot_vga').read_text().strip() == '1'})
            except (OSError, IndexError) as e: print('gpu', repr(e), file=sys.stderr)
        return L
    @classmethod
    def info(c, _=None):
        L = c.cards(); T = dict(l.split() for l in (HERE / 'gpu.ids').read_text().splitlines() if l.strip()) if (HERE / 'gpu.ids').exists() else {}; nv = [x for x in L if x['v'] == '10de']; k = next((T[x['id']] for x in nv if x['id'] in T), '')
        try: f = shutil.disk_usage('/run/ufast/medium').free
        except OSError: f = 0
        return {'cards': L, 'nv': bool(nv), 'kind': k, 'state': c.now(), 'have': [x for x in ('nvidia-580', 'nvidia-580c') if (c.LAYER / f'{x}.squashfs').exists()], 'free': f, 'live': os.path.exists('/run/ufast/live'), 'busy': c.busy, 'kernel': os.uname().release == '7.3.0-23-generic', 'both': len(L) > 1 and any(x['v'] != '10de' for x in L), 'ext': c.ext()}
    @staticmethod
    def ext(): v = Gpu.now().split(' '); return len(v) > 1 and v[0] == 'on' and any((b / f'flatpak/runtime/org.freedesktop.Platform.GL.nvidia-{v[1].replace(".", "-")}').is_dir() for b in (HOME / '.local/share', Path('/var/lib')))
    # Each layer is listed on the update server in pieces; they flow straight to the stick, and the whole must match its fingerprint.
    @classmethod
    def fetch(c, a=None):
        import urllib.request
        if c.busy: return 0
        i = c.info(); W = [x for x in (['nvidia-580'] + (['nvidia-580c'] if i['kind'] == 'closed' else [])) if x not in i['have']]; c.busy = {'p': 0}; say = lambda **k: (c.busy.update(k), tell('PC.gpu', dict(c.busy)))
        def work():
            try:
                q = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'ufast'}), timeout=60)
                M = Up.feed('gpu')
                Z = sum(M[x]['size'] for x in W); n = 0; last = 0
                if Z + 5e7 > i['free']: c.busy = {}; return tell('PC.gpu', {'err': 'room', 'need': Z})
                for x in W:
                    p = subprocess.Popen(['sudo', '-n', '/usr/lib/ufast/guard', 'gpu', x, M[x]['sha256']], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    for u in M[x]['parts']:
                        if not u.startswith('https://raw.githubusercontent.com/'): raise OSError('address')
                        def give(d):
                            nonlocal n, last
                            p.stdin.write(d); n += len(d)
                            if time.time() - last > .5: last = time.time(); say(p=min(99, round(n / Z * 100)))
                        pull.pull(u, give)
                    p.stdin.close(); say(p=99)
                    if p.wait(600): raise OSError(f'guard {p.returncode}')
                c.busy = {}; tell('PC.gpu', {'ok': 1})
            except (OSError, ValueError, KeyError) as e: print('gpu', repr(e), file=sys.stderr); c.busy = {}; tell('PC.gpu', {'err': 'net'})
        threading.Thread(target=work, daemon=True).start(); return 1
    @staticmethod
    def do(a): return run('sudo', '-n', '/usr/lib/ufast/guard', {'rm': 'gpurm', 'again': 'gpuagain'}[a], t=60).returncode == 0
    # Games and heavy programs run on the strong card when there are two; the store's programs need the same version of the driver inside their own box.
    @classmethod
    def env(c, i):
        if not c.now().startswith('on ') or not c.ext(): return {}
        L = c.cards()
        if not any(x['v'] != '10de' and x['main'] for x in L): return {}
        d = next((p for b in (HOME / '.local/share/flatpak', Path('/var/lib/flatpak')) if (p := b / f'exports/share/applications/{i}.desktop').exists()), None)
        return {'__NV_PRIME_RENDER_OFFLOAD': '1', '__GLX_VENDOR_LIBRARY_NAME': 'nvidia', '__VK_LAYER_NV_optimus': 'NVIDIA_only'} if i in c.HEAVY or d and re.search(r'^Categories=.*\bGame\b', d.read_text(errors='replace'), re.M) else {}
    @classmethod
    def ready(c):
        if not c.now().startswith('on ') or c.ext(): return
        def work():
            time.sleep(40); v = c.now().split(' ')[1].replace('.', '-')
            for _ in range(6):
                if run('flatpak', 'install', '--user', '-y', '--noninteractive', 'flathub', f'org.freedesktop.Platform.GL.nvidia-{v}//1.4', f'org.freedesktop.Platform.GL32.nvidia-{v}//1.4', t=1500).returncode == 0: return tell('PC.gpu', {'ext': 1})
                time.sleep(300)
        threading.Thread(target=work, daemon=True).start()

# Turns speech into words on this computer alone: whisper.cpp with a model trained on Quran recitation (tarteel-ai, Apache 2.0),
# and, once the person has fetched it, a general one for Miro. It starts when first needed and leaves after four idle minutes.
class Ear:
    P = {}; lk = threading.Lock(); busy = set()
    SRC = {'quran': ('voice/quran-q5.bin', 59707625, '1de4498dc16fdee2045e67a97d73cda4624017640dbe5ddf809f3130da7c234a'), 'miro': ('https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin', 190085487, 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb')}
    @staticmethod
    def file(who): return DATA / f'voice/{who}.bin'
    @classmethod
    def drop(c): [e[0].terminate() for e in c.P.values() if e[0].poll() is None]
    @classmethod
    def has(c, _=None): return {w: c.file(w).exists() for w in c.SRC} | {'size': {w: v[1] for w, v in c.SRC.items()}, 'busy': list(c.busy)}
    @classmethod
    def up(c, who):
        with c.lk:
            e = c.P.get(who)
            if not e or e[0].poll() is not None:
                s = socket.socket(); s.bind(('127.0.0.1', 0)); q = s.getsockname()[1]; s.close(); t = str(max(2, min(6, (os.cpu_count() or 4) - 1)))
                e = c.P[who] = [subprocess.Popen(['whisper-server', '-m', str(c.file(who)), '-l', 'ar', '-nt', '-sns', '-t', t, '--host', '127.0.0.1', '--port', str(q)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), q, None]
                for _ in range(150):
                    try: socket.create_connection(('127.0.0.1', q), 1).close(); break
                    except OSError: time.sleep(.2)
            if e[2]: e[2].cancel()
            e[2] = threading.Timer(240, e[0].terminate); e[2].daemon = True; e[2].start(); return e[1]
    @classmethod
    def hear(c, b, who):
        import http.client
        quick = who == 'wake'; who = 'miro' if quick else who      # a glance for his name is short; a whole sentence is given a wider window, which hears its end better
        if who not in ('quran', 'miro') or not c.file(who).exists(): return {'err': 'ملف الاستماع غير موجود'}
        q = c.up(who); w = min(1500, max(700 if who == 'miro' and not quick else 256, int((len(b) - 44) / 32000 / .02) + 90)); e = secrets.token_hex(12); F = {'audio_ctx': w, 'temperature': '0', 'temperature_inc': '0', 'response_format': 'json'}
        d = b''.join(f'--{e}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in F.items()) + f'--{e}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + b + f'\r\n--{e}--\r\n'.encode()
        try: h = http.client.HTTPConnection('127.0.0.1', q, timeout=60); h.request('POST', '/inference', d, {'Content-Type': 'multipart/form-data; boundary=' + e}); return {'text': json.loads(h.getresponse().read()).get('text', '').strip()}
        except (OSError, ValueError) as x: print('ear', repr(x), file=sys.stderr); return {'err': 'محرك الاستماع لم يستجب'}
    # What it knows is large, so it comes only when asked for, and is checked against its known fingerprint.
    @classmethod
    def fetch(c, who):
        import urllib.request, hashlib
        if who not in c.SRC or who in c.busy: return 0
        u, z, x = c.SRC[who]; u = u if u.startswith('https:') else Up.base() + u; c.busy.add(who); say = lambda **k: tell('MIC.ev', {'who': who, **k})
        def work():
            f = c.file(who); f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix('.part'); h = hashlib.sha256(); n = 0; last = 0
            try:
                with open(t, 'wb') as o:
                    def give(d):
                        nonlocal n, last
                        o.write(d); h.update(d); n += len(d)
                        if time.time() - last > .6: last = time.time(); say(p=round(n / z * 100))
                    pull.pull(u, give)
                if h.hexdigest() != x: raise OSError('fingerprint ' + h.hexdigest())
                os.replace(t, f); c.busy.discard(who); say(ok=1)
            except OSError as e: print('ear', repr(e), file=sys.stderr); t.unlink(missing_ok=True); c.busy.discard(who); say(err=1)
        threading.Thread(target=work, daemon=True).start(); return 1

# The phone, over the open KDE Connect protocol (see link.py).
class Phone:
    l = None; last = ''
    @classmethod
    def get(c):
        if not c.l:
            from link import Link
            try: name = Path('/etc/hostname').read_text().strip()
            except OSError: name = 'ufast'
            c.l = Link(DATA, DOWN, lambda e: tell('LINK.ev', e), lambda: Box.clip(), c.put, name); ui(lambda: QGuiApplication.clipboard().dataChanged.connect(c.moved))
        return c.l
    @classmethod
    def put(c, t): c.last = t; Box.clip(t)
    # What is copied here is ready on the phone too, when the person has left that switched on.
    @classmethod
    def moved(c):
        t = QGuiApplication.clipboard().text(); l = c.l
        if not l.on or not l.c['clip'] or not t or t in (c.last, l.sent) or len(t) > 100000: return
        c.last = l.sent = t; P = [p for i, p in l.live.items() if i in l.c['known']]
        def go():
            for p in P:
                try: p.send('clipboard', {'content': t})
                except OSError: pass
        threading.Thread(target=go, daemon=True).start()
    @classmethod
    def boot(c):
        if load('link.json', {}).get('on'):
            try: c.get().start()
            except OSError as e: print('link', repr(e), file=sys.stderr)
    @classmethod
    def up(c, i, name, f, n):
        d = Path('/tmp/ufast-link'); d.mkdir(exist_ok=True); t = d / secrets.token_hex(6)
        with open(t, 'wb') as o:
            while n > 0 and (b := f.read(min(1 << 20, n))): o.write(b); n -= len(b)
        for x in d.iterdir():
            if x.stat().st_mtime < time.time() - 7200: x.unlink(missing_ok=True)
        return c.get().give(i, t, os.path.basename(name) or 'ملف')

# Everything that plays or runs a game falls quiet, and later goes on exactly where it was.
class Quiet:
    was = None; off = []; shut = False; lk = threading.Lock()
    # The sound streams of programs other than ufast itself.
    @staticmethod
    def others():
        def ours(p):
            for _ in range(12):
                if p == os.getpid(): return True
                try: p = int(Path(f'/proc/{p}/stat').read_text().rsplit(')', 1)[1].split()[1])
                except (OSError, IndexError, ValueError): return False
            return False
        try: L = json.loads(run('pw-dump', t=6).stdout or '[]')
        except ValueError: return []
        P = {o.get('id'): (o.get('info') or {}).get('props') or {} for o in L if str(o.get('type', '')).endswith(':Client')}; R = []
        for o in L:
            q = (o.get('info') or {}).get('props') or {}
            if q.get('media.class') != 'Stream/Output/Audio': continue
            i = q.get('application.process.id') or P.get(q.get('client.id'), {}).get('application.process.id') or 0
            if not ours(int(i)): R.append(str(o['id']))
        return R
    JS = "document.querySelectorAll('video,audio').forEach(m=>{%s})"
    @staticmethod
    def pages(js):
        for w in QApplication.allWidgets():
            if isinstance(w, QWebEngineView) and w is not desk and w.page(): w.page().runJavaScript(js)
    @staticmethod
    def games():
        try: G = {a[0] for a in json.load(open(next(f for f in (DATA / 'h.json', HERE / 'store/h.json') if f.exists()))) if 'Games' in a[3]}
        except Exception: return []
        kids = {}; P = []
        for f in Path('/proc').glob('[0-9]*/stat'):
            try: t = f.read_text().rsplit(')', 1)[1].split(); kids.setdefault(int(t[1]), []).append(int(f.parent.name))
            except (OSError, IndexError, ValueError): pass
        for l in run('flatpak', 'ps', '--columns=pid,application').stdout.splitlines():
            p, _, a = l.partition('\t')
            if a.strip() in G and p.strip().isdigit():
                L = [int(p)]
                for q in L: L += kids.get(q, [])
                P += L[1:]
        return P
    @classmethod
    def set(c, on):
        with c.lk: return c.go(on)
    @classmethod
    def go(c, on):
        def sig(P, s):
            for p in P:
                try: os.kill(p, s)
                except OSError: pass
        # 2: everything else falls silent so that the adhan is heard alone. 1: the whole machine is silent. 0: as it was.
        if on and c.was is None:
            M = [l.split()[0] for l in run('busctl', '--user', '--no-legend', 'list').stdout.splitlines() if l.startswith('org.mpris.MediaPlayer2.')]; I = 'org.mpris.MediaPlayer2.Player'; O = '/org/mpris/MediaPlayer2'
            M = [m for m in M if 'Playing' in run('busctl', '--user', 'get-property', m, O, I, 'PlaybackStatus', t=4).stdout]
            for m in M: run('busctl', '--user', 'call', m, O, I, 'Pause', t=4)
            ui(lambda: c.pages(c.JS % 'if(!m.paused){m.pause();m.ufq=1}')); G = c.games(); sig(G, signal.SIGSTOP); mute = 'MUTED' in run('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@').stdout
            c.was = M, G, mute; c.off = []; c.shut = False
            if on == 2 and not mute: c.off = c.others(); [run('wpctl', 'set-mute', i, '1') for i in c.off]
        if on == 1 and c.was is not None and not c.shut: c.shut = True; c.was[2] or run('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '1')
        elif not on and c.was is not None:
            (M, G, mute), c.was = c.was, None; [run('wpctl', 'set-mute', i, '0') for i in c.off]; mute or run('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0'); sig(G, signal.SIGCONT); ui(lambda: c.pages(c.JS % 'if(m.ufq){m.ufq=0;m.play()}'))
            for m in M: run('busctl', '--user', 'call', m, '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player', 'Play', t=4)
        return 1

# The person's own Talk key, read back from the desktop's own files on this computer, so that it can be copied and moved. The page checks that it is the right one.
def talk_key(_=None):
    H = bytes.fromhex('308187020100301306072a8648ce3d020106082a8648ce3d030107046d306b0201010420'); L = []
    def look(b):
        i = b.find(H)
        while i >= 0 and len(L) < 12:
            k = base64.b64encode(b[i:i + 138]).decode(); i = b.find(H, i + 1)
            if k not in L: L.append(k)
    F = []
    for f in DATA.glob('*/IndexedDB/**/*'):
        try: b = f.read_bytes() if f.suffix in ('.log', '.ldb') and f.stat().st_size < 40_000_000 else b''
        except OSError: continue
        if f.suffix == '.ldb': F.append(b)
        look(b)
    # What is older than the last start has been packed: first the blocks that carry the key's plain end, then all of them
    for every in (False, True):
        for b in F if not L or not every else ():
            try:
                for x in table(b, None if every else H[-8:]): look(x)
            except (IndexError, ValueError): continue
    return L
def varint(b, i):
    n = k = 0
    while True:
        c = b[i]; i += 1; n |= (c & 127) << k; k += 7
        if c < 128: return n, i
def unsnap(b):
    n, i = varint(b, 0); o = bytearray()
    while i < len(b):
        t = b[i]; i += 1; k = t & 3
        if not k:
            l = t >> 2
            if l > 59: w = l - 59; l = int.from_bytes(b[i:i + w], 'little'); i += w
            o += b[i:i + l + 1]; i += l + 1; continue
        if k == 1: l = (t >> 2 & 7) + 4; d = t >> 5 << 8 | b[i]; i += 1
        else: l = (t >> 2) + 1; w = 2 if k == 2 else 4; d = int.from_bytes(b[i:i + w], 'little'); i += w
        if not 0 < d <= len(o): raise ValueError('copy')
        while l > 0: x = o[len(o) - d:len(o) - d + l]; o += x; l -= len(x)
    return bytes(o)
def table(b, want):
    """The blocks of a LevelDB table, opened; with want, only those that carry it."""
    if b[-8:] != bytes.fromhex('57fb808b247547db'): return
    def block(o, n): return unsnap(b[o:o + n]) if b[o + n] == 1 else b[o:o + n]
    i = len(b) - 48; _, i = varint(b, i); _, i = varint(b, i); o, i = varint(b, i); n, i = varint(b, i); x = block(o, n); end = len(x) - 4 - 4 * int.from_bytes(x[-4:], 'little'); i = 0
    while i < end:
        _, i = varint(x, i); k, i = varint(x, i); v, i = varint(x, i); i += k; o, j = varint(x, i); n, j = varint(x, j); i += v
        if want is None or want in b[o:o + n]: yield block(o, n)
# The sealed files and the printers, for the pages
def vault(a):
    a = dict(a or {}); v = a.pop('do', 'state')
    if v not in ('state', 'make', 'word', 'off', 'cancel'): return None
    r = run('sudo', '-n', '/usr/lib/ufast/guard', 'vault', v, input=json.dumps(a) + '\n', t=60)
    try: return json.loads(r.stdout.splitlines()[-1])
    except (ValueError, IndexError): return {'ok': 0, 'why': 'err'}
def paperit(a):
    a = a or {}
    if a.get('f'): f = Files.safe(a['f']); ui(lambda: PrintBox.show_(desk, Path(f), Path(f).stem)); return 1
    h, t = str(a.get('html', '')), str(a.get('t', 'ufast')); ui(lambda: PrintBox.page(h, t)); return 1
ASK = {'sndfix': care.fix, 'now': mon.Now.look, 'procs': lambda _=None: mon.Procs.look(Apps.flat), 'procend': mon.Procs.end, 'line': lambda _=None: mon.Line.check(tell, Up.piece), 'thin': lambda _=None: Doze.thin(), 'again': lambda _=None: Path('/run/ufast/bootfixed').exists() and ' /run/ufast/data ext3 ' in open('/proc/mounts').read(), 'health': care.read, 'skin': dress.wear, 'keep': keep.Keep.info, 'keepset': keep.Keep.set, 'keepgo': keep.Keep.go, 'keepback': keep.Keep.back, 'vault': vault, 'prt': keep.Prt.list, 'prtfind': keep.Prt.find, 'prtadd': keep.Prt.add, 'prtrm': keep.Prt.drop, 'prtmain': keep.Prt.main, 'prtstop': keep.Prt.stop, 'print': paperit,
       'talkkey': talk_key, 'state': Machine.state, 'kit': kit.Kit.info, 'kitget': kit.Kit.fetch, 'kitdrop': kit.Kit.drop, 'kitrest': lambda a: kit.Brain.stop(), 'fopen': film.Media.open, 'fhear': film.Words.go, 'ffix': film.fix, 'fbegin': film.Cut.begin, 'fgo': film.Cut.go, 'fstop': film.stop, 'kitwarm': kit.Brain.warm, 'gpu': Gpu.info, 'gpuget': Gpu.fetch, 'gpudo': Gpu.do, 'hush': Quiet.set, 'earhas': Ear.has, 'earget': Ear.fetch, 'link': lambda a: Phone.get().do(a), 'linkst': lambda _=None: Phone.get().state(), 'vol': Machine.vol, 'bright': Machine.bright, 'wifi': Machine.wifi, 'join': Machine.join, 'screens': Machine.screens, 'size': Machine.size, 'about': Machine.about, 'load': Machine.load, 'power': Machine.power, 'mode': Machine.mode, 'disks': Machine.disks, 'setup': Machine.setup,
       'pkgadd': Pkg.add, 'uinfo': Up.info, 'uinstall': Up.install, 'urm': Up.remove, 'ucheck': Up.check, 'uonline': Up.online,
       'snds': Tunes.scan, 'ls': Files.ls, 'open': Files.open, 'trash': Files.trash, 'mkdir': Files.mkdir, 'paste': Files.paste, 'eject': Files.eject, 'lang': Keys.flip,
       'marks': lambda a: ui(lambda: setattr(Browser, 'mine', a)), 'wall': lambda a: ui(lambda: Look.wall(a)), 'prefs': Prefs.get, 'pref': Prefs.set, 'net': Net.info, 'radio': Net.radio, 'forget': Net.forget, 'drop': Net.drop, 'hidden': Net.hidden, 'spot': Net.spot, 'appsize': Apps.size, 'site': Apps.site, 'code': Apps.code, 'free': lambda _=None: shutil.disk_usage(next(d for d in (HOME / '.local/share/flatpak', HOME) if d.exists())).free, 'dns': Net.dns, 'bt': Blue.state, 'btpower': Blue.power, 'btscan': Blue.scan, 'btseen': Blue.seen, 'btpair': Blue.pair, 'btyes': lambda a: Blue.said.put(a), 'btdo': Blue.do,
       'snd': Snd.list, 'sndset': Snd.use, 'mic': Snd.mic, 'time': Box.time, 'tz': Box.tz, 'ntp': Box.ntp, 'clock': Box.clock, 'host': Box.host, 'haspw': Box.haspw, 'passwd': Box.passwd, 'space': Box.space, 'slow': Box.slow, 'well': Up.well, 'fell': Up.fell, 'clean': Box.clean, 'clip': Box.clip, 'tnew': Term.new, 'tin': Term.write, 'tsize': Term.size, 'tend': Term.end,
       'seen': lambda a: ui(desk.seen), 'layout': lambda a: ui(lambda: desk.layout(a)), 'win': lambda a: (a['do'] == 'show' and ui(desk.raised), wm.put(a['id'], a['z'], a.get('max')) if a['do'] == 'put' else wm.act(a['id'], a['do']))[1]}

SEARCH = {
 'google': ('https://www.google.com/search?safe=active&hl=ar&q=%s', {'img': '&udm=2', 'vid': '&udm=7', 'shop': '&udm=28', 'news': '&tbm=nws'}),
 'bing': ('https://www.bing.com/%k?adlt=strict&q=%s', {'web': 'search', 'img': 'images/search', 'vid': 'videos/search', 'shop': 'shop', 'news': 'news/search', 'map': 'maps'}),
 'duck': ('https://duckduckgo.com/?kp=1&q=%s', {'img': '&iax=images&ia=images', 'vid': '&iax=videos&ia=videos', 'shop': '&iax=shopping&ia=shopping', 'news': '&iar=news&ia=news', 'map': '&iaxm=maps'})}
def search(eng, kind, q):
    q = quote(q); d = Look.dark
    if eng == 'google' and kind == 'map': return 'https://www.google.com/maps/search/' + q + '?hl=ar'
    u, k = SEARCH.get(eng, SEARCH['google'])
    return u.replace('%k', k.get(kind, 'search')).replace('%s', q) if '%k' in u else u.replace('%s', q) + k.get(kind, '') + ('&kae=d' if d and eng == 'duck' else '')

class Bridge:
    def open(s, u): ui(lambda: browser().tab(QUrl(u)))
    def search(s, e, k, q): ui(lambda: browser().tab(QUrl(search(e, k, q))))
    def tabs(s): ui(lambda: browser().front() if browser().t.count() else browser().tab())
    def theme(s, dark, acc): ui(lambda: Look.set(dark, acc))
    def engine(s, e): e in SEARCH and Browser.keep(eng=e)
    def unmark(s, u): ui(lambda: browser(False) and browser().marked(u, False))
    def clearWeb(s): store('sweep.json', 1); ui(lambda: (web.cookieStore().deleteAllCookies(), web.clearAllVisitedLinks()))
    def playing(s, on, title): pass
    def ring(s, kind, who, what): ui(lambda: desk.nudge())
    def store(s, cmd, i): Apps.cmd(cmd, i.split('|')[0])
    def storeHas(s, ids): return json.dumps(Apps.has(ids))
    def storeMore(s, i): return json.dumps(Apps.info(i))
    def phoneApps(s): return json.dumps(Apps.list())
    def exit(s): Machine.power('poweroff')
    def restart(s): Machine.power('reboot')
    def save(s, name, mime, b):
        n = Path(name).name or 'ملف'; p = DOWN / n; k = 1
        while p.exists(): p = DOWN / f'{Path(n).stem} ({k}){Path(n).suffix}'; k += 1
        p.write_bytes(base64.b64decode(b)); return True
bridge = Bridge()

# ---------------------------------------------------------------- pages and bridge, on this computer only
class Web(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'; disable_nagle_algorithm = True; wbufsize = 65536
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.webp': 'image/webp', '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.json': 'application/json'}
    def __init__(s, *a, **k): super().__init__(*a, directory=str(SITE), **k)
    def log_message(s, *a): pass
    def out(s, b, t='application/json', code=200):
        s.send_response(code); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store'); s.end_headers(); s.wfile.write(b)
    def ok(s): return s.headers.get('Host') == f'127.0.0.1:{PORT}'
    def do_GET(s):
        if not s.ok(): return s.out(b'', code=403)
        p = unquote(urlparse(s.path).path)
        if p in ('/', '/index.html'):
            h = (SITE / 'index.html').read_text(encoding='utf-8').replace('<html', '<html class="lite"' if LITE else '<html', 1).replace('</head>', '<link rel="stylesheet" href="/pc/pc.css"></head>').replace('<script src="native.js">', '<script src="native.js"></script><script src="/pc/pc.js"></script><script src="/pc/set.js"></script><script src="/pc/mon.js">'); h = re.sub(r'(src|href)="([\w./-]+\.(?:js|css))"', rf'\1="\2?v={int((HERE / "pc.py").stat().st_mtime)}"', h); return s.out(h.encode(), 'text/html; charset=utf-8')
        if p in ('/pc/pc.js', '/pc/pc.css', '/pc/start.html', '/pc/set.js', '/pc/mon.js', '/pc/xterm.js', '/pc/fit.js', '/pc/xterm.css'): return s.out((HERE / p[4:]).read_bytes(), {'s': 'text/css' if p.endswith('css') else 'text/javascript', 'l': 'text/html'}[p[-1]] + '; charset=utf-8')
        if p.startswith('/appicon/'):
            r = Apps.icon(p[9:]); return s.out(*r) if r else s.out(b'', code=404)
        if p.startswith('/winicon/'):
            b = wm.icons.get(p[9:].split('.')[0]); return s.out(b, 'image/png') if b else s.out(b'', code=404)
        if p == '/store/h.json': f = next((f for f in (DATA / 'h.json', HERE / 'store/h.json') if f.exists()), DATA / 'h.json'); return s.out(f.read_bytes()) if f.exists() else s.out(b'', code=404)
        if p == '/store/u.json': return s.out((HERE / 'store/u.json').read_bytes())
        if p.startswith('/store/'): return s.out(b'', code=404)
        if p == '/tv':       # broadcasts for the TV and radio app; no other page may ask
            u = parse_qs(urlparse(s.path).query).get('u', [''])[0]; return tv.relay(s, u) if u and s.headers.get('Sec-Fetch-Site') == 'same-origin' else s.out(b'', code=403)
        if re.fullmatch(r'/audio/[a-z]+/\d{3}\.mp3', p): return s.part(SITE / p[1:])
        if m := re.fullmatch(r'/snd/([0-9a-f]{16})', p):
            f = Tunes.all.get(m[1]); return s.part(f, Tunes.T.get(f.suffix.lower()) or mimetypes.guess_type(f.name)[0] or 'audio/mpeg', 3 << 20) if f and f.is_file() and s.headers.get('Sec-Fetch-Site', 'same-origin') == 'same-origin' else s.out(b'', code=404)
        if m := re.fullmatch(r'/film/([0-9a-f]{16})\.(v|jpg|pk)', p):       # only what was opened in the film studio, and only for the desktop itself
            f = film.Media.file(m[1], m[2]); return s.part(f, {'jpg': 'image/jpeg', 'pk': 'application/octet-stream'}.get(m[2]) or mimetypes.guess_type(f.name)[0] or 'video/mp4', 3 << 20) if f and s.headers.get('Sec-Fetch-Site', 'same-origin') == 'same-origin' else s.out(b'', code=404)
        s.own = 1; super().do_GET(); s.own = 0
    # The desktop's own programs are never stored, so an update shows at once, and so does going back to an older one. Pictures may be, and are asked about.
    def end_headers(s): getattr(s, 'own', 0) and s.send_header('Cache-Control', 'no-store' if re.search(r'\.(js|css|html)$', s.path.split('?')[0]) else 'no-cache'); super().end_headers()
    # A recitation can start at any ayah, so the player may ask for a part of the file.
    def part(s, f, t='audio/mpeg', most=0):       # with several films open the page would run out of lines, so a film is sent in short pieces
        if not f.exists(): return s.out(b'', code=404)
        n = f.stat().st_size; m = re.fullmatch(r'bytes=(\d*)-(\d*)', s.headers.get('Range') or ''); m = m if m and (m[1] or m[2]) else None; a, b = 0, n - 1
        if m: a, b = (int(m[1]), min(int(m[2] or b), b)) if m[1] else (max(0, n - int(m[2])), b)
        if m and most: b = min(b, a + most - 1)
        s.send_response(416 if a > b else 206 if m else 200); s.send_header('Content-Type', t); s.send_header('Accept-Ranges', 'bytes'); s.send_header('Content-Length', str(max(0, b - a + 1)))
        if m: s.send_header('Content-Range', f'bytes */{n}' if a > b else f'bytes {a}-{b}/{n}')
        s.end_headers()
        try:
            with f.open('rb') as h:
                h.seek(a); left = b - a + 1
                while left > 0 and (d := h.read(min(65536, left))): s.wfile.write(d); left -= len(d)
        except ConnectionError: s.close_connection = True
    # A shell's output, sent on as it comes.
    def term(s, i):
        t = Term.all.get(i)
        if not t: return s.out(b'', code=404)
        s.send_response(200); s.send_header('Content-Type', 'application/octet-stream'); s.send_header('Transfer-Encoding', 'chunked'); s.end_headers()
        try:
            while True:
                try: b = os.read(t[1], 65536)
                except OSError: b = b''
                s.wfile.write(b'%x\r\n%s\r\n' % (len(b), b)); s.wfile.flush()
                if not b: break
        finally: Term.end(i)
    def do_POST(s):
        n = int(s.headers.get('Content-Length') or 0)
        # A file streamed in from a security tool (may be large), saved to a temp file or to Downloads.
        if s.path.startswith('/put'):
            if not s.ok() or not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
            qp = parse_qs(urlparse(s.path).query); nm = (qp.get('n') or ['file'])[0]; sv = (qp.get('s') or ['0'])[0] == '1'
            try: return s.out(json.dumps(sec.put(nm, sv, s.rfile, n), ensure_ascii=False).encode())
            except Exception as e: print('put', repr(e), file=sys.stderr); return s.out(b'null', code=500)
        if s.path.startswith('/ear?'):
            if not s.ok() or n > 4_000_000 or not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
            return s.out(json.dumps(Ear.hear(s.rfile.read(n), (parse_qs(urlparse(s.path).query).get('who') or [''])[0]), ensure_ascii=False).encode())
        # Miro's words, sent on as they come to him, and his voice
        if s.path in ('/brain', '/say'):
            if not s.ok() or n > 400_000 or not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
            a = json.loads(s.rfile.read(n))
            if s.path == '/say': return s.out(kit.Say.wav(a.get('t', ''), max(.6, min(1.6, float(a.get('s') or 1)))), 'audio/wav')
            s.send_response(200); s.send_header('Content-Type', 'text/plain; charset=utf-8'); s.send_header('Transfer-Encoding', 'chunked'); s.end_headers()
            def w(t): b = t.encode(); s.wfile.write(b'%x\r\n%s\r\n' % (len(b), b)); s.wfile.flush()
            try: kit.Brain.talk(a, w); s.wfile.write(b'0\r\n\r\n')
            except (OSError, ValueError) as e: s.close_connection = True
            return
        if s.path.startswith('/film?'):
            if not s.ok() or n > 40_000_000 or not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
            return s.out(json.dumps(film.Cut.put(parse_qs(urlparse(s.path).query).get('n', [''])[0], s.rfile.read(n))).encode())
        if s.path.startswith('/link?'):
            if not s.ok() or not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
            q = parse_qs(urlparse(s.path).query); return s.out(json.dumps(Phone.up(q['id'][0], q.get('n', [''])[0], s.rfile, n)).encode())
        if not s.ok() or n > 60_000_000: return s.out(b'', code=403)
        b = s.rfile.read(n)
        if not secrets.compare_digest(s.headers.get('X-Ufast') or '', TOKEN): return s.out(b'', code=403)
        try:
            j = json.loads(b); f = j['f']
            r = (f != 'tread' and ASK[f](j.get('a'))) if s.path == '/ask' else getattr(bridge, f)(*j['a']) if f in Bridge.__dict__ and f[0] != '_' else None
            if s.path == '/ask' and f == 'tread': return s.term(j['a'])
            s.out(json.dumps(r, ensure_ascii=False).encode())
        except Exception as e: print('bridge', b[:120], repr(e), file=sys.stderr); s.out(b'null', code=500)

# ---------------------------------------------------------------- windows of other programs, read from the X server
class Wm(threading.Thread):
    daemon = True; icons = {}; wins = []; krs = {}; kc = {}
    def run(s):
        from Xlib import display, X, Xatom; from Xlib.protocol import event
        s.X, s.ev = X, event; s.d = display.Display(); s.r = s.d.screen().root; s.lk = threading.Lock(); was = act0 = None; s.A = s.d.intern_atom
        s.d.set_error_handler(lambda *a: None); s.r.change_attributes(event_mask=X.PropertyChangeMask | X.SubstructureNotifyMask)
        while True:
            try:
                with s.lk: L, act = s.read()
                s.wins = L
                k = json.dumps(L)
                if k != was or act != act0: ui(lambda L=L, act=act: desk.windows(L, act))
                was, act0 = k, act
            except Exception as e: print('wm', repr(e), file=sys.stderr); time.sleep(1)
            # Sleep until some window opens, moves or changes.
            if not s.d.pending_events(): select.select([s.d.fileno()], [], [], 2)
            time.sleep(.04)
            with s.lk:
                while s.d.pending_events(): e = s.d.next_event(); e.type == s.X.KeyPress and e.detail in s.kc and ui(lambda w=s.kc[e.detail]: Browser.me and Browser.me.does(w))
    def prop(s, w, n):
        try: p = w.get_full_property(s.A(n), 0); return p.value if p else None
        except Exception: return None
    def read(s):
        L = []; now = {}; act = s.prop(s.r, '_NET_ACTIVE_WINDOW'); act = act[0] if act is not None and len(act) else 0
        for i in s.prop(s.r, '_NET_CLIENT_LIST') or []:
            w = s.d.create_resource_object('window', i)
            try: c = w.get_wm_class() or ('', '')
            except Exception: continue
            if 'ufasttab' in c: now[i] = w; continue
            st = [s.d.get_atom_name(a) for a in s.prop(w, '_NET_WM_STATE') or []]
            if '_NET_WM_STATE_SKIP_TASKBAR' in st: continue
            try:
                g = w.get_geometry(); t = w.translate_coords(s.r, 0, 0); f = s.prop(w, '_NET_FRAME_EXTENTS'); f = list(f) if f is not None and len(f) == 4 else [0] * 4
            except Exception: continue
            n = s.prop(w, '_NET_WM_NAME'); n = n.decode('utf-8', 'replace') if isinstance(n, bytes) else (w.get_wm_name() or '')
            role = s.prop(w, 'WM_WINDOW_ROLE'); role = role.decode('utf-8', 'replace') if isinstance(role, bytes) else str(role or '')
            if role == 'ufast-shell': continue
            hid = '_NET_WM_STATE_HIDDEN' in st; fs = '_NET_WM_STATE_FULLSCREEN' in st
            # The screen server counts real dots; the desktop counts in its own larger units on a dense screen.
            z = desk.devicePixelRatioF(); x, y = -t.x - f[0], -t.y - f[2]; a, b = -int(-x // z), -int(-y // z)
            L.append([str(i), str(n), role, c[1], hid, fs, '_NET_WM_STATE_MAXIMIZED_VERT' in st, [a, b, int((x + g.width + f[0] + f[1]) // z) - a, int((y + g.height + f[2] + f[3]) // z) - b]])
            if str(i) not in s.icons and not role: s.icon(w, str(i))
        return L, str(s.kr_read(now, L, act))
    # What became of Chrome's windows since the last look. While one of them is in front or fills the screen, it is the browser that is.
    def kr_read(s, now, L, act):
        from Xlib.error import XError
        for i, w in now.items():
            try: n = s.prop(w, '_NET_WM_NAME'); n = re.sub('[‎‏‪-‮⁦-⁩]', '', n.decode('utf-8', 'replace')) if isinstance(n, bytes) else ''; fs = s.A('_NET_WM_STATE_FULLSCREEN') in list(s.prop(w, '_NET_WM_STATE') or [])
            except Exception: continue
            old = s.krs.get(i)
            if old is None or not old[2]: ui(lambda i=i: Kr.seen(i)); s.kr_keys(w)
            if old is None or old[0] != n: ui(lambda i=i, n=n: Kr.named(i, n))
            if (old is not None and old[1]) != fs: ui(lambda i=i, fs=fs: Kr.all.get(i) and (setattr(Kr.all[i], 'full', fs), fs or Kr.all[i].place(True)))
            s.krs[i] = [n, fs, True]
            for b in L:
                if fs and b[2] == 'browser': g = s.r.get_geometry(); z = desk.devicePixelRatioF(); b[5] = True; b[7] = [0, 0, int(g.width / z), int(g.height / z)]
        for i in [i for i in s.krs if i not in now]:
            s.krs[i][2] = False
            try: s.d.create_resource_object('window', i).get_attributes(); gone = False
            except Exception: gone = True
            if gone or s.krs[i][0] is None: s.krs.pop(i); ui(lambda i=i: Kr.left(i))
        return next((b[0] for b in L if b[2] == 'browser'), act) if act in now else act
    def kr_ask(s, w, n, d): s.r.send_event(s.ev.ClientMessage(window=w, client_type=s.A(n), data=(32, d)), event_mask=s.X.SubstructureRedirectMask | s.X.SubstructureNotifyMask)
    def kr_put(s, i, top, z, r, front):
        from Xlib.ext import shape
        x, y, a, b = z; a, b = max(1, a), max(1, b)
        with s.lk:
            w = s.d.create_resource_object('window', i); w.set_wm_transient_for(s.d.create_resource_object('window', top)); s.kr_ask(w, '_NET_MOVERESIZE_WINDOW', [1 | 15 << 8 | 2 << 12, x, y, a, b])
            R = [(0, r, a, b - 2 * r)] if r and b > 2 * r else [(0, 0, a, b)]
            if r and b > 2 * r:
                for k in range(r): d = r - int((r * r - (r - k - .5) ** 2) ** .5); R += [(d, k, a - 2 * d, 1), (d, b - 1 - k, a - 2 * d, 1)]
            w.shape_rectangles(shape.SO.Set, shape.SK.Bounding, 0, 0, 0, R); front and s.kr_ask(w, '_NET_ACTIVE_WINDOW', [2, 0, 0, 0, 0]); s.d.flush()
    def kr_show(s, i):
        with s.lk: s.d.create_resource_object('window', i).map(); s.d.flush()
    def kr_hide(s, i):
        with s.lk: w = s.d.create_resource_object('window', i); w.delete_property(s.A('WM_TRANSIENT_FOR')); w.unmap(); s.r.send_event(s.ev.UnmapNotify(event=s.r, window=w, from_configure=0), event_mask=s.X.SubstructureRedirectMask | s.X.SubstructureNotifyMask); s.d.flush()
    def kr_end(s, i):
        with s.lk:
            w = s.d.create_resource_object('window', i); w.delete_property(s.A('WM_TRANSIENT_FOR')); w.send_event(s.ev.ClientMessage(window=w, client_type=s.A('WM_PROTOCOLS'), data=(32, [s.A('WM_DELETE_WINDOW'), 0, 0, 0, 0]))); s.d.flush()
    # Keys for Chrome's window: it is brought to the front first, for keys go to who is in front
    def kr_key(s, i, k):
        from Xlib import XK; from Xlib.ext import xtest
        def go():
            with s.lk: s.kr_ask(s.d.create_resource_object('window', i), '_NET_ACTIVE_WINDOW', [2, 0, 0, 0, 0]); s.d.flush()
            time.sleep(.12)
            with s.lk:
                C = [s.d.keysym_to_keycode(XK.string_to_keysym(x)) for x in k]
                for c in C: xtest.fake_input(s.d, s.X.KeyPress, c)
                for c in C[::-1]: xtest.fake_input(s.d, s.X.KeyRelease, c)
                s.d.flush()
        threading.Thread(target=go, daemon=True).start()
    # The browser's own shortcuts work while Chrome's page has the keyboard
    def kr_keys(s, w):
        from Xlib import XK
        for n in Kr.KEYS:
            c = s.d.keysym_to_keycode(XK.string_to_keysym(n)); s.kc[c] = Kr.KEYS[n]
            for m in (0, 2, 16, 18): w.grab_key(c, s.X.ControlMask | m, 1, s.X.GrabModeAsync, s.X.GrabModeAsync)
    def icon(s, w, i):
        p = s.prop(w, '_NET_WM_ICON'); best = None; k = 0
        while p is not None and k + 2 < len(p):
            a, b = p[k], p[k + 1]
            if best is None or a >= best[0] and best[0] < 96: best = (a, b, k + 2)
            k += 2 + a * b
        if not best: s.icons[i] = (SITE / 'icons/phone.webp').read_bytes(); return
        a, b, k = best; q = QImage(b''.join(int(v & 0xffffffff).to_bytes(4, 'little') for v in p[k:k + a * b]), a, b, QImage.Format.Format_ARGB32); B = QBuffer(); B.open(QIODevice.OpenModeFlag.WriteOnly); q.save(B, 'PNG'); s.icons[i] = bytes(B.data())
    # Puts another program's window in a part of the screen: [left, top, width, height] in the desktop's units, frame included.
    def put(s, i, z, full):
        if i not in [w[0] for w in s.wins]: return 0
        k = desk.devicePixelRatioF(); V, H = '_NET_WM_STATE_MAXIMIZED_VERT', '_NET_WM_STATE_MAXIMIZED_HORZ'
        with s.lk:
            w = s.d.create_resource_object('window', int(i)); go = lambda n, d: s.r.send_event(s.ev.ClientMessage(window=w, client_type=s.A(n), data=(32, d)), event_mask=s.X.SubstructureRedirectMask | s.X.SubstructureNotifyMask)
            go('_NET_ACTIVE_WINDOW', [2, 0, 0, 0, 0]); go('_NET_WM_STATE', [1 if full else 0, s.A(V), s.A(H), 2, 0])
            if not full:
                f = s.prop(w, '_NET_FRAME_EXTENTS'); f = list(f) if f is not None and len(f) == 4 else [0] * 4; x, y, a, b = (round(v * k) for v in z)
                go('_NET_MOVERESIZE_WINDOW', [1 | 15 << 8 | 2 << 12, x, y, max(1, a - f[0] - f[1]), max(1, b - f[2] - f[3])])
            s.d.flush()
        return 1
    def act(s, i, do):
        n = {'show': '_NET_ACTIVE_WINDOW', 'close': '_NET_CLOSE_WINDOW', 'hide': 'WM_CHANGE_STATE'}.get(do)
        if not n or i not in [w[0] for w in s.wins]: return 0
        with s.lk:
            w = s.d.create_resource_object('window', int(i)); m = s.ev.ClientMessage(window=w, client_type=s.A(n), data=(32, [3 if do == 'hide' else 2, 0, 0, 0, 0])); s.r.send_event(m, event_mask=s.X.SubstructureRedirectMask | s.X.SubstructureNotifyMask); s.d.flush()
        return 1

# ---------------------------------------------------------------- look shared by the browser and the window frames
def glyph(d, col='#0e1c22', w=1.8, z=22):
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{z*2}" height="{z*2}"><path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    p = QPixmap(); p.loadFromData(s.encode(), 'SVG'); return QIcon(p)
def rounded(p, z):
    o = QPixmap(z, z); o.fill(Qt.GlobalColor.transparent); q = QPainter(o); q.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform); c = QPainterPath(); c.addRoundedRect(QRectF(0, 0, z, z), z * .27, z * .27); q.setClipPath(c); q.drawPixmap(QRect(0, 0, z, z), p); q.end(); return o
G = dict(back='M9 5l7 7-7 7', next='M15 5l-7 7 7 7', re='M19 12a7 7 0 1 1-2-4.900M17.500 3.500v4h-4', stop='M7 7l10 10M17 7L7 17', home='M4 11.500L12 5l8 6.500M6.500 10v9h11v-9', star='M12 4l2.400 5.100 5.600.700-4.100 3.800 1.100 5.500L12 16.400 7 19.100l1.100-5.500L4 9.800l5.600-.700z', plus='M12 5v14M5 12h14', down='M12 4v11M7.500 11L12 15.500 16.500 11M5 20h14', x='M7 7l10 10M17 7L7 17',
 up='M6 14.500l6-6 6 6', dn='M6 9.500l6 6 6-6', min='M6 17h12', two='M4 5h7v14H4zM13 5h7v14h-7z', max='M7 7h10v10H7z', side='M4 5h16v14H4zM15 5v14', find='M10.500 4.500a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l5 5', out='M6 12h12', lock='M7 11h10v8H7zM9 11V8a3 3 0 0 1 6 0v3', globe='M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM4 12h16M12 4c-5 5-5 11 0 16M12 4c5 5 5 11 0 16', warn='M12 4l9 16H3zM12 10v4M12 17h0', vol='M4 9.500h4L13 5v14l-5-4.500H4zM16.500 9a4.500 4.500 0 0 1 0 6M19 6.500a8 8 0 0 1 0 11', mute='M4 9.500h4L13 5v14l-5-4.500H4zM16.500 9.500l5 5M21.500 9.500l-5 5', sun='M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 3v1.500M12 19.500V21M3 12h1.500M19.500 12H21M5.600 5.600l1.100 1.100M17.300 17.300l1.100 1.100M18.400 5.600l-1.100 1.100M6.700 17.300l-1.100 1.100', more='M5 7.500h14M5 12h14M5 16.500h9')
class Look:
    dark = False; acc = '#0b7a78'; subs = []; pages = []; at = {}; raw = mi = None
    # From the desktop, whenever the wallpaper changes: a tiny picture of it, and its address
    @classmethod
    def wall(c, a):
        i = QImage.fromData(base64.b64decode(str(a.get('i', ''))[-60000:].split(',')[-1])); w = str(a.get('s', ''))
        if i.isNull(): return
        c.at = {'tiny': a['i'], 'wall': w[len(ORIGIN):] if w.startswith(ORIGIN + '/') else '', 'lite': LITE}; c.raw = i; c.bake(); b = Browser.me; b and b.v() and b.v().url().toString().startswith(ORIGIN) and b.start(b.v())
    @classmethod
    def bake(c):
        if c.raw is None: return
        g = QGuiApplication.primaryScreen().geometry(); i = c.raw; T = Qt.TransformationMode.SmoothTransformation; I = Qt.AspectRatioMode.IgnoreAspectRatio
        for z in (120, 240): i = i.scaled(z, max(2, z * g.height() // g.width()), I, T)
        i = i.scaled(max(2, g.width() // 4), max(2, g.height() // 4), I, T).convertToFormat(QImage.Format.Format_RGB32); q = QPainter(i); q.fillRect(i.rect(), QColor(12, 19, 31, 202) if c.dark else QColor(243, 247, 251, 214)); q.end(); c.mi = QPixmap.fromImage(i)
        for w in QApplication.topLevelWidgets(): isinstance(w, Host) and w.glass()
    @classmethod
    def brush(c, w):
        if c.mi is None: return QBrush(QColor(c.pal()['frame']))
        g = QGuiApplication.primaryScreen().geometry(); o = w.mapToGlobal(QPoint(0, 0)); b = QBrush(c.mi); b.setTransform(QTransform.fromTranslate(g.x() - o.x(), g.y() - o.y()).scale(g.width() / c.mi.width(), g.height() / c.mi.height())); return b
    @classmethod
    def set(c, dark, acc):
        c.dark, c.acc = bool(dark), acc if re.fullmatch(r'#[0-9a-f]{6}', acc or '') else c.acc
        QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark if c.dark else Qt.ColorScheme.Light); c.bake()
        for p in c.pages: a = QWebEngineSettings.WebAttribute.ShowScrollBars; p.setAttribute(a, False); p.setAttribute(a, True)     # makes open pages follow at once
        for f in list(c.subs): f()
    @classmethod
    def pal(c): return dict(frame='#111a28', card='#1b2738', page='#0f1723', ink='#eaf0f6', mute='#a3b3c2', edge='#31425a', hov='#26364b', on='#04211f') if c.dark else dict(frame='#dfe9eb', card='#ffffff', page='#f4f7f8', ink='#0e1c22', mute='#4c5e67', edge='#c9d6da', hov='#cfdcdf', on='#ffffff')
    @classmethod
    def css(c):
        p = c.pal(); a = c.acc
        return f"""*{{font-family:"Readex Pro","Noto Sans Arabic";font-size:14px;color:{p['ink']};outline:0}}QToolTip{{background:{p['card']};color:{p['ink']};border:1px solid {p['edge']};padding:5px 9px}}
QToolButton{{border:0;border-radius:11px;min-width:38px;max-width:38px;min-height:38px;max-height:38px;padding:0;background:transparent}}QToolButton:hover{{background:{p['hov']}}}QToolButton#cl:hover{{background:#d3344c}}QToolButton#app{{min-width:50px;max-width:50px;min-height:50px;max-height:50px;border-radius:15px}}
QLineEdit{{background:{p['card']};border:2px solid {p['card']};border-radius:14px;padding:0 10px;min-height:42px;font-size:15px;selection-background-color:{a};selection-color:{p['on']}}}QLineEdit QToolButton{{min-width:24px;max-width:24px;min-height:24px;max-height:24px;border-radius:7px}}QLineEdit QToolButton:hover{{background:transparent}}QLineEdit:hover{{border-color:{p['edge']}}}QLineEdit:focus{{border-color:{a}}}
QLabel#ttl{{font-size:15px;font-weight:600}}QLabel#mu{{color:{p['mute']};font-size:13px}}QScrollArea,QWidget#clear{{background:transparent;border:0}}
QFrame#tab{{border-radius:13px;background:transparent}}QFrame#tab:hover{{background:{p['hov']}}}QFrame#tab[on="1"]{{background:{p['card']}}}QFrame#tab QToolButton{{min-width:28px;max-width:28px;min-height:28px;max-height:28px;border-radius:9px}}
QPushButton{{border:0;border-radius:11px;padding:0 13px;min-height:36px;background:{p['card']}}}QPushButton:hover{{background:{p['hov']}}}QPushButton:checked{{background:{a};color:{p['on']};font-weight:600}}
QWidget#note{{background:{p['card']};border-radius:14px}}QWidget#note QPushButton{{background:{p['hov']}}}QScrollBar:vertical{{width:8px;background:transparent}}QScrollBar::handle{{background:{p['edge']};border-radius:4px;min-height:30px}}QScrollBar::add-line,QScrollBar::sub-line,QScrollBar::add-page,QScrollBar::sub-page{{height:0;background:transparent}}
QListView{{background:{p['card']};border:1px solid {p['edge']};padding:5px}}QListView::item{{min-height:36px;padding:0 9px;border-radius:9px}}QListView::item:selected{{background:{a};color:{p['on']}}}QMenu{{background:{p['card']};border:1px solid {p['edge']};border-radius:16px;padding:7px}}QMenu::item{{padding:10px 22px;border-radius:10px;min-width:150px}}QMenu::item:selected{{background:{a};color:{p['on']}}}QMenu::item:disabled{{color:{p['edge']}}}QMenu::separator{{height:1px;background:{p['edge']};margin:5px 10px}}QDialog{{background:{p['card']}}}QFrame#sheet{{background:{p['card']};border-radius:26px}}QLabel#big{{font-size:18px;font-weight:600}}QLabel#say{{font-size:15px}}QLineEdit#line{{background:{p['page']};border-color:{p['edge']}}}QPushButton#yes,QPushButton#no{{min-height:44px;border-radius:14px;font-size:15px;background:{p['hov']}}}QPushButton#yes{{background:{a};color:{p['on']};font-weight:600}}QPushButton#yes:disabled{{background:{p['hov']};color:{p['mute']}}}QPushButton#nav{{background:transparent;text-align:right;min-width:120px;min-height:42px}}QPushButton#nav:hover{{background:{p['hov']}}}QPushButton#nav:checked{{background:{p['page']};color:{a}}}QListView#grid{{border:0;border-radius:18px;background:{p['page']};padding:6px}}
QFrame#dn{{background:{p['card']};border-radius:14px}}QFrame#dn:hover{{background:{p['hov']}}}QProgressBar{{border:0;border-radius:2px;background:{p['hov']};min-height:4px;max-height:4px}}QProgressBar::chunk{{background:{a};border-radius:2px}}"""

# ---------------------------------------------------------------- the desktop
class ShellPage(QWebEnginePage):
    def acceptNavigationRequest(s, u, kind, main):
        if main and not u.toString().startswith(ORIGIN + '/'):
            if u.scheme() in ('http', 'https'): browser().tab(u)
            return False
        return True
    def createWindow(s, kind): return browser().fresh()
    def javaScriptConsoleMessage(s, lvl, msg, line, src): lvl == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel and print('page', msg, src, line, file=sys.stderr)

# Questions, menus and pickers in the ufast look, for every page: a card over the dimmed window.
class Over(QWidget):
    def __init__(s, o):
        super().__init__(o.fr); s.r = 0; s.loop = None; s.k = 0; s.setLayoutDirection(Qt.LayoutDirection.RightToLeft); s.setFocusPolicy(Qt.FocusPolicy.StrongFocus); s.c = QFrame(s, objectName='sheet'); s.c.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.v = QVBoxLayout(s.c); s.v.setContentsMargins(24, 22, 24, 20); s.v.setSpacing(12); o.fr.installEventFilter(s); s.f = None; s.hide()
    def paintEvent(s, e): QPainter(s).fillRect(e.rect(), QColor(4, 16, 21, int(120 * s.k)))
    def lay(s): p = s.parentWidget(); s.setGeometry(p.rect()); s.size_(); s.c.move((s.width() - s.c.width()) // 2, max(8, (s.height() - s.c.height()) // 2) + int(16 * (1 - s.k)))
    def size_(s): s.c.setFixedWidth(min(440, s.width() - 32)); s.c.adjustSize()
    def to(s, k): s.k = k; s.lay(); s.update()
    def exec(s):
        s.to(1 if LITE else 0); s.show(); s.raise_(); (s.f or s).setFocus()
        if not LITE: a = s.an = QVariantAnimation(s); a.setDuration(190); a.setEasingCurve(QEasingCurve.Type.OutCubic); a.setStartValue(0.); a.setEndValue(1.); a.valueChanged.connect(s.to); a.start()
        k = s.parentWidget() and getattr(s.parentWidget().h, 'kr', lambda: None)(); k and k.veil(True)
        s.loop = QEventLoop(); s.loop.exec(); r = s.r; k and k.veil(False)
        try: s.hide(); s.deleteLater()
        except RuntimeError: r = 0
        return r
    def end(s, r=0): s.r = r; s.loop and s.loop.quit()
    def keyPressEvent(s, e): s.end(0) if e.key() == Qt.Key.Key_Escape else s.end(1) if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) else None
    def eventFilter(s, o, e):
        if e.type() == QEvent.Type.Resize: s.lay()
        return False
    def mousePressEvent(s, e): pass
class Sheet(Over):
    def __init__(s, o, title, text='', field=None, ok='حسنًا', no='إلغاء', second=None):
        super().__init__(o); a = QLabel(title, objectName='big'); a.setWordWrap(True); a.setTextFormat(Qt.TextFormat.PlainText); s.v.addWidget(a); s.g = None
        if text: b = QLabel(text[:900], objectName='say'); b.setWordWrap(True); b.setTextFormat(Qt.TextFormat.PlainText); s.v.addWidget(b)
        if field is not None: s.f = QLineEdit(field, objectName='line'); s.v.addWidget(s.f); s.f.selectAll()
        if second is not None: s.g = QLineEdit(objectName='line', placeholderText=second); s.g.setEchoMode(QLineEdit.EchoMode.Password); s.v.addWidget(s.g)
        h = QHBoxLayout(); h.setSpacing(8); s.v.addSpacing(4); s.v.addLayout(h)
        for t, n, r in ((ok, 'yes', 1), (no, 'no', 0)):
            if t: b = QPushButton(t, objectName=n); b.setFocusPolicy(Qt.FocusPolicy.TabFocus); b.clicked.connect(lambda _=0, r=r: s.end(r)); h.addWidget(b, 1)

# How a page goes on paper: which printer, how many, which pages
class PrintBox(Over):
    @staticmethod
    def look(): p = Look.pal(); return f"QComboBox,QSpinBox{{background:{p['page']};border:2px solid {p['edge']};border-radius:12px;min-height:38px;padding:0 12px}}QComboBox:focus,QSpinBox:focus{{border-color:{Look.acc}}}QComboBox::drop-down{{border:0;width:30px}}QSpinBox{{min-width:58px}}QSpinBox::up-button,QSpinBox::down-button{{border:0;width:20px}}QComboBox QAbstractItemView{{background:{p['card']};border:1px solid {p['edge']};selection-background-color:{Look.acc};selection-color:{p['on']}}}QPushButton#chk{{background:{p['hov']}}}QPushButton#chk:checked{{background:{Look.acc};color:{p['on']}}}"
    def __init__(s, o, f, title):
        super().__init__(o); s.p, s.t = f, title; a = QLabel('طباعة', objectName='big'); s.v.addWidget(a); b = QLabel(title[:90], objectName='say'); b.setTextFormat(Qt.TextFormat.PlainText); b.setWordWrap(True); s.v.addWidget(b); s.w = QComboBox(); s.w.addItem('أبحث عن الطابعات…', ''); s.v.addWidget(s.w)
        h = QHBoxLayout(); s.v.addLayout(h); h.addWidget(QLabel('النسخ')); s.n = QSpinBox(); s.n.setRange(1, 99); h.addWidget(s.n); h.addSpacing(8); s.q = QLineEdit(objectName='line', placeholderText='كل الصفحات، أو مثل 1-3'); h.addWidget(s.q, 1)
        h = QHBoxLayout(); s.v.addLayout(h); s.g = QPushButton('أبيض وأسود', checkable=True, objectName='chk'); s.d = QPushButton('على الوجهين', checkable=True, objectName='chk'); [h.addWidget(x, 1) for x in (s.g, s.d)]; s.m = QLabel('', objectName='say'); s.m.setWordWrap(True); s.v.addWidget(s.m)
        h = QHBoxLayout(); h.setSpacing(8); s.v.addLayout(h); s.y = QPushButton('اطبع', objectName='yes'); s.y.setEnabled(False); s.y.clicked.connect(s.go); s.x = QPushButton('احفظها ملفًا', objectName='no'); s.x.clicked.connect(s.file); z = QPushButton('إلغاء', objectName='no'); z.clicked.connect(lambda: s.end(0)); [h.addWidget(x, 1) for x in (s.y, s.x, z)]
        def work(): L = keep.Prt.list(); ui(lambda: s.got(L))
        threading.Thread(target=work, daemon=True).start()
    def got(s, L):
        try: s.w.clear()
        except RuntimeError: return
        for p in L['l']: s.w.addItem(p['n'] + ('  (متوقفة)' if p['st'] == 'off' else ''), p['id'])
        if L['l']: s.w.setCurrentIndex(max(0, s.w.findData(L['d']))); s.y.setEnabled(True); s.y.setFocus()
        else: s.w.addItem('لا توجد طابعة', ''); s.m.setText('شغّل الطابعة وصِلها بنفس شبكة الواي فاي أو بسلك USB، ثم افتح الإعدادات، الطابعات.')
        s.lay()
    def go(s):
        s.y.setEnabled(False); s.y.setText('أرسلها…'); a = (s.p, s.w.currentData(), s.n.value(), s.g.isChecked(), s.d.isChecked(), s.q.text().translate({0x660 + i: str(i) for i in range(10)}), s.t)
        def work(): ok, e = keep.Prt.send(*a); ui(lambda: s.after(ok, e))
        threading.Thread(target=work, daemon=True).start()
    def after(s, ok, e):
        if ok: say('أُرسلت للطابعة', s.t[:80]); return s.end(1)
        try: s.y.setEnabled(True); s.y.setText('اطبع'); s.m.setText('لم تقبلها الطابعة. ' + e); s.lay()
        except RuntimeError: pass
    def file(s):
        n = re.sub(r'[\\/:*?"<>|\n]+', ' ', s.t).strip()[:80] or 'صفحة'; d = HOME / 'المستندات'; d.mkdir(exist_ok=True); f = d / (n + s.p.suffix); k = 2
        while f.exists(): f = d / f'{n} {k}{s.p.suffix}'; k += 1
        shutil.copyfile(s.p, f); say('حُفظ الملف', f'{f.name} في مجلد المستندات'); s.end(0)
    @classmethod
    def show_(c, o, f, title):
        # On the desktop itself there is no browser window around the page, so the sheet lies on the desktop and brings its look along
        try: b = c(o if getattr(o, 'fr', None) else type('H', (), {'fr': desk})(), f, title or 'صفحة'); b.setStyleSheet(('' if getattr(o, 'fr', None) else Look.css()) + c.look()); b.exec()
        except Exception as e: print('print', repr(e), file=sys.stderr); say('تعذّر فتح نافذة الطباعة', '')
    # Something made by a page of ufast: laid out on A4 by the engine itself, in ufast's own letters
    @classmethod
    def page(c, h, title):
        p = c.pg = QWebEnginePage(home, desk); f = keep.Prt.slot(); css = 'body{font:15px/2 "Readex Pro","Noto Sans Arabic",sans-serif;color:#000;margin:0;white-space:pre-wrap;overflow-wrap:anywhere}h1{font-size:21px;margin:0 0 14px}img{max-width:100%}'
        def done(path, ok): ok and c.show_(desk, f, title)
        A4 = QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(16, 16, 16, 16), QPageLayout.Unit.Millimeter)
        p.pdfPrintingFinished.connect(done); p.loadFinished.connect(lambda _: p.printToPdf(str(f), A4)); p.setHtml(f'<!DOCTYPE html><html dir="rtl" lang="ar"><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style><body>{h}', QUrl(ORIGIN + '/'))

# Choosing files to send to a site.
class Tile(QStyledItemDelegate):
    Z = QSize(116, 122); IM = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp')
    def __init__(s, w): super().__init__(w); s.w = w; s.t = {}; s.q = []; s.fold = QPixmap(str(SITE / 'icons/files.webp')).scaled(116, 116, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    def sizeHint(s, o, i): return s.Z
    def pic(s, f):
        if f not in s.t: s.t[f] = None; s.q.append(f); len(s.q) == 1 and QTimer.singleShot(0, s.next)
        return s.t[f]
    def next(s):
        f = s.q.pop(0); r = QImageReader(f); r.setAutoTransform(True); z = r.size()
        if z.isValid(): r.setScaledSize(z.scaled(QSize(152, 152), Qt.AspectRatioMode.KeepAspectRatioByExpanding))
        m = r.read(); w = min(m.width(), m.height()); s.t[f] = False if m.isNull() else rounded(QPixmap.fromImage(m.copy((m.width() - w) // 2, (m.height() - w) // 2, w, w)), 152); s.w.viewport().update(); s.q and QTimer.singleShot(0, s.next)
    def paint(s, q, o, i):
        P = Look.pal(); f = i.data(QFileSystemModel.Roles.FilePathRole); r = o.rect.adjusted(3, 3, -3, -3); S = QStyle.StateFlag; on = bool(o.state & S.State_Selected); q.save(); q.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform); q.setPen(Qt.PenStyle.NoPen)
        if on or o.state & S.State_MouseOver: q.setBrush(QColor(Look.acc if on else P['hov'])); q.setOpacity(.22 if on else 1); q.drawRoundedRect(r, 16, 16); q.setOpacity(1)
        b = QRect(r.center().x() - 29, r.top() + 9, 58, 58); m = s.fold if os.path.isdir(f) else s.pic(f) if f.lower().endswith(s.IM) else None
        if m: q.drawPixmap(b, m)
        else:
            d = b.adjusted(8, 0, -8, 0); q.setBrush(QColor(P['page'])); q.setPen(QPen(QColor(P['edge']), 1.5)); q.drawRoundedRect(d, 9, 9); g = QFont(q.font()); g.setPixelSize(12); g.setBold(True); q.setFont(g); q.setPen(QColor(Look.acc)); q.drawText(d, Qt.AlignmentFlag.AlignCenter, (os.path.splitext(f)[1][1:5] or '؟').upper())
        g = QFont('Readex Pro'); g.setPixelSize(13); q.setFont(g); q.setPen(QColor(P['ink'])); t = r.adjusted(5, 70, -5, -4); m = q.fontMetrics(); q.drawText(t, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, m.elidedText(i.data(), Qt.TextElideMode.ElideMiddle, t.width())); q.restore()
class Pick(Over):
    def __init__(s, o, many=False, folder=False, types=()):
        super().__init__(o); s.folder = folder; s.many = many; s.v.setContentsMargins(20, 16, 20, 18); s.v.setSpacing(10); s.ti = QLabel('اختر مجلدًا' if folder else 'اختر ملفات' if many else 'اختر ملفًا', objectName='big'); s.up = o.btn('up', 'المجلد السابق', s.rise); s.at = QLabel(objectName='mu'); h = QHBoxLayout(); h.addWidget(s.ti); h.addSpacing(10); h.addWidget(s.at, 1); h.addWidget(s.up); h.addWidget(o.btn('x', 'إلغاء', s.end)); s.v.addLayout(h)
        E = {'image/*': '*.jpg *.jpeg *.png *.webp *.gif *.bmp *.heic *.svg', 'video/*': '*.mp4 *.mkv *.webm *.mov *.avi *.3gp', 'audio/*': '*.mp3 *.m4a *.ogg *.wav *.flac *.opus'}; L = []; db = QMimeDatabase()
        for t in types: t = t.strip().lower(); L += E.get(t, '').split() or (['*' + t] if t.startswith('.') else ['*.' + x for x in db.mimeTypeForName(t).suffixes()])
        s.m = QFileSystemModel(s); s.m.setFilter(QDir.Filter.AllDirs | QDir.Filter.NoDotAndDotDot | (QDir.Filter(0) if folder else QDir.Filter.Files)); L and (s.m.setNameFilters(L + [x.upper() for x in L]), s.m.setNameFilterDisables(False)); s.m.setRootPath('/')
        s.l = QListView(); s.l.setViewMode(QListView.ViewMode.IconMode); s.l.setMovement(QListView.Movement.Static); s.l.setResizeMode(QListView.ResizeMode.Adjust); s.l.setUniformItemSizes(True); s.l.setMouseTracking(True); s.l.setModel(s.m); s.l.setItemDelegate(Tile(s.l)); s.l.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel); s.l.setObjectName('grid'); s.l.setSelectionMode(QListView.SelectionMode.ExtendedSelection if many else QListView.SelectionMode.SingleSelection); s.l.doubleClicked.connect(s.into); s.l.selectionModel().selectionChanged.connect(lambda *_: s.state()); s.m.directoryLoaded.connect(lambda _: s.state())
        n = QVBoxLayout(); n.setSpacing(4); s.nav = {}; U = sorted(m for l in open('/proc/mounts') if (m := l.split()[1].replace('\\040', ' ')).startswith(('/media/', '/run/media/')))
        for d, t in [(DOWN, 'التنزيلات'), (HOME / 'الصور', 'الصور'), (HOME / 'المستندات', 'المستندات'), (HOME, 'ملفاتي'), *[(Path(u), os.path.basename(u)) for u in U]]: b = QPushButton(t, checkable=True, objectName='nav'); b.setFocusPolicy(Qt.FocusPolicy.TabFocus); b.clicked.connect(lambda _=0, d=d: s.go(d)); s.nav[str(d)] = b; n.addWidget(b)
        n.addStretch(1); s.no = QLabel('لا توجد ملفات مناسبة هنا', objectName='mu'); s.no.setAlignment(Qt.AlignmentFlag.AlignCenter); s.st = QStackedWidget(); s.st.addWidget(s.l); s.st.addWidget(s.no); h = QHBoxLayout(); h.setSpacing(12); h.addLayout(n); h.addWidget(s.st, 1); s.v.addLayout(h, 1)
        s.ok = QPushButton('اختيار', objectName='yes'); s.ok.clicked.connect(lambda: s.end(1)); b = QPushButton('إلغاء', objectName='no'); b.clicked.connect(lambda: s.end(0)); s.n = QLabel(objectName='mu'); h = QHBoxLayout(); h.setSpacing(8); h.addWidget(s.n, 1); [(x.setMinimumWidth(130), h.addWidget(x)) for x in (s.ok, b)]; s.v.addLayout(h); s.f = s.l; s.go(DOWN if any(DOWN.iterdir()) else HOME)
    def size_(s): s.c.setFixedSize(min(820, s.width() - 32), min(560, s.height() - 24))
    def go(s, d): s.d = Path(d); s.l.clearSelection(); s.l.setRootIndex(s.m.setRootPath(str(d))); [b.setChecked(k == str(d)) for k, b in s.nav.items()]; s.at.setText('' if str(d) in s.nav else s.d.name); s.up.setEnabled(HOME in s.d.parents or str(s.d).startswith(('/media/', '/run/media/'))); s.state()
    def rise(s): s.go(s.d.parent)
    def into(s, i): f = s.m.filePath(i); s.go(f) if os.path.isdir(f) else s.end(1)
    def picked(s): return [f for i in s.l.selectedIndexes() if os.path.isdir(f := s.m.filePath(i)) == s.folder] or ([str(s.d)] if s.folder else [])
    def state(s): L = s.picked(); s.ok.setEnabled(bool(L)); s.n.setText(os.path.basename(L[0]) if len(L) == 1 else ar(f'{len(L)} ملفات') if L else ''); s.st.setCurrentIndex(0 if s.m.rowCount(s.l.rootIndex()) else 1)
    def keyPressEvent(s, e): s.end(0) if e.key() == Qt.Key.Key_Escape else s.l.currentIndex().isValid() and s.into(s.l.currentIndex()) if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) else None
# A small sign over everything when the sound, the brightness or the language changes from the keyboard.
class Osd(QWidget):
    one = None
    @classmethod
    def tell(c, i, v, t=''): ui(lambda: c.say(i, v, t))
    @classmethod
    def say(c, i, v, t):
        o = c.one = c.one or c(); o.x = i, v, t; g = QGuiApplication.primaryScreen().geometry(); o.move(g.x() + (g.width() - o.width()) // 2, g.bottom() - BAR - 90); o.show(); o.raise_(); o.update(); o.tm.start(1500)
    def __init__(s):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.X11BypassWindowManagerHint | Qt.WindowType.WindowTransparentForInput); s.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); s.resize(290, 58)
        p = QPainterPath(); p.addRoundedRect(QRectF(s.rect()), 20, 20); s.setMask(QRegion(p.toFillPolygon().toPolygon())); s.tm = QTimer(s); s.tm.setSingleShot(True); s.tm.timeout.connect(s.hide)
    def paintEvent(s, e):
        i, v, t = s.x; P = Look.pal(); q = QPainter(s); q.setRenderHint(QPainter.RenderHint.Antialiasing); q.fillRect(s.rect(), QColor(P['card'])); q.setPen(QPen(QColor(P['edge']), 1.6)); q.setBrush(Qt.BrushStyle.NoBrush); q.drawRoundedRect(QRectF(s.rect()).adjusted(.8, .8, -.8, -.8), 19, 19)
        glyph(G[i], P['ink']).paint(q, QRect(s.width() - 46, 17, 24, 24)); f = QFont('Readex Pro'); f.setPixelSize(16); f.setWeight(QFont.Weight.Medium); q.setFont(f); q.setPen(QColor(P['ink']))
        if v is None: q.drawText(QRect(20, 0, s.width() - 76, s.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute, t); return
        q.drawText(QRect(14, 0, 50, s.height()), Qt.AlignmentFlag.AlignCenter, ar(f'{v}٪')); b = QRectF(74, 25, s.width() - 74 - 62, 8); q.setPen(Qt.PenStyle.NoPen); q.setBrush(QColor(P['edge'])); q.drawRoundedRect(b, 4, 4); q.setBrush(QColor(Look.acc)); w = b.width() * v / 100; q.drawRoundedRect(QRectF(b.right() - w, b.y(), w, 8), 4, 4)
# What was used before, offered while typing: words with a glass, sites with a globe.
class Hint(QStyledItemDelegate):
    def sizeHint(s, o, i): return QSize(200, 42)
    def paint(s, q, o, i):
        P = Look.pal(); site = i.data(Qt.ItemDataRole.UserRole); r = o.rect.adjusted(6, 2, -6, -2); S = QStyle.StateFlag; q.save(); q.setRenderHint(QPainter.RenderHint.Antialiasing)
        if o.state & (S.State_Selected | S.State_MouseOver): q.setPen(Qt.PenStyle.NoPen); q.setBrush(QColor(P['hov'])); q.drawRoundedRect(r, 11, 11)
        glyph(G['globe' if site else 'find'], Look.acc).paint(q, QRect(r.right() - 29, r.center().y() - 9, 19, 19)); q.setFont(o.font); q.setPen(QColor(P['ink'])); w = r.adjusted(10, 0, -38, 0)
        z = o.fontMetrics.elidedText(i.data(), Qt.TextElideMode.ElideRight, w.width()); q.drawText(w, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute), f'\u2066{z}\u2069' if site else z); q.restore()
class Hints(QListView):
    def resizeEvent(s, e): super().resizeEvent(e); p = QPainterPath(); p.addRoundedRect(QRectF(s.rect()), 16, 16); s.setMask(QRegion(p.toFillPolygon().toPolygon()))
class Menu(QMenu):
    def resizeEvent(s, e): super().resizeEvent(e); p = QPainterPath(); p.addRoundedRect(QRectF(s.rect()), 16, 16); s.setMask(QRegion(p.toFillPolygon().toPolygon()))
def menu(o, L):
    # L: (text, what to do) for each row, or None for a line.
    m = Menu(o); m.setLayoutDirection(Qt.LayoutDirection.RightToLeft); m.setStyleSheet(Look.css())
    for x in L:
        if x is None: m.addSeparator(); continue
        a = m.addAction(x[0]); a.setEnabled(len(x) < 3 or bool(x[2])); a.triggered.connect(lambda _=0, f=x[1]: f())
    return m
class View(QWebEngineView):
    def contextMenuEvent(s, e):
        r = s.lastContextMenuRequest(); p = s.page(); A = QWebEnginePage.WebAction; do = lambda a: (lambda: p.triggerAction(a)); L = []; u = r.linkUrl(); t = r.selectedText().strip(); F = QWebEngineContextMenuRequest.EditFlag; f = r.editFlags(); M = QWebEngineContextMenuRequest.MediaType
        if not u.isEmpty() and u.scheme() in ('http', 'https'): L += [('فتح في صفحة جديدة', lambda: browser().tab(u)), ('نسخ الرابط', lambda: QGuiApplication.clipboard().setText(u.toString())), ('حفظ الرابط كملف', do(A.DownloadLinkToDisk)), None]
        if r.mediaType() == M.MediaTypeImage: L += [('حفظ الصورة', do(A.DownloadImageToDisk)), ('نسخ الصورة', do(A.CopyImageToClipboard)), ('فتح الصورة وحدها', lambda: browser().tab(r.mediaUrl())), None]
        if r.isContentEditable(): L += [('تراجع', do(A.Undo), F.CanUndo in f), ('قص', do(A.Cut), F.CanCut in f), ('نسخ', do(A.Copy), F.CanCopy in f), ('لصق', do(A.Paste), F.CanPaste in f), *([('إيموجي', lambda: p.runJavaScript('EMO.here()'))] if isinstance(p, ShellPage) else []), ('تحديد الكل', do(A.SelectAll)), None]
        elif t: L += [('نسخ', do(A.Copy)), (f'ابحث عن «{t[:24]}{"…" if len(t) > 24 else ""}»', lambda: browser().tab(QUrl(search(Browser.eng, 'web', t[:300])))), None]
        if len(L) < 2: h = p.history(); L += [('رجوع', s.back, h.canGoBack()), ('تقدم', s.forward, h.canGoForward()), ('تحديث', p.again), None, ('طباعة…', lambda: paper(p, p.host)), ('حفظ الصفحة PDF', lambda: paper(p)), ('تحديد الكل', do(A.SelectAll))]
        while L and L[-1] is None: L.pop()
        s.m = menu(s, L); s.m.popup(e.globalPos()); e.accept()
def paper(p, to=None):
    if to:                                          # on paper: made ready as a PDF, then the print sheet asks how
        f = keep.Prt.slot()
        def done(path, ok):
            if path != str(f): return
            p.pdfPrintingFinished.disconnect(done); ok and PrintBox.show_(to, f, p.title())
        p.pdfPrintingFinished.connect(done); return p.printToPdf(str(f))
    n = re.sub(r'[\\/:*?"<>|\n]+', ' ', p.title()).strip()[:80] or 'صفحة'; f = HOME / 'المستندات' / f'{n}.pdf'; k = 2
    while f.exists(): f = f.with_name(f'{n} {k}.pdf'); k += 1
    p.printToPdf(str(f)); say('حُفظت الصفحة', f'{f.name} في مجلد المستندات')

class Desk(QWebEngineView):
    def __init__(s):
        super().__init__(); s.setObjectName('ufast-shell'); s.setWindowTitle('ufast'); s.setWindowRole('ufast-shell'); s.setWindowFlags(Qt.WindowType.FramelessWindowHint); s.L = {'cover': True}; s.W = []; s.act = '0'; s.over = False; s.last = None
        s.setPage(ShellPage(home, s)); s.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu); s.page().setBackgroundColor(QColor('#06171d'))
        s.page().permissionRequested.connect(lambda p: p.grant() if p.origin().toString().rstrip('/') == ORIGIN else p.deny())
        # The person has pressed «share the screen» in a call: the first screen is shown, and nothing outside the desktop's own page can ask
        if hasattr(s.page(), 'desktopMediaRequested'): s.page().desktopMediaRequested.connect(lambda r: r.selectScreen(r.screensModel().index(0, 0)) if s.url().toString().startswith(ORIGIN) else r.cancel())
        s.fit(); QGuiApplication.primaryScreen().geometryChanged.connect(s.fit); bus.js.connect(s.page().runJavaScript); s.load(QUrl(ORIGIN + '/')); s.v = Veil(s); s.show(); QTimer.singleShot(600, veil.close); QTimer.singleShot(90000, s.seen)
    def seen(s):
        v, s.v = s.v, None; v and v.deleteLater(); QTimer.singleShot(250, lift)
        if v and not LITE: s.n = 0; [QTimer.singleShot(t, s.look) for t in (1500, 3500, 6000)]
    # An empty screen is one flat colour. Seen twice, the desktop starts again with simple drawing.
    def look(s):
        i = QGuiApplication.primaryScreen().grabWindow(0).toImage().scaled(40, 24); s.n = s.n + 1 if len({i.pixel(x, y) for x in range(40) for y in range(24)}) < 3 else -9
        if s.n > 1: MARK.write_text(CARD); print('empty screen, starting again with simple drawing', file=sys.stderr); os._exit(1)
    # Alt+F4 on the desktop closes the window in front, or asks about switching off. The desktop itself always stays.
    def closeEvent(s, e): e.ignore(); tell('PC.key', 'close')
    def fit(s, *a): s.setGeometry(QGuiApplication.primaryScreen().geometry())
    def windows(s, L, act):
        if act != s.act and act in [w[0] for w in L]: s.over = True; tell('PC.out')
        s.W, s.act = L, act; s.cut(); tell('PC.wins', L, act)
    def layout(s, a):
        if a.pop('front', None): s.over = False; s.activateWindow()
        s.L = a; s.cut()
    # The desktop lies above everything and is cut open where another program's window shows, so its bar and menus stay reachable.
    def cut(s):
        r = QRegion(s.rect())
        if not s.L.get('cover'):
            full = any(w[5] and not w[4] and w[0] == s.act for w in s.W); keep = QRegion()
            q = lambda b: s.shape(QRect(*[int(v) for v in b[:4]]), False, int(b[4]) if len(b) > 4 else 0)
            for b in s.L.get('top', []): keep += q(b)
            if not s.over:
                for b in s.L.get('wins', []): keep += q(b)
            for w in s.W:
                if not w[4]: r -= s.shape(QRect(*w[7]), w[6])
            r = QRegion(0, 0, 1, 1) if full else r + keep
        if r != s.last: s.last = r; s.setMask(r)
    # Other windows show through rounded openings; their fine edge and shadow are drawn on the desktop page around the opening.
    def shape(s, b, flat, r=17):
        if flat or r < 2 or min(b.width(), b.height()) < 2 * r + 2: return QRegion(b)
        o = QRegion(b.adjusted(0, r, 0, -r)) + QRegion(b.adjusted(r, 0, -r, 0))
        for x in (b.left(), b.right() - 2 * r + 1):
            for y in (b.top(), b.bottom() - 2 * r + 1): o += QRegion(QRect(x, y, 2 * r, 2 * r), QRegion.RegionType.Ellipse)
        return o
    def raised(s): s.over = True; s.cut()
    def nudge(s): s.over = False; s.cut()

# ---------------------------------------------------------------- the browser
class Page(QWebEnginePage):
    def __init__(s, prof, view, host): super().__init__(prof, view); s.host = host; s.permissionRequested.connect(s.ask); s.fullScreenRequested.connect(host.full); s.certificateError.connect(lambda e: e.rejectCertificate()); s.authenticationRequired.connect(s.login); s.loadingChanged.connect(s.loaded); s.loadStarted.connect(lambda: [w.end(0) for w in host.findChildren(Over)]); s.urlChanged.connect(s.door); s.came = ''; s.view_ = view; s.printRequested.connect(lambda: paper(s)); s.renderProcessTerminated.connect(lambda k, n: k != QWebEnginePage.RenderProcessTerminationStatus.NormalTerminationStatus and QTimer.singleShot(0, lambda: s.setHtml(sorry(s.url().toString(), 'توقفت هذه الصفحة', 'حدث خطأ في الصفحة نفسها، وبقية الصفحات تعمل. أعد المحاولة.'), s.url())))
    def javaScriptAlert(s, o, t): Sheet(s.host, o.host() or 'الصفحة', t, no=None).exec()
    def javaScriptConfirm(s, o, t): return Sheet(s.host, o.host() or 'الصفحة', t).exec() == 1
    def javaScriptPrompt(s, o, t, d): w = Sheet(s.host, o.host() or 'الصفحة', t, field=d); ok = w.exec() == 1; return (ok, w.f.text() if ok else '')
    def chooseFiles(s, mode, old, types):
        M = QWebEnginePage.FileSelectionMode
        if mode == M.FileSelectSave: return [str(DOWN / os.path.basename(old[0] if old else 'ملف'))]
        w = Pick(s.host, mode == M.FileSelectOpenMultiple, mode == M.FileSelectUploadFolder, types); return w.picked() if w.exec() == 1 else []
    # A page that did not open says so in the ufast look, with the reason in plain words.
    def loaded(s, i):
        if i.status() != QWebEngineLoadingInfo.LoadStatus.LoadFailedStatus or i.errorCode() in (-3, 0) or i.url().scheme() not in ('http', 'https'): return
        c = i.errorCode(); web = i.errorDomain() == QWebEngineLoadingInfo.ErrorDomain.HttpStatusCodeDomain
        t = ('الصفحة غير موجودة', 'هذا العنوان غير موجود في الموقع.') if web and c in (404, 410) else ('الموقع لا يستجيب الآن', 'الخلل من الموقع نفسه. حاول بعد قليل.') if web and c >= 500 else ('لا يُسمح بفتح هذه الصفحة', 'رفض الموقع عرضها.') if web else ('لا يوجد إنترنت', 'اتصل بالواي فاي أو بالسلك من الإعدادات، ثم أعد المحاولة.') if c in (-106, -21) else ('لم نجد هذا الموقع', 'تأكد من كتابة العنوان ومن اتصال الإنترنت.') if c in (-105, -137) else ('الاتصال بهذا الموقع غير آمن', 'شهادة الموقع لا تثبت هويته، فأوقف ufast فتحه لحماية بياناتك.') if -299 < c <= -200 else ('الموقع لا يستجيب', 'استغرق الرد وقتًا طويلًا. حاول مرة أخرى.') if c in (-7, -118) else ('تعذّر الوصول إلى الموقع', 'تأكد من اتصال الإنترنت، أو حاول بعد قليل.')
        u = i.url(); ours = lambda: (setattr(s, 'bad', u), s.setHtml(sorry(u.toString(), *t), u))
        if not web: return QTimer.singleShot(0, ours)
        QTimer.singleShot(350, lambda: s.runJavaScript("(()=>{const b=document.body;return b?b.innerText.trim().length+b.querySelectorAll('img,iframe,form,canvas,svg,input,script').length:0})()", lambda n: None if n or s.url() != u else ours()))
    bad = None
    def at(s): u = s.url(); return s.bad if s.bad and u.scheme() == 'data' else u
    def again(s): s.load(s.bad) if s.bad and s.url().scheme() == 'data' else s.triggerAction(QWebEnginePage.WebAction.Reload)
    def login(s, u, a):
        w = Sheet(s.host, 'تسجيل الدخول إلى ' + u.host(), 'يطلب الموقع اسم مستخدم وكلمة مرور.', field='', second='كلمة المرور', ok='دخول'); w.f.setPlaceholderText('اسم المستخدم')
        if w.exec() == 1: a.setUser(w.f.text()); a.setPassword(w.g.text())
    def createWindow(s, kind): w = browser().fresh() if not isinstance(s.host, WebApp) or kind != QWebEnginePage.WebWindowType.WebDialog else Popup(s.host).v; w = w if isinstance(w, QWebEnginePage) else w.page(); w.came = s.url().toString(); return w
    told = False
    # A page that needs a Google account is filled by Chrome where it stands; a site that was entered so opens so from then on
    def door(s, u):
        if not shutout(u): s.came = u.toString() if u.scheme() in ('http', 'https') else s.came; s.told = False; return
        if s.told: return
        s.told = True; to = s.host.home_ if isinstance(s.host, WebApp) else meant(u, s.came); g = urlparse(to).netloc; QTimer.singleShot(0, lambda: s.fill(to, g.endswith(('.google.com', '.youtube.com'))))
    def fill(s, u, door=False):
        if isinstance(s.host, Browser): return s.host.turn(s.view_, u, door)
        b = browser(); b.tab(); b.turn(b.v(), u, door); s.host.close()
    def acceptNavigationRequest(s, u, kind, main):
        if main and isinstance(s.host, Browser) and Kr.has() and inside(u): QTimer.singleShot(0, lambda: s.fill(u.toString())); return False
        return True
    def ask(s, p):
        T = QWebEnginePermission.PermissionType; n = {T.MediaAudioCapture: 'الميكروفون', T.MediaVideoCapture: 'الكاميرا', T.MediaAudioVideoCapture: 'الكاميرا والميكروفون', T.Geolocation: 'موقعك', T.Notifications: 'إرسال الإشعارات', T.DesktopVideoCapture: 'مشاركة شاشتك', T.DesktopAudioVideoCapture: 'مشاركة شاشتك', T.ClipboardReadWrite: 'الحافظة'}.get(p.permissionType())
        if not n: return p.deny()
        s.host.question(f'يطلب {p.origin().host()} الإذن: {n}', lambda y: p.grant() if y else p.deny(), of=s)

# Every ufast window is a tinted frame that holds the page as a rounded card. Nothing of the engine's own look is shown.
class Frame(QWidget):
    E = 7
    def __init__(s, host): super().__init__(); s.h = host; s.setMouseTracking(True)
    def paintEvent(s, e):
        q = QPainter(s); q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); q.fillRect(e.rect(), Look.brush(s))
        if not s.h.isMaximized() and not s.h.isFullScreen(): q.setPen(QColor('#35494f' if Look.dark else '#b4c5ca')); q.drawRect(s.rect().adjusted(0, 0, -1, -1))     # keeps windows apart where they overlap
    def edge(s, p):
        e = Qt.Edge(0); w, h, k = s.width(), s.height(), s.E * 2
        if s.h.isMaximized() or s.h.isFullScreen() or not (p.x() < s.E or p.y() < s.E or p.x() > w - s.E or p.y() > h - s.E): return e
        for on, v in ((p.x() < k, Qt.Edge.LeftEdge), (p.x() > w - k, Qt.Edge.RightEdge), (p.y() < k, Qt.Edge.TopEdge), (p.y() > h - k, Qt.Edge.BottomEdge)): e = e | v if on else e
        return e
    def mouseMoveEvent(s, v):
        e = s.edge(v.position().toPoint()); C = Qt.CursorShape; L, R, T, B = (bool(e & x) for x in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge, Qt.Edge.TopEdge, Qt.Edge.BottomEdge))
        s.setCursor(C.SizeFDiagCursor if L and T or R and B else C.SizeBDiagCursor if R and T or L and B else C.SizeHorCursor if L or R else C.SizeVerCursor if T or B else C.ArrowCursor)
    def mousePressEvent(s, v):
        if v.button() != Qt.MouseButton.LeftButton: return
        e = s.edge(v.position().toPoint()); w = s.h.windowHandle(); w.startSystemResize(e) if e else w.startSystemMove()
    def mouseDoubleClickEvent(s, v): s.h.grow()

# One quarter of a rounded edge, drawn over the page's corner.
class Corner(QWidget):
    def __init__(s, o, k, r=16): super().__init__(o); s.k = k; s.r = r; s.resize(r, r); s.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    def paintEvent(s, e):
        q = QPainter(s); q.setRenderHint(QPainter.RenderHint.Antialiasing); r = s.r; a = QPainterPath(); a.addRect(QRectF(0, 0, r, r)); b = QPainterPath(); b.addEllipse(QRectF(-r * (s.k & 1), -r * (s.k >> 1), 2 * r, 2 * r)); q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); q.fillPath(a - b, Look.brush(s))
class Card(QWidget):
    def __init__(s, w): super().__init__(); s.w = w; w.setParent(s); s.c = [Corner(s, k) for k in range(4)]; s.round = True
    def resizeEvent(s, e): s.w.setGeometry(s.rect()); [c.move((s.width() - c.r) * (c.k & 1), (s.height() - c.r) * (c.k >> 1)) for c in s.c]; s.top()
    def top(s): [(c.setVisible(s.round), c.raise_()) for c in s.c]

class Host(QMainWindow):
    def __init__(s):
        super().__init__(); s.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint); s.setLayoutDirection(Qt.LayoutDirection.RightToLeft); s.q = []; s.fr = Frame(s); s.setCentralWidget(s.fr); s.setMinimumSize(420, 320)
        s.note = QWidget(objectName='note'); h = QHBoxLayout(s.note); h.setContentsMargins(14, 7, 8, 7); s.lab = QLabel(); s.lab.setWordWrap(True); h.addWidget(s.lab, 1)
        s.yn = []
        for v in (1, 0): b = QPushButton(); b.clicked.connect(lambda _, v=v: s.answer(v)); h.addWidget(b); s.yn.append(b)
        s.note.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.note.hide(); Look.subs.append(s.paint)
    def btn(s, g, t, f, n=''): b = QToolButton(toolTip=t, accessibleName=t, objectName=n); b.g = g; b.setIcon(glyph(G[g], Look.pal()['ink'])); b.setIconSize(QSize(20, 20)); b.setCursor(Qt.CursorShape.PointingHandCursor); b.setFocusPolicy(Qt.FocusPolicy.TabFocus); b.clicked.connect(lambda _=0: f()); return b
    def winbtns(s): return [s.btn('min', 'تصغير', s.showMinimized), s.btn('two', 'تقسيم الشاشة', lambda: tell('PC.split', str(int(s.winId())))), s.btn('max', 'تكبير', s.grow), s.btn('x', 'إغلاق', s.close, 'cl')]
    def grow(s): s.showNormal() if s.isMaximized() else s.showMaximized()
    def paint(s):
        s.setStyleSheet(Look.css()); s.fr.update(); c = Look.pal()['ink']
        for b in s.findChildren(QToolButton): hasattr(b, 'g') and b.setIcon(glyph(G[b.g], c))
        for b in s.findChildren(Corner): b.update()
    def glass(s): s.fr.update(); [b.update() for b in s.findChildren(Corner)]
    def moveEvent(s, e): super().moveEvent(e); s.glass()
    def question(s, t, f, yes='سماح', no='رفض', of=None): s.q.append((t, f, yes, no, of)); s.ask()
    def cur(s): return s.v.page() if hasattr(s, 'v') else None
    def asked(s): c = s.cur(); return [x for x in s.q if x[4] is None or x[4] is c]
    def gone(s, of): s.q = [x for x in s.q if x[4] is not of]; s.ask()
    def ask(s): L = s.asked(); s.note.setVisible(bool(L)); L and (s.lab.setText(L[0][0]), s.yn[0].setText(L[0][2]), s.yn[1].setText(L[0][3]))
    def answer(s, v):
        L = s.asked()
        if L: s.q.remove(L[0]); L[0][1](v)
        s.ask()
    def full(s, r):
        r.accept(); on = r.toggleOn(); pg = s.sender()
        if on and not getattr(s, 'esc', None): s.esc = QShortcut(QKeySequence('Esc'), s, lambda: s.fp.triggerAction(QWebEnginePage.WebAction.ExitFullScreen)); s.esc.setContext(Qt.ShortcutContext.WindowShortcut)
        if on: s.fp = pg
        if getattr(s, 'esc', None): s.esc.setEnabled(on)
        s.wasmax = s.isMaximized() if on else getattr(s, 'wasmax', False); s.chrome(not on); s.showFullScreen() if on else s.showMaximized() if s.wasmax else s.showNormal()
    def chrome(s, on): pass
    def front(s): s.showNormal() if s.isMinimized() and not s.isMaximized() else s.show(); s.raise_(); s.activateWindow(); return s
    def closeEvent(s, e): [w.end(0) for w in s.findChildren(Over)]; Look.subs.remove(s.paint) if s.paint in Look.subs else None; super().closeEvent(e)
def place(w, W=1080, H=700):
    g = QGuiApplication.primaryScreen().geometry(); W, H = min(W, g.width() - 60), min(H, g.height() - BAR - 28); w.resize(W, H); w.move((g.width() - W) // 2, max(8, (g.height() - BAR - H) // 2))

# A site in its own window: a slim ufast title, then the page.
class Solo(Host):
    def __init__(s, icon=None):
        super().__init__(); s.v = View(); s.v.setPage(Page(web, s.v, s)); s.card = Card(s.v); l = QVBoxLayout(s.fr); l.setContentsMargins(7, 5, 7, 7); l.setSpacing(5); s.top = QWidget(objectName='clear'); h = QHBoxLayout(s.top); h.setContentsMargins(8, 0, 2, 0); h.setSpacing(3)
        if icon: i = QLabel(); i.setPixmap(rounded(icon, 26)); h.addWidget(i); h.addSpacing(6)
        s.ti = QLabel(objectName='ttl'); s.si = QLabel(objectName='mu'); s.ti.setTextFormat(Qt.TextFormat.PlainText); h.addWidget(s.ti); h.addSpacing(8); h.addWidget(s.si, 1); s.ti.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        s.bk = s.btn('back', 'رجوع', s.v.back); s.rl = s.btn('re', 'تحديث', lambda: s.v.page().again())
        for b in (s.bk, s.rl, *s.winbtns()): h.addWidget(b)
        for w in (s.top, s.note): l.addWidget(w)
        l.addWidget(s.card, 1); s.v.urlChanged.connect(lambda u: (s.si.setText(re.sub('^www\\.', '', u.host())), s.bk.setEnabled(s.v.history().canGoBack()))); s.paint()
    def chrome(s, on): s.top.setVisible(on); s.fr.layout().setContentsMargins(*((7, 5, 7, 7) if on else (0, 0, 0, 0))); s.card.round = on; s.card.top()

class Popup(Solo):
    all = []
    def __init__(s, o): super().__init__(); s.setWindowRole('web'); s.v.titleChanged.connect(lambda t: (s.setWindowTitle(t), s.ti.setText(t[:50]))); s.v.page().windowCloseRequested.connect(s.close); place(s, 560, 640); s.show(); Popup.all.append(s)
    def closeEvent(s, e): super().closeEvent(e); s.v.setPage(None); s in Popup.all and Popup.all.remove(s)

class Doze:
    """Pages of the browser nobody looks at. After a minute and a half they stand still; after a long while, or when memory runs short, they are
    put away and come back by themselves when they are opened. The engine says itself what may be lost by it (sound that plays, a form that is
    being filled in), and it is never taken further than that. Sites that may send notices stay awake."""
    seen = {}
    @staticmethod
    def pages():
        try: b = Browser.me; on = b is not None and b.isVisible() and not b.isMinimized(); L = [(b.k.widget(i), on and b.k.widget(i) is b.v()) for i in range(b.k.count())] if b is not None else []
        except RuntimeError: return []
        return [(v, x) for v, x in L if isinstance(v, QWebEngineView)]
    @staticmethod
    def calls(p):
        try: return any(q.permissionType() == QWebEnginePermission.PermissionType.Notifications and q.state() == QWebEnginePermission.State.Granted for q in p.profile().listPermissionsForOrigin(p.url()))
        except (AttributeError, RuntimeError, TypeError): return True
    # A page is asked first whether something was written in it that is not sent yet; then it only stands still. Standing still takes a moment,
    # and only after that can it be put away, if it was not opened meanwhile.
    ASK = "(()=>[...document.querySelectorAll('input,textarea')].some(e=>e.type!=='hidden'&&(/checkbox|radio/.test(e.type)?e.checked!==e.defaultChecked:e.value!==e.defaultValue&&e.value.trim()))||[...document.querySelectorAll('[contenteditable]:not([contenteditable=false])')].some(e=>e.innerText.trim()))()"
    @classmethod
    def away(c, p, k=0):
        S = QWebEnginePage.LifecycleState
        def put(k):
            try:
                if p.isVisible() or p.lifecycleState() != S.Frozen or p.recommendedState() != S.Discarded: return
                p.setLifecycleState(S.Discarded)
                if p.lifecycleState() != S.Discarded and k < 8: QTimer.singleShot(500, lambda: put(k + 1))
            except RuntimeError: pass
        def said(x):
            try:
                if x is not False or p.isVisible(): return None if p.isVisible() else p.setLifecycleState(S.Frozen)
                p.setLifecycleState(S.Frozen); QTimer.singleShot(400, lambda: put(0))
            except RuntimeError: pass
        try:
            if p.lifecycleState() == S.Frozen: p.setLifecycleState(S.Active)
            p.runJavaScript(c.ASK, QWebEngineScript.ScriptWorldId.ApplicationWorld.value, said)
        except RuntimeError: pass
    @classmethod
    def look(c, now=False):
        S = QWebEnginePage.LifecycleState; t = time.time(); m = mon.mem(); free = m.get('MemAvailable', 0) / max(1, m.get('MemTotal', 1)); n = 0; keep = {}
        for v, on in c.pages():
            p = v.page(); k = id(p); q = p.lifecycleState()
            if on or v.isVisible() or p.isLoading() or p.recentlyAudible(): keep[k] = t; continue
            keep[k] = c.seen.get(k, t); idle = t - keep[k]; best = p.recommendedState()
            if best == S.Active or q != S.Discarded and c.calls(p): continue
            if q != S.Discarded and (now or idle > (120 if free < .15 else 900 if free < .4 else 3600)):
                c.away(p); n += 1
            elif q == S.Active and (now or idle > 90): p.setLifecycleState(S.Frozen); n += 1
        c.seen = keep; return n
    @classmethod
    def begin(c): c.tm = QTimer(app); c.tm.setInterval(30000); c.tm.timeout.connect(lambda: c.look()); c.tm.start()
    # «Save memory» in the system monitor: what came free, in bytes
    @classmethod
    def thin(c, _=None):
        a = mon.mem().get('MemAvailable', 0); d = threading.Event(); r = [0]; ui(lambda: (r.__setitem__(0, c.look(True)), d.set())); d.wait(4); mon.Thin.trim(); time.sleep(3.5); return {'free': max(0, mon.mem().get('MemAvailable', 0) - a), 'n': r[0]}

class WebApp(Solo):
    open = {}
    @classmethod
    def show_app(c, i): (c.open.get(i) or c(i)).front()
    def __init__(s, i):
        w = WEBS[i]; p = QPixmap(); p.loadFromData(Apps.icon(i)[0]); super().__init__(p); s.i = i; s.home_ = w[1]; WebApp.open[i] = s; s.setWindowRole('app:' + i); s.setWindowTitle(w[3]); s.ti.setText(w[3]); s.setWindowIcon(QIcon(p)); s.v.page().setBackgroundColor(QColor(Look.pal()['page']))
        s.v.titleChanged.connect(lambda t: s.setWindowTitle(f'{t[:60]}، {w[3]}' if t and w[3] not in t and not t.startswith(('about:', 'data:')) else w[3] if not t or ':' in t[:6] else t)); s.v.load(QUrl(w[1])); place(s, 1120, 740)
    def closeEvent(s, e): super().closeEvent(e); WebApp.open.pop(s.i, None); s.v.page().deleteLater(); s.deleteLater()

def sorry(u, a='تعذّر فتح الصفحة', b='تأكد من الاتصال بالإنترنت ومن كتابة العنوان، ثم أعد المحاولة.'):
    p = Look.pal(); return f"""<html dir=rtl lang=ar><meta name=viewport content="width=device-width"><title>{a}</title><body style="margin:0;min-height:100vh;display:grid;place-content:center;justify-items:center;gap:10px;text-align:center;font:17px/1.8 'Readex Pro','Noto Sans Arabic';background:{p['page']};color:{p['ink']}"><svg width=120 height=120 viewBox="0 0 120 120" fill=none stroke-width=2><path d="M60 6L76 22h22v22l16 16-16 16v22H76l-16 16-16-16H22V76L6 60l16-16V22h22z" stroke="#f3b544"/><path d="M42 54a26 26 0 0 1 36 0M50 63a14 14 0 0 1 20 0M60 74h0M40 40l40 40" stroke="{Look.acc}" stroke-width=4 stroke-linecap=round /></svg><h2 style="margin:8px 0 0;font-weight:600">{a}</h2><p style="margin:0;max-width:30em;color:{p['mute']}">{b}</p><a href="{html.escape(u)}" style="margin-top:10px;padding:10px 28px;border-radius:14px;background:{Look.acc};color:{p['on']};text-decoration:none;font-weight:500">إعادة المحاولة</a></html>"""

# ---------------------------------------------------------------- the browser: the address in the middle of a slim bar, the open pages at the side, and the wallpaper's own glass behind them
class Tab(QFrame):
    def __init__(s, o):
        super().__init__(objectName='tab'); s.o = o; s.full = ''; s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.setFixedHeight(42); s.setCursor(Qt.CursorShape.PointingHandCursor); h = s.h = QHBoxLayout(s); h.setContentsMargins(12, 0, 6, 0); h.setSpacing(10); s.i = QLabel(); s.i.setFixedSize(18, 18); s.i.setScaledContents(True); s.i.setPixmap(glyph(G['globe'], '#8aa0a8').pixmap(36)); s.t = QLabel(); s.t.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute); s.t.setTextFormat(Qt.TextFormat.PlainText); s.t.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred); s.x = o.h.btn('x', 'إغلاق الصفحة', lambda: o.shut.emit(o.L.index(s))); s.x.setIconSize(QSize(14, 14)); h.addWidget(s.i); h.addWidget(s.t, 1); h.addWidget(s.x); s.slim(o.h.mini)
    def mousePressEvent(s, e): (s.o.shut.emit(s.o.L.index(s)) if e.button() == Qt.MouseButton.MiddleButton else s.o.pick(s.o.L.index(s)))
    def enterEvent(s, e): s.x.setVisible(not s.o.h.mini)
    def leaveEvent(s, e): s.x.setVisible(not s.o.h.mini and s.property('on') == '1')
    def slim(s, on): s.t.setVisible(not on); s.x.setVisible(not on and s.property('on') == '1'); s.h.setContentsMargins(*((13, 0, 13, 0) if on else (12, 0, 6, 0)))
    def say(s, t): s.full = t; s.setToolTip(t); s.resizeEvent(None)
    def resizeEvent(s, e): s.t.setText(s.t.fontMetrics().elidedText(s.full, Qt.TextElideMode.ElideRight, max(30, s.width() - 82)))
class Tabs(QScrollArea):
    changed = pyqtSignal(int); shut = pyqtSignal(int)
    def __init__(s, h): super().__init__(); s.h = h; s.L = []; s.n = -1; s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); s.b = QWidget(objectName='clear'); s.v = QVBoxLayout(s.b); s.v.setContentsMargins(0, 0, 0, 0); s.v.setSpacing(4); s.v.addStretch(1); s.setWidget(s.b); s.viewport().setAutoFillBackground(False)
    def count(s): return len(s.L)
    def add(s, t): w = Tab(s); s.L.append(w); s.v.insertWidget(len(s.L) - 1, w); w.say(t); w.x.setIcon(glyph(G['x'], Look.pal()['ink'])); return len(s.L) - 1
    def text(s, i, t): 0 <= i < len(s.L) and s.L[i].say(t)
    def icon(s, i, c): 0 <= i < len(s.L) and not c.isNull() and s.L[i].i.setPixmap(c.pixmap(36))
    def pick(s, i):
        s.n = i
        for k, w in enumerate(s.L): w.setProperty('on', '1' if k == i else '0'); w.x.setVisible(k == i and not s.h.mini); w.style().unpolish(w); w.style().polish(w)
        s.ensureWidgetVisible(s.L[i]); s.changed.emit(i)
    def drop(s, i): w = s.L.pop(i); s.v.removeWidget(w); w.deleteLater(); s.pick(min(s.n if s.n < i else max(0, s.n - 1), len(s.L) - 1))

ENGS = [('google', 'قوقل'), ('bing', 'بنق'), ('duck', 'دك دك قو')]
def seen(u):
    # Which engine, kind of results and words an address stands for, if it is one of our searches.
    from urllib.parse import parse_qs; p = urlparse(u); q = {k: v[0] for k, v in parse_qs(p.query).items()}; h = p.netloc
    if h.startswith('www.google.') and p.path == '/search': return 'google', {'2': 'img', '7': 'vid', '28': 'shop'}.get(q.get('udm')) or {'isch': 'img', 'vid': 'vid', 'shop': 'shop', 'nws': 'news'}.get(q.get('tbm'), 'web'), q.get('q', '')
    if h.startswith('www.google.') and p.path.startswith('/maps/search/'): return 'google', 'map', unquote(p.path.split('/')[3]).replace('+', ' ')
    if h.endswith('bing.com') and q.get('q'): return 'bing', {'images': 'img', 'videos': 'vid', 'shop': 'shop', 'news': 'news', 'maps': 'map'}.get(p.path.split('/')[1], 'web'), q['q']
    if h == 'duckduckgo.com' and q.get('q'): return 'duck', {'images': 'img', 'videos': 'vid', 'shopping': 'shop', 'news': 'news'}.get(q.get('ia'), 'map' if 'iaxm' in q else 'web'), q['q']
# Google's accounts are entered from a large browser only. What leads to that door and back by itself is left alone.
def shutout(u): return u.host() == 'accounts.google.com' and bool(re.match(r'/(v\d/)?(signin|ServiceLogin|InteractiveLogin|AccountChooser|AddSession)', u.path()))
def meant(u, came):
    q = parse_qs(u.query()); to = (q.get('continue') or [''])[0]; h = urlparse(to).netloc
    return to if 'client_id' not in q and 'OAuth' not in u.query() and (h == 'google.com' or h.endswith(('.google.com', '.youtube.com'))) else came if came.startswith('http') else 'https://myaccount.google.com/'
# The sites that were entered with an account: Chrome fills their pages from the start
def inside(u): return u.scheme() in ('http', 'https') and u.host() in Browser.kept.get('in', [])

# ---------------------------------------------------------------- a page of the browser that real Chrome fills
# Google's accounts are entered from a large browser only, so Chrome itself works inside the page: its window has no frame of its own, lies exactly
# over the page's place, moves, folds and closes with it, and is never seen outside. It says to every site what it is, for that is what it is.
class Kr(QWidget):
    DIR = HOME / '.var/app' / CHROME / 'config/ufast'; all = {}; due = []; KEYS = {'t': 'tab', 'w': 'shut', 'l': 'addr', 'b': 'side', 'd': 'star', 'Tab': 'next'}
    @staticmethod
    def has(): return CHROME in Apps.flat
    def __init__(s, o, u='', i=None, door=False):
        super().__init__(); s.o = o; s.u = QUrl(u); s.door = door; s.i = None; s.name = ''; s.full = False; s.z = 1.; s.off = False; s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.setObjectName('kr'); v = QVBoxLayout(s); v.setSpacing(14); v.addStretch(1)
        s.ic = QLabel(); s.ic.setPixmap(glyph(G['globe'], Look.acc, 1.4, 34).pixmap(68)); s.a = QLabel(objectName='big'); s.b = QLabel(objectName='say'); s.b.setWordWrap(True); s.b.setFixedWidth(460); s.p = QProgressBar(textVisible=False, maximum=100); s.p.setFixedWidth(320); s.y = QPushButton('جهّزه', objectName='yes'); s.y.setMinimumWidth(190); s.y.clicked.connect(s.fetch)
        for w in (s.ic, s.a, s.b, s.p, s.y): w.setAlignment(Qt.AlignmentFlag.AlignCenter) if isinstance(w, QLabel) else None; v.addWidget(w, 0, Qt.AlignmentFlag.AlignCenter)
        v.addStretch(1); s.tm = QTimer(s); s.tm.setInterval(500); s.tm.timeout.connect(s.watch)
        if i: s.take(i)
        elif s.has(): s.run()
        else: s.say('تجهيز حساب قوقل', 'قوقل لا يقبل الدخول إلى حساباته إلا من كروم. أجهّز محرّكه هنا مرة واحدة، وحجمه نحو ٤٠٠ م.ب، وبعدها تدخل بحسابك من هذه الصفحة نفسها.', y=True)
    def say(s, a, b='', y=False, p=None): s.a.setText(a); s.b.setText(b); s.b.setFixedHeight(max(1, s.b.heightForWidth(460))); s.b.setVisible(bool(b)); s.y.setVisible(y); s.p.setVisible(p is not None); p is not None and (s.p.setMaximum(100 if p else 0), s.p.setValue(p))
    # ---- bringing Chrome, once
    def fetch(s): Apps.cmd('install', CHROME); s.say('يُنزَّل محرّك كروم', 'أتصل بالمصدر', p=0); s.n = 0; s.tm.start()
    def watch(s):
        j = Apps.jobs.get(CHROME); k = getattr(j, 'said', None) or {}
        if s.has() and not j: s.tm.stop(); return s.run()
        if j: s.n = 0; return s.say('يُنزَّل محرّك كروم', k.get('m') or 'أتصل بالمصدر', p=int(k.get('p') or 0))
        s.n += 1
        if s.n > 8: s.tm.stop(); s.say('لم يكتمل التنزيل', 'تأكد من الإنترنت ومن المساحة الفارغة، ثم أعد المحاولة.', y=True)
    # ---- starting it, and taking the window that opens. One who pressed «sign in» comes straight to the door, and from there to the site.
    def first(s): u = s.u.toString(QUrl.ComponentFormattingOption.FullyEncoded); return 'https://accounts.google.com/ServiceLogin?hl=ar&continue=' + quote(u, safe='') if s.door else u
    def run(s):
        s.say('يفتح…', s.u.host()); d = s.DIR / 'Default'; f = d / 'Preferences'
        if not f.exists():
            d.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps({'browser': {'custom_chrome_frame': False}, 'translate': {'enabled': False}, 'signin': {'allowed': False, 'allowed_on_next_startup': False}, 'download': {'default_directory': str(DOWN), 'prompt_for_download': False}, 'intl': {'accept_languages': 'ar,en-US,en', 'selected_languages': 'ar,en-US,en'}}), encoding='utf-8')
        Kr.due.append(s); subprocess.Popen(['flatpak', 'run', '--env=LANGUAGE=ar', CHROME, f'--user-data-dir={s.DIR}', '--class=ufasttab', '--no-first-run', '--no-default-browser-check', '--password-store=basic', '--hide-crash-restore-bubble', '--lang=ar', '--app=' + s.first()], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        QTimer.singleShot(45000, lambda: s in Kr.due and (Kr.due.remove(s), s.say('لم يفتح محرّك كروم', 'أغلق الصفحة وافتحها من جديد. وإن تكرر، احذف كروم من المتجر ثم جهّزه هنا.')))
    def take(s, i): old, s.i = s.i, i; Kr.all[i] = s; old and wm.kr_end(old); s.say(''); s.ic.hide(); QTimer.singleShot(0, lambda: s.here() and s.show_())
    @classmethod
    def seen(c, i):
        k = c.all.get(i)
        if k: return (k.place(True), [QTimer.singleShot(t, k.place) for t in (350, 1200)]) if k.here() else k.hide_()
        while c.due:
            k = c.due.pop(0)
            try: return k.take(i)
            except RuntimeError: continue
        b = browser(); b.adopt(Kr(b, i=i))                       # opened by a page inside Chrome itself
    @classmethod
    def named(c, i, n): k = c.all.get(i); k and n and (setattr(k, 'name', n), k.o.called(k))
    @classmethod
    def left(c, i): k = c.all.pop(i, None); k and k.i == i and (setattr(k, 'i', None), k.o.lost(k))
    # ---- where it lies
    def here(s):
        try: return s.i and s.isVisible() and not s.off and not s.window().isMinimized()
        except RuntimeError: return False
    def box(s): z = desk.devicePixelRatioF(); p = s.mapToGlobal(QPoint(0, 0)); return [round(v * z) for v in (p.x(), p.y(), s.width(), s.height())], round(16 * z) if s.o.card.round else 0
    def place(s, front=False): s.here() and not s.full and wm.kr_put(s.i, int(s.window().winId()), *s.box(), front)
    def show_(s): s.i and wm.kr_show(s.i); s.place(True); [QTimer.singleShot(t, s.place) for t in (350, 1200)]
    def hide_(s): s.i and wm.kr_hide(s.i)
    def showEvent(s, e): super().showEvent(e); QTimer.singleShot(0, lambda: s.here() and s.show_())
    def hideEvent(s, e): super().hideEvent(e); s.hide_() if not s.window().isMinimized() else None
    def resizeEvent(s, e): super().resizeEvent(e); s.place()
    def veil(s, on): s.off = on; s.hide_() if on else s.show_()
    def end(s): i, s.i = s.i, None; i and (Kr.all.pop(i, None), wm.kr_end(i)); s in Kr.due and Kr.due.remove(s); s.tm.stop()
    # ---- what the browser asks of any page, answered with Chrome's own keys
    def key(s, *k): s.i and wm.kr_key(s.i, k)
    def page(s): return s
    def at(s): return s.u
    def url(s): return s.u
    def title(s): return s.name or s.u.host()
    def icon(s): return QIcon()
    def history(s): return s
    def canGoBack(s): return bool(s.i)
    def canGoForward(s): return bool(s.i)
    def back(s): s.key('Alt_L', 'Left')
    def forward(s): s.key('Alt_L', 'Right')
    def again(s): s.key('Control_L', 'r')
    def stop(s): s.key('Escape')
    def isLoading(s): return False
    def zoomFactor(s): return s.z
    def setZoomFactor(s, v): s.key('Control_L', 'equal' if v > s.z else '0' if v == 1 else 'minus'); s.z = v
    def findText(s, *a): pass
    def runJavaScript(s, *a): pass
    def setBackgroundColor(s, c): pass
    def load(s, u): s.o.load(s, u)

# Looks for a word in the page, from a slim bar above it.
class Find(QWidget):
    def __init__(s, o):
        super().__init__(objectName='note'); s.o = o; s.v = None; s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); h = QHBoxLayout(s); h.setContentsMargins(8, 6, 8, 6); h.setSpacing(4); s.a = QLineEdit(placeholderText='ابحث في هذه الصفحة', objectName='line'); s.n = QLabel(objectName='mu'); h.addWidget(s.a, 1); h.addSpacing(6); h.addWidget(s.n); h.addSpacing(6)
        for b in (o.btn('up', 'السابق', lambda: s.go(True)), o.btn('dn', 'التالي', s.go), o.btn('x', 'إغلاق البحث', s.stop)): h.addWidget(b)
        s.a.textChanged.connect(lambda t: s.go()); s.a.returnPressed.connect(s.go); QShortcut(QKeySequence('Esc'), s, s.stop, context=Qt.ShortcutContext.WidgetWithChildrenShortcut); s.hide()
    def start(s, v): s.v = v; s.show(); s.a.setFocus(); s.a.selectAll(); s.go()
    def go(s, back=False):
        t = s.a.text()
        if s.v: s.v.page().findText(t, QWebEnginePage.FindFlag.FindBackward if back else QWebEnginePage.FindFlag(0), lambda r: s.n.setText('' if not t else ar(f'{r.activeMatch()} من {r.numberOfMatches()}') if r.numberOfMatches() else 'لا نتائج'))
    def stop(s):
        if s.isVisible(): s.hide(); s.v and s.v.page().findText(''); s.v and s.v.setFocus()

# One file on its way down: its name, how far it is, and a way to stop it.
class Down(QFrame):
    def __init__(s, o, d):
        super().__init__(objectName='dn'); s.d = d; s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.setCursor(Qt.CursorShape.PointingHandCursor); g = QGridLayout(s); g.setContentsMargins(12, 8, 6, 9); g.setHorizontalSpacing(6); g.setVerticalSpacing(5); s.t = QLabel(d.downloadFileName()); s.t.setTextFormat(Qt.TextFormat.PlainText); s.t.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred); s.t.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute); s.i = QLabel('يبدأ التنزيل', objectName='mu'); s.p = QProgressBar(textVisible=False, maximum=100); s.x = o.btn('x', 'إلغاء التنزيل', s.end); s.x.setIconSize(QSize(15, 15))
        g.addWidget(s.t, 0, 0); g.addWidget(s.x, 0, 1, 2, 1); g.addWidget(s.i, 1, 0); g.addWidget(s.p, 2, 0, 1, 2); g.setColumnStretch(0, 1); d.receivedBytesChanged.connect(s.on); d.stateChanged.connect(s.on); s.on()
    def on(s, *a):
        S = QWebEngineDownloadRequest.DownloadState; d = s.d; k = d.state(); n, m = d.receivedBytes(), d.totalBytes(); mb = lambda b: ar(f'{b / 1048576:.1f}'.replace('.', '٫'))
        s.p.setVisible(k == S.DownloadInProgress); s.p.setMaximum(100 if m > 0 else 0); m > 0 and s.p.setValue(int(n * 100 / m))
        s.i.setText({S.DownloadCompleted: 'اكتمل. اضغط هنا لتثبيته' if Pkg.kind(d.downloadFileName()) in ('app', 'deb', 'ref') else f'اكتمل، {mb(n)} م.ب', S.DownloadCancelled: 'أُلغي', S.DownloadInterrupted: 'توقف التنزيل'}.get(k) or (f'{mb(n)} من {mb(m)} م.ب' if m > 0 else f'{mb(n)} م.ب')); s.x.setToolTip('إخفاء' if k != S.DownloadInProgress else 'إلغاء التنزيل')
    def end(s): s.d.cancel() if s.d.state() == QWebEngineDownloadRequest.DownloadState.DownloadInProgress else None; Browser.downs.remove(s.d) if s.d in Browser.downs else None; s.hide(); s.deleteLater()
    def mousePressEvent(s, e):
        f = DOWN / s.d.downloadFileName()
        if s.d.state() == QWebEngineDownloadRequest.DownloadState.DownloadCompleted and Pkg.kind(f) and f.is_file(): tell('PC.pkg', Pkg.info(f))
        else: tell('PC.files', str(DOWN))

# The address: the site's name in the middle while you read, and the whole of it, chosen, as soon as you press it.
class Addr(QLineEdit):
    def __init__(s, o): super().__init__(objectName='addr', placeholderText='ابحث في الويب أو اكتب عنوانًا'); s.o = o; s.setAlignment(Qt.AlignmentFlag.AlignCenter); s.setFrame(False)
    def ring(s, on): p = s.parentWidget(); p.setProperty('on', '1' if on else '0'); p.style().unpolish(p); p.style().polish(p)
    STAY = (Qt.FocusReason.PopupFocusReason, Qt.FocusReason.ActiveWindowFocusReason)
    def focusInEvent(s, e):
        super().focusInEvent(e); s.ring(True)
        if s.isModified() or e.reason() == Qt.FocusReason.PopupFocusReason: return
        s.setText(s.o.words(True)); s.setAlignment(Qt.AlignmentFlag.AlignAbsolute | (Qt.AlignmentFlag.AlignLeft if s.text().isascii() and s.text() else Qt.AlignmentFlag.AlignRight)); QTimer.singleShot(0, s.selectAll)
    def focusOutEvent(s, e):
        super().focusOutEvent(e)
        if e.reason() not in s.STAY: s.ring(False); s.setModified(False); s.setAlignment(Qt.AlignmentFlag.AlignCenter); s.setText(s.o.words())
    def keyPressEvent(s, e): s.o.v().setFocus() if e.key() == Qt.Key.Key_Escape else super().keyPressEvent(e)

class Browser(Host):
    me = None; downs = []; mine = {'marks': [], 'hist': []}; kept = load('browser.json', {}); eng = kept.get('eng', 'google'); W = (244, 66)
    @classmethod
    def keep(c, **k): c.kept.update(k); c.eng = c.kept.get('eng', 'google'); store('browser.json', c.kept)
    def __init__(s):
        super().__init__(); Browser.me = s; s.setWindowRole('browser'); s.setWindowTitle('متصفح ufast'); s.setWindowIcon(QIcon(str(SITE / 'icons/web.webp'))); s.marks = set(Browser.mine['marks']); s.want = s.mini = bool(Browser.kept.get('mini'))
        box = QVBoxLayout(s.fr); box.setContentsMargins(8, 6, 8, 8); box.setSpacing(6)
        def row(*w, gap=2):
            h = QHBoxLayout(); h.setSpacing(gap); h.setContentsMargins(0, 0, 0, 0)
            for x in w: h.addStretch(x) if isinstance(x, int) else h.addWidget(x)
            return h
        # ---- the bar: ways on the right, the address in the middle, the window on the left
        s.sd = s.btn('side', 'طيّ القائمة الجانبية', s.side); s.bk = s.btn('back', 'رجوع', lambda: s.v().back()); s.fw = s.btn('next', 'تقدم', lambda: s.v().forward()); s.rl = s.btn('re', 'تحديث', lambda: s.v().stop() if s.busy() else s.v().page().again()); s.hm = s.btn('home', 'صفحة البداية', lambda: s.v().load(QUrl(ORIGIN + '/pc/start.html')))
        s.pill = QFrame(objectName='pill'); s.pill.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.pill.setFixedHeight(42); s.pill.setMaximumWidth(680); h = QHBoxLayout(s.pill); h.setContentsMargins(5, 0, 5, 0); h.setSpacing(2); s.lk = s.btn('find', 'عن اتصال هذه الصفحة', s.safe); s.a = Addr(s); s.a.returnPressed.connect(s.go); s.st = s.btn('star', 'أضف إلى المفضلة', s.star); [(b.setObjectName('in'), b.setIconSize(QSize(18, 18))) for b in (s.lk, s.st)]; h.addWidget(s.lk); h.addWidget(s.a, 1); h.addWidget(s.st)
        s.dl = s.btn('down', 'التنزيلات', lambda: tell('PC.files', str(DOWN))); s.mr = s.btn('more', 'المزيد', s.more)
        s.top = QWidget(objectName='clear'); s.wb = s.winbtns(); h = row(s.sd, s.bk, s.fw, s.rl, s.hm, 1, s.pill, 1, s.dl, s.mr, *s.wb); h.setStretchFactor(s.pill, 12); h.insertSpacing(5, 8); h.insertSpacing(9, 8); h.insertSpacing(12, 10); s.top.setLayout(h); box.addWidget(s.top)
        s.m = QStandardItemModel(s); c = QCompleter(s.m, s); c.setFilterMode(Qt.MatchFlag.MatchContains); c.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive); c.setMaxVisibleItems(7); s.hl = Hints(); s.hl.setMouseTracking(True); s.hl.setMinimumWidth(380); s.hl.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); s.hl.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); c.setPopup(s.hl); s.hl.setItemDelegate(Hint(s.hl)); s.hl.setStyleSheet(Look.css()); s.a.setCompleter(c); c.activated[str].connect(lambda t: QTimer.singleShot(0, s.go)); s.a.textEdited.connect(lambda t: (s.hints(), s.lk.setIcon(glyph(G['find'], Look.acc, 2))))
        # ---- the side: the sites you keep near, then the open pages. Folded, only their signs remain.
        s.rail = QWidget(objectName='clear'); s.rail.setFixedWidth(s.W[s.mini]); r = QVBoxLayout(s.rail); r.setContentsMargins(0, 0, 0, 0); r.setSpacing(8); s.pins = QWidget(objectName='clear'); g = QGridLayout(s.pins); g.setContentsMargins(0, 0, 0, 2); g.setSpacing(7)
        for i, w in enumerate([w for w in WEBS.values() if w[2] != 'd'][:8]):
            b = QToolButton(toolTip=w[3], accessibleName=w[3], objectName='pin'); p = QPixmap(); p.loadFromData(Apps.icon(w[0])[0]); b.setIcon(QIcon(rounded(p, 80))); b.setIconSize(QSize(34, 34)); b.setCursor(Qt.CursorShape.PointingHandCursor); b.clicked.connect(lambda _, u=w[1]: s.v().load(QUrl(u))); g.addWidget(b, i // 4, i % 4)
        r.addWidget(s.pins); s.nw = s.btn('plus', 'صفحة جديدة', lambda: s.tab(), 'new'); s.nw.setText('صفحة جديدة'); s.nw.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed); r.addWidget(s.nw); s.t = Tabs(s); r.addWidget(s.t, 1); s.dls = QWidget(objectName='clear'); QVBoxLayout(s.dls).setContentsMargins(0, 0, 0, 0); s.dls.layout().setSpacing(6); r.addWidget(s.dls); [s.down(d) for d in Browser.downs[-3:]]
        h = QHBoxLayout(); h.setSpacing(8); box.addLayout(h, 1); h.addWidget(s.rail); q = QVBoxLayout(); q.setSpacing(6); h.addLayout(q, 1); q.addWidget(s.note); s.fb = Find(s); q.addWidget(s.fb)
        s.k = QStackedWidget(); s.card = Card(s.k); q.addWidget(s.card, 1); s.p = QWidget(s.card); s.p.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents); s.p.setAttribute(Qt.WidgetAttribute.WA_StyledBackground); s.p.setGeometry(0, 0, 0, 3); s.t.changed.connect(s.pick); s.t.shut.connect(s.shut); s.fold(); s.paint()
        at = lambda: (s.a.setFocus(), s.a.selectAll())
        for k, f in (('Ctrl+T', lambda: s.tab()), ('Ctrl+W', lambda: s.shut(s.t.n)), ('Ctrl+L', at), ('Ctrl+B', s.side), ('Ctrl+P', s.print_), ('Ctrl+R', lambda: s.v().page().again()), ('F5', lambda: s.v().page().again()), ('Alt+Left', lambda: s.v().back()), ('Alt+Right', lambda: s.v().forward()), ('Ctrl+Tab', lambda: s.t.pick((s.t.n + 1) % s.t.count())), ('Ctrl+F', s.find), ('Ctrl++', lambda: s.zoom(.1)), ('Ctrl+=', lambda: s.zoom(.1)), ('Ctrl+-', lambda: s.zoom(-.1)), ('Ctrl+0', lambda: s.zoom(0)), ('Ctrl+D', s.star)): QShortcut(QKeySequence(k), s, f)
        place(s, 1240, 780)
    def css(s):
        a = Look.acc; w = lambda d, l: f'rgba(255,255,255,{d})' if Look.dark else l; soft, hov, on, line = w(20, 'rgba(255,255,255,130)'), w(34, 'rgba(255,255,255,190)'), w(44, 'rgba(255,255,255,235)'), w(26, 'rgba(14,40,60,26)')
        return Look.css() + f"""
QToolButton{{border-radius:12px}}QToolButton:hover{{background:{hov}}}QToolButton:disabled{{background:transparent}}QToolButton#cl:hover{{background:#d3344c}}
QFrame#pill{{background:{soft};border:1px solid {line};border-radius:21px}}QFrame#pill:hover{{background:{hov}}}QFrame#pill[on="1"]{{background:{Look.pal()['card']};border:2px solid {a}}}
QLineEdit#addr{{background:transparent;border:0;min-height:0;padding:0 6px;font-size:15px}}QToolButton#in{{min-width:32px;max-width:32px;min-height:32px;max-height:32px;border-radius:16px}}
QToolButton#pin{{min-width:0;max-width:200px;min-height:54px;max-height:54px;border-radius:16px;background:{soft}}}QToolButton#pin:hover{{background:{on}}}
QToolButton#new{{min-width:0;max-width:600px;min-height:40px;max-height:40px;border-radius:13px;border:1px dashed {w(60, 'rgba(14,40,60,70)')};color:{Look.pal()['ink']}}}QToolButton#new:hover{{background:{hov}}}
QFrame#tab{{border-radius:13px;background:transparent}}QFrame#tab:hover{{background:{soft}}}QFrame#tab[on="1"]{{background:{on}}}
QFrame#dn{{background:{soft}}}QFrame#dn:hover{{background:{hov}}}QScrollBar:vertical{{width:6px}}"""
    def paint(s):
        super().paint()
        if not hasattr(s, 'p'): return
        s.setStyleSheet(s.css()); s.p.setStyleSheet(f'background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {Look.acc},stop:1 #ffc24a)'); s.k.count() and s.sync(); [s.mark(i, s.k.widget(i).url().toString().startswith(ORIGIN)) for i in range(s.k.count()) if s.k.widget(i).icon().isNull() or s.k.widget(i).url().toString().startswith(ORIGIN)]
    def down(s, d): s.dls.layout().addWidget(Down(s, d)); s.paint()
    def v(s): return s.k.currentWidget()
    def cur(s): v = s.v(); return v and v.page()
    def kr(s): v = s.v(); return v if isinstance(v, Kr) else None
    def busy(s): return s.v().page().isLoading()
    # ---- folding the side
    def fold(s):
        s.pins.setVisible(not s.mini); s.dls.setVisible(not s.mini); s.nw.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if s.mini else Qt.ToolButtonStyle.ToolButtonTextBesideIcon); [t.slim(s.mini) for t in s.t.L]; s.sd.setToolTip('فتح القائمة الجانبية' if s.mini else 'طيّ القائمة الجانبية')
    def side(s): s.want = not s.mini; Browser.keep(mini=s.want); s.slide(s.want)
    def resizeEvent(s, e): super().resizeEvent(e); hasattr(s, 'fb') and s.slide(s.want or s.width() < 820); s.hm.setVisible(s.width() > 700); s.dl.setVisible(s.width() > 700); s.wb[1].setVisible(s.width() > 560); s.fw.setVisible(s.width() > 700)
    def slide(s, on):
        if s.mini == on: return
        s.mini = on; on and s.fold()
        if LITE: s.rail.setFixedWidth(s.W[on]); return s.fold()
        a = s.an = QVariantAnimation(s); a.setDuration(260); a.setEasingCurve(QEasingCurve.Type.OutCubic); a.setStartValue(s.rail.width()); a.setEndValue(s.W[on]); a.valueChanged.connect(s.rail.setFixedWidth); a.finished.connect(s.fold); a.start()
    def chrome(s, on): s.top.setVisible(on); s.rail.setVisible(on); s.fr.layout().setContentsMargins(*((8, 6, 8, 8) if on else (0, 0, 0, 0))); s.card.round = on; s.card.top()
    def fresh(s): v = s.make(); s.k.addWidget(v); i = s.t.add('صفحة جديدة'); s.mark(i, True); s.t.pick(i); s.front(); return v.page()
    def make(s):
        v = View(); v.setPage(Page(web, v, s)); v.page().setBackgroundColor(QColor(Look.pal()['page']))
        at = lambda: s.k.indexOf(v); v.titleChanged.connect(lambda t: (s.t.text(at(), 'صفحة البداية' if v.url().toString().startswith(ORIGIN) else t or 'صفحة'), s.sync())); v.iconChanged.connect(lambda c: s.t.icon(at(), c)); v.urlChanged.connect(lambda u: s.moved(v, u)); v.loadStarted.connect(s.sync); v.loadProgress.connect(lambda n: v is s.v() and s.bar(n)); v.loadFinished.connect(lambda ok, v=v: s.done(v, ok)); v.page().windowCloseRequested.connect(lambda: s.shut(at())); return v
    # ---- pages that Chrome fills
    def swap(s, old, new):
        i = s.k.indexOf(old)
        if i < 0: return
        on = s.v() is old; s.k.insertWidget(i, new); s.k.removeWidget(old); s.end(old); s.mark(i, False); s.t.text(i, new.title() or 'صفحة'); on and s.pick(i)
    def turn(s, v, u, door=False):
        h = QUrl(u).host(); L = Browser.kept.get('in', []); h in L or Browser.keep(**{'in': [*L, h][-60:]}); s.swap(v, Kr(s, u, door=door))
    def load(s, k, u):
        if inside(u): return s.swap(k, Kr(s, u.toString()))
        v = s.make(); s.swap(k, v); v.load(u)
    def adopt(s, k): s.k.addWidget(k); i = s.t.add('صفحة جديدة'); s.mark(i, False); s.t.pick(i); s.front()
    def called(s, k): s.t.text(s.k.indexOf(k), k.title()); s.sync()
    def lost(s, k): i = s.k.indexOf(k); i >= 0 and s.shut(i)
    def end(s, v): v.end() if isinstance(v, Kr) else v.page().deleteLater(); v.deleteLater()
    def moveEvent(s, e): super().moveEvent(e); k = s.kr() if hasattr(s, 'k') else None; k and k.place()
    def does(s, w): {'tab': s.tab, 'shut': lambda: s.shut(s.t.n), 'addr': lambda: (s.front(), s.a.setFocus(), s.a.selectAll()), 'side': s.side, 'star': s.star, 'next': lambda: s.t.pick((s.t.n + 1) % s.t.count())}[w]()
    # A page that brings no sign of its own wears ours
    def mark(s, i, own): 0 <= i < len(s.t.L) and s.t.L[i].i.setPixmap(glyph(G['home' if own else 'globe'], Look.acc, 2).pixmap(36))
    def bar(s, n): s.p.resize(int(s.card.width() * (n if n < 100 else 0) / 100), 3); s.p.raise_()
    def tab(s, u=None): p = s.fresh(); p.load(u or QUrl(ORIGIN + '/pc/start.html')); (s.v() if u else s.a).setFocus(); return s
    # The start page chooses the engine by its own address; a door that Google keeps shut for small browsers is opened in Chrome.
    def moved(s, v, u):
        m = re.fullmatch('eng=(google|bing|duck)', u.fragment()); own = u.toString().startswith(ORIGIN); (own or v.icon().isNull()) and s.mark(s.k.indexOf(v), own); v.page().setBackgroundColor(QColor(Look.pal()['page'] if own or u.scheme() in ('data', 'about', '') else '#ffffff'))
        if m and u.toString().startswith(ORIGIN + '/pc/start.html'): Browser.keep(eng=m[1])
        s.sync()
    def start(s, v): v.page().runJavaScript(f'mine({json.dumps(Browser.mine)},{json.dumps(Browser.eng)},{json.dumps(Look.acc)},{json.dumps(Look.at)})')
    def done(s, v, ok):
        s.sync(); u = v.url()
        if u.toString().startswith(ORIGIN + '/pc/start.html'): s.start(v)
        if ok and u.scheme() in ('http', 'https') and not u.toString().startswith(ORIGIN) and not shutout(u): tell('UB.hist', u.toString())
    def pick(s, i): hasattr(s, 'fb') and s.fb.stop(); s.k.setCurrentIndex(i); s.card.top(); s.bar(100); s.a.hasFocus() and s.v().setFocus(); s.sync(); s.ask()
    def shut(s, i):
        if s.t.count() < 2: return s.close()
        v = s.k.widget(i); s.k.removeWidget(v); s.t.drop(i); s.end(v)
    # What the address shows: our own page nothing, a search its words, a site its name, and all of it when it is being written
    def words(s, full=False):
        v = s.v(); u = v.page().at().toString() if v else ''; r = seen(u)
        if s.kr() and not full: return 'كروم  ·  ' + v.title()              # where Chrome has gone since is not known here, so no address is claimed
        if u.startswith(ORIGIN) or u in ('', 'about:blank'): return ''
        if r: return r[2]
        u = unquote(u) if '%' in u and len(u) < 300 else u
        return re.sub(r'/$', '', u) if full else re.sub(r'^https?://(www\.)?|[/?#].*$', '', u) or u[:60]
    def sync(s):
        v = s.v()
        if not v: return
        u = v.page().at().toString(); own = u.startswith(ORIGIN) or u in ('', 'about:blank'); r = seen(u); ink = Look.pal()['ink']; t = 'صفحة البداية' if own else v.title(); s.setWindowTitle(t + '، متصفح ufast')
        if not s.a.hasFocus(): s.a.setText(s.words()); s.a.setToolTip('' if own else u)
        s.bk.setEnabled(v.history().canGoBack()); s.fw.setEnabled(v.history().canGoForward())
        for b, n in ((s.bk, 'back'), (s.fw, 'next')): b.setIcon(glyph(G[n], ink if b.isEnabled() else '#5d707a' if Look.dark else '#a9b7bd', 2))
        s.rl.g = 'stop' if s.busy() else 're'; s.rl.setIcon(glyph(G[s.rl.g], ink)); s.st.setVisible(not own); s.st.setIcon(glyph(G['star'], '#ffb52e' if u in s.marks else ink, 3 if u in s.marks else 1.8)); s.lk.setIcon(glyph(G['globe' if s.kr() else 'find' if own or r else 'lock' if u.startswith('https') else 'warn'], '#e0523c' if u.startswith('http:') and not own else ink, 1.9))
    def hints(s):
        L = {}
        for u in [*s.marks, *Browser.mine['hist']]: r = seen(u); L.setdefault(r[2] if r else re.sub(r'^https://(www\.)?|/$', '', unquote(u)), not r)
        s.m.clear(); s.hl.setStyleSheet(Look.css())
        for x, site in list(L.items())[:60]: i = QStandardItem(x); i.setData(site, Qt.ItemDataRole.UserRole); s.m.appendRow(i)
    def go(s):
        t = s.a.text().strip()
        if not t: return
        if re.match(r'(https?|file)://', t): u = QUrl(t)
        elif re.fullmatch(r'[\w\-]+(\.[\w\-]+)+(:\d+)?(/\S*)?', t): u = QUrl('https://' + t)
        else: r = seen(s.v().url().toString()); u = QUrl(search(Browser.eng, r[1] if r else 'web', t))
        s.a.setModified(False); s.v().setFocus(); s.v().load(u)
    def print_(s): k = s.kr(); k.key('Control_L', 'p') if k else paper(s.v().page(), s)
    def zoom(s, d): v = s.v(); v.setZoomFactor(1 if not d else max(.4, min(3, v.zoomFactor() + d))); s.sync()
    def star(s):
        u = s.v().url().toString()
        if u.startswith('http') and not u.startswith(ORIGIN): on = u not in s.marks; s.marked(u, on); tell('UB.mark', u, on)
    def marked(s, u, on): (s.marks.add if on else s.marks.discard)(u); s.sync()
    def find(s): k = s.kr(); k.key('Control_L', 'f') if k else s.fb.start(s.v())
    def safe(s):
        u = s.v().page().at()
        if u.toString().startswith(ORIGIN) or u.scheme() not in ('http', 'https'): return s.a.setFocus()
        if s.kr(): return Sheet(s, 'صفحة يعرضها كروم', 'محرّك كروم يعمل داخل هذه الصفحة، وهو من يتحقق من أمان الاتصال وينبهك إن كان فيه خلل.', no=None).exec()
        ok = u.scheme() == 'https'; Sheet(s, u.host(), 'الاتصال بهذا الموقع مشفّر، فلا يقرأ أحد في الطريق ما ترسله إليه.' if ok else 'الاتصال بهذا الموقع غير مشفّر. لا تكتب فيه كلمة مرور ولا رقم بطاقة.', no=None).exec()
    # Everything else, in one list
    def more(s):
        v = s.v(); u = v.page().at().toString(); own = u.startswith(ORIGIN) or not u.startswith('http'); z = ar(str(round(v.zoomFactor() * 100)))
        L = [('صفحة جديدة', lambda: s.tab()), ('بحث في الصفحة', s.find, not own), ('طباعة أو حفظ', s.print_, not own), ('نسخ الرابط', lambda: QGuiApplication.clipboard().setText(u), not own), ('افتحها بمحرّك كروم', lambda: s.turn(v, u), not own and not s.kr()), None,
             ('تكبير الصفحة', lambda: s.zoom(.1)), ('تصغير الصفحة', lambda: s.zoom(-.1)), (f'الحجم الأصلي، والآن {z}٪', lambda: s.zoom(0)), None,
             *[(('✓  ' if Browser.eng == k else '') + 'ابحث في ' + n, lambda k=k: s.engine(k)) for k, n in ENGS], None, ('مسح ملفات المواقع…', s.sweep)]
        s.mn = menu(s, L); s.mn.popup(s.mr.mapToGlobal(QPoint(0, s.mr.height() + 6)))
    def engine(s, k):
        Browser.keep(eng=k); v = s.v()
        if v.url().toString().startswith(ORIGIN + '/pc/start.html'): s.start(v)
        else: r = seen(v.url().toString()); r and v.load(QUrl(search(k, r[1], r[2])))
    def sweep(s):
        if Sheet(s, 'مسح ملفات المواقع', 'تخرج من حساباتك في كل المواقع، وتُمسح صورها المحفوظة. المفضلة تبقى.', ok='امسح').exec() == 1: web.cookieStore().deleteAllCookies(); web.clearHttpCache(); web.clearAllVisitedLinks()
    def closeEvent(s, e):
        super().closeEvent(e); Browser.me = None
        while s.k.count(): v = s.k.widget(0); s.k.removeWidget(v); s.end(v)
        s.deleteLater()
def browser(make=True): return Browser.me or (Browser() if make else None)

def download(d):
    d.setDownloadDirectory(str(DOWN)); d.accept(); Browser.downs.append(d); del Browser.downs[:-12]; b = Browser.me
    try: seen = b is not None and b.isVisible()
    except RuntimeError: seen = False
    if seen: b.down(d)
    if not seen or b.mini: say('بدأ التنزيل', d.downloadFileName())
    # A link that opened a blank page only to bring a file: the page has nothing to show, so it goes.
    def blank(p=d.page()):
        try:
            if b is not None and p is not None and not p.isLoading() and p.url().isEmpty() and b.t.count() > 1: i = next((i for i in range(b.k.count()) if isinstance(b.k.widget(i), QWebEngineView) and b.k.widget(i).page() is p), -1); i >= 0 and b.shut(i)
        except RuntimeError: pass
    QTimer.singleShot(1200, blank)
    told = []
    def end():
        if d.isFinished() and not told and d.state() != QWebEngineDownloadRequest.DownloadState.DownloadCancelled: told.append(1); ok = d.state() == QWebEngineDownloadRequest.DownloadState.DownloadCompleted; ok and Pkg.src.update({str(DOWN / d.downloadFileName()): d.url().host()}); say('اكتمل التنزيل' if ok else 'لم يكتمل التنزيل', d.downloadFileName())
    d.isFinishedChanged.connect(end)

SHIM = '''if(location.origin==='%s'&&window===top){const T='%s',C=(f,a)=>{const x=new XMLHttpRequest;x.open('POST','/api',false);x.setRequestHeader('X-Ufast',T);x.send(JSON.stringify({f,a}));return x.status===200?JSON.parse(x.responseText):null};
window.UfastApp={pc:1,game(){},voice(){},sys(){}};for(const f of['open','search','tabs','theme','engine','unmark','clearWeb','playing','ring','store','storeHas','storeMore','phoneApps','exit','restart','save'])UfastApp[f]=(...a)=>C(f,a);
UfastApp.ask=async(f,a)=>{const r=await fetch('/ask',{method:'POST',headers:{'X-Ufast':T},body:JSON.stringify({f,a})});return r.ok?r.json():null};UfastApp.stream=(f,a)=>fetch('/ask',{method:'POST',headers:{'X-Ufast':T},body:JSON.stringify({f,a})});UfastApp.ear=(b,who)=>fetch('/ear?who='+who,{method:'POST',headers:{'X-Ufast':T},body:b}).then(r=>r.ok?r.json():{err:'رُفض الطلب'});UfastApp.brain=(a,signal)=>fetch('/brain',{method:'POST',headers:{'X-Ufast':T},body:JSON.stringify(a),signal});UfastApp.say=(t,s)=>fetch('/say',{method:'POST',headers:{'X-Ufast':T},body:JSON.stringify({t,s})}).then(r=>r.ok?r.blob():null);UfastApp.film=(n,b)=>fetch('/film?n='+n,{method:'POST',headers:{'X-Ufast':T},body:b}).then(r=>r.ok);UfastApp.linkUp=(id,f)=>fetch('/link?id='+encodeURIComponent(id)+'&n='+encodeURIComponent(f.name||'file'),{method:'POST',headers:{'X-Ufast':T},body:f}).then(r=>r.ok?r.json():false);UfastApp.put=(blob,name,save)=>fetch('/put?n='+encodeURIComponent(name||'file')+(save?'&s=1':''),{method:'POST',headers:{'X-Ufast':T},body:blob}).then(r=>r.ok?r.json():null);
const sn=()=>{const m=document.querySelector('#boot img');if(!m&&document.readyState!=='complete')return requestAnimationFrame(sn);const D=document.documentElement,F=(f,t)=>document.fonts.load(f,t);D.classList.add('wait');Promise.race([Promise.all([m?m.decode():0,F('600 46px "Reem Kufi"','ufast'),F('21px "Amiri Quran"','بسم الله')]).catch(()=>{}),new Promise(r=>setTimeout(r,2500))]).then(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{UfastApp.ask('seen');setTimeout(()=>D.classList.remove('wait'),350)})))};sn()}''' % (ORIGIN, TOKEN)

def control():
    # Keys pressed in the window manager reach the desktop here.
    p = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / 'ufast.sock'; p.unlink(missing_ok=True); k = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); k.bind(str(p)); os.chmod(p, 0o600)
    was = [0.]
    # The Windows key opens the start menu when it is let go, unless it was held for a shortcut.
    def alone():
        t = time.time()
        while time.time() - t < 4:
            try:
                with wm.lk: K = wm.d.query_keymap()
            except Exception: break
            down = {i * 8 + b for i in range(32) for b in range(8) if K[i] >> b & 1}
            if not down & {133, 134}: break
            if down - {133, 134}: return
            time.sleep(.02)
        else: return
        time.sleep(.03)
        if time.time() - was[0] > .4: tell('PC.key', 'start')
    def act(m):
        if m == 'start': return threading.Thread(target=alone, daemon=True).start()
        was[0] = time.time()
        if m in ('lock', 'desk', 'files', 'term', 'tab', 'tab-', 'rec', 'split', 'miro', 'clip', 'left', 'right', 'up', 'down', 'emoji'): tell('PC.key', m)
        elif m == 'lang': Keys.flip(); tell('PC.tick'); L = Prefs.v['kb'].split(','); Osd.tell('globe', None, {'us': 'English', 'ara': 'العربية', 'fr': 'Français', 'pk': 'اردو', 'bd': 'বাংলা', 'tr': 'Türkçe', 'ir': 'فارسی', 'in': 'हिन्दी', 'uz': 'Oʻzbekcha', 'kz': 'Қазақша', 'az': 'Azərbaycanca', 'ru': 'Русский', 'al': 'Shqip', 'ba': 'Bosanski', 'es': 'Español', 'de': 'Deutsch', 'pt': 'Português', 'af': 'پښتو'}.get(L[Keys.get() % len(L)], ''))
        elif m in ('vol+', 'vol-', 'mute'):
            run('wpctl', *(['set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle'] if m == 'mute' else ['set-volume', '-l', '1', '@DEFAULT_AUDIO_SINK@', '5%' + m[-1]])); tell('PC.tick'); v = re.search(r'([\d.]+)(.*MUTED)?', run('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@').stdout)
            if v: Osd.tell('mute' if v[2] else 'vol', 0 if v[2] else round(float(v[1]) * 100))
        elif m in ('sun+', 'sun-'):
            v = Machine.state().get('bright')
            if v is not None: v = max(5, min(100, v + (10 if m[-1] == '+' else -10))); Machine.bright(v); tell('PC.tick'); Osd.tell('sun', v)
        elif m == 'shot':
            n = f'لقطة {time.strftime("%Y-%m-%d %H-%M-%S")}.png'; ui(lambda n=n: (QGuiApplication.primaryScreen().grabWindow(0).save(str(HOME / 'الصور' / n)), say('حُفظت صورة الشاشة', 'في مجلد الصور')))
        elif m == 'web': ui(lambda: browser().tab())
    while True:
        try: act(k.recv(200).decode())
        except Exception as e: print('key', repr(e), file=sys.stderr)

if __name__ == '__main__':
    # One mistake in one place must not take the whole desktop with it: it is written down, and everything else goes on.
    def slip(t, v, b): import traceback; traceback.print_exception(t, v, b); care.note('a mistake inside the desktop: ' + repr(v)[:200] + ' ' + ' < '.join(f'{x.name}:{x.lineno}' for x in traceback.extract_tb(b)[-3:]), False)
    sys.excepthook = slip
    signal.signal(signal.SIGINT, signal.SIG_DFL); os.environ.setdefault('QTWEBENGINE_CHROMIUM_FLAGS', '--autoplay-policy=no-user-gesture-required --enable-features=ParallelDownloading:request_count/6/min_slice_size/1048576 --renderer-process-limit=' + ('4 --js-flags=--max-semi-space-size=4' if mon.mem().get('MemTotal', 0) < 6.5e9 else '8'))
    if LITE: os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] += ' --disable-gpu'; os.environ['QT_QUICK_BACKEND'] = 'software'
    else: os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] += ' --enable-gpu-rasterization'   # smoother scrolling; cards on the engine's own list of bad ones still draw by the processor
    QLoggingCategory.setFilterRules('js=false')   # every page's console notes went into the log on the stick
    ThreadingHTTPServer.daemon_threads = True; ThreadingHTTPServer.handle_error = lambda *a: None; srv = ThreadingHTTPServer(('127.0.0.1', PORT), Web); threading.Thread(target=srv.serve_forever, daemon=True).start()
    app.setQuitOnLastWindowClosed(False); app.setApplicationName('ufast'); QLocale.setDefault(LOCALE); app.setLayoutDirection(Qt.LayoutDirection.RightToLeft); app.setStyle('Fusion'); QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    for n in ('qtbase', 'qt'): tr = QTranslator(app); tr.load(f'{n}_ar', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) and app.installTranslator(tr)
    for f in (HERE / 'fonts').glob('*.ttf'): QFontDatabase.addApplicationFont(str(f))
    app.setFont(QFont('Readex Pro', 11)); bus.do.connect(lambda f: f())
    # After an update the desktop's stored copies of its own files are old: they go before the page opens.
    try:
        v = open('/opt/ufast/version').read().strip()
        if load('ran.json', '') != v: shutil.rmtree(HOME / '.cache/ufast/desk', ignore_errors=True); store('ran.json', v)
        if load('sweep.json', 0): [shutil.rmtree(HOME / '.cache/ufast' / d, ignore_errors=True) for d in ('desk', 'web')]; store('sweep.json', 0)
    except OSError: pass
    def prof(n):
        # From a stick, the pages' stored copies stay in memory: written to the stick they kept it busy while browsing, and everything else waited.
        mem = n == 'desk' or LIVE; big = os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE') > 6.5e9
        p = QWebEngineProfile(n, app); p.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache if mem else QWebEngineProfile.HttpCacheType.DiskHttpCache); p.setHttpCacheMaximumSize((12 if n == 'desk' else (128 if big else 48) if LIVE else 200) << 20); p.setPersistentStoragePath(str(DATA / n)); p.setCachePath(str(HOME / '.cache/ufast' / n)); p.setHttpAcceptLanguage('ar,en;q=0.7'); s = p.settings(); A = QWebEngineSettings.WebAttribute
        for a in (A.FullScreenSupportEnabled, A.PdfViewerEnabled, A.ScreenCaptureEnabled, A.PluginsEnabled): s.setAttribute(a, True)
        s.setAttribute(A.ErrorPageEnabled, False); Look.pages.append(s)
        s.setFontFamily(QWebEngineSettings.FontFamily.StandardFont, 'Noto Sans Arabic'); return p
    home = prof('desk'); home.settings().setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False); home.settings().setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, not LITE)
    sc = QWebEngineScript(); sc.setSourceCode(SHIM); sc.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation); sc.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld); sc.setRunsOnSubFrames(False); home.scripts().insert(sc)
    # Pages wear thin ufast scroll bars instead of the engine's.
    sb = QWebEngineScript(); sb.setSourceCode('''(()=>{const c=new CSSStyleSheet;c.replaceSync('::-webkit-scrollbar{width:13px;height:13px;background:transparent}::-webkit-scrollbar-thumb{background:#7f97a08c;border:4px solid transparent;border-radius:9px;background-clip:padding-box;min-height:44px}::-webkit-scrollbar-thumb:hover{background-color:#7f97a0d9}::-webkit-scrollbar-corner,::-webkit-scrollbar-track{background:transparent}');const f=()=>{document.adoptedStyleSheets.includes(c)||document.adoptedStyleSheets.push(c)};f();addEventListener('load',f)})()'''); sb.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation); sb.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld); sb.setRunsOnSubFrames(True)
    web = prof('web'); web.scripts().insert(sb); web.setHttpUserAgent(f'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{qWebEngineChromiumVersion().split(".")[0]}.0.0.0 Safari/537.36'); web.settings().setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, True); web.settings().setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, not LITE); web.downloadRequested.connect(download); home.downloadRequested.connect(download)
    web.setPersistentPermissionsPolicy(QWebEngineProfile.PersistentPermissionsPolicy.StoreOnDisk); web.setNotificationPresenter(lambda n: (say(n.title(), n.message()), n.show()))
    try: BASE = set(open('/usr/lib/ufast/base-apps').read().split())
    except OSError: BASE = set()
    Apps.start(); threading.Thread(target=Machine.usb, daemon=True).start(); wm = Wm(); desk = Desk(); wm.start(); pb = threading.Timer(12, Phone.boot); pb.daemon = True; pb.start(); Gpu.ready()
    # The security centre's engine: run the tools, choose files, receive uploads.
    film.init(tell=tell, DATA=DATA, DOWN=DOWN, Ear=Ear, safe=Files.safe)
    keep.init(tell=tell, run=run, LIVE=LIVE); threading.Thread(target=keep.Keep.watch, daemon=True).start()
    kit.init(tell=tell, DATA=DATA, card=lambda: Gpu.now().startswith('on '))
    sec.init(tell=tell, ui=ui, run=run, DOWN=DOWN, DATA=DATA, HOME=HOME, LIVE=LIVE, Machine=Machine, Net=Net, Pick=Pick, host=lambda: type('H', (), {'fr': desk})())
    ASK['sec'] = sec.start; ASK['secstop'] = sec.stop; ASK['pick'] = sec.pick
    # Pages that were playing when the sound service was renewed go on from where they were.
    def heard(do):
        js = "document.querySelectorAll('video,audio').forEach(m=>{if(!m.paused&&!m.ended){m.ufs=m.currentTime||.01}})" if do == 'hold' else "(()=>{let bad=0;document.querySelectorAll('video,audio').forEach(m=>{if(!m.ufs)return;const t=m.ufs;m.ufs=0;if(!m.error){m.play().catch(()=>0);return}if(/^(blob|mediastream):/.test(m.currentSrc||m.src)){bad=t;return}m.load();m.currentTime=t;m.play().catch(()=>0)});if(bad){if(/(^|\\.)youtube\\.com$/.test(location.hostname)&&location.pathname==='/watch'){const u=new URL(location.href);u.searchParams.set('t',Math.floor(bad)+'s');location.replace(u)}else location.reload()}})()"
        ui(lambda: Quiet.pages(js))
    care.begin(tell, heard); mon.Warm.begin(); mon.Thin.begin(); Doze.begin()
    threading.Thread(target=Prefs.apply, daemon=True).start(); threading.Thread(target=control, daemon=True).start()
    # The screen is locked before the computer sleeps, so it wakes up to the lock.
    try:
        from PyQt6.QtDBus import QDBusConnection
        class Nap(QObject):
            @pyqtSlot(bool)
            def go(s, on): on and tell('PC.key', 'lock')
        nap = Nap(); QDBusConnection.systemBus().connect('org.freedesktop.login1', '/org/freedesktop/login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep', nap.go)
    except Exception as e: print('sleep', repr(e), file=sys.stderr)
    # Told to stop, at a shutdown for example: close in good order, so that a setting changed a moment ago is written first.
    # exit, not quit: quit asks every window first, and the desktop always says no.
    import socket
    from PyQt6.QtCore import QSocketNotifier
    wa, wb = socket.socketpair(); wa.setblocking(False); wb.setblocking(False); signal.set_wakeup_fd(wb.fileno(), warn_on_full_buffer=False); signal.signal(signal.SIGTERM, lambda *_: app.exit(0))
    wn = QSocketNotifier(wa.fileno(), QSocketNotifier.Type.Read); wn.activated.connect(lambda *_: wa.recv(64))
    # The stick's start-up file was just brought up to date (see bootfix): said once.
    def fixed():
        for _ in range(40):
            time.sleep(6)
            if os.path.exists('/run/ufast/bootfixed'): return ui(lambda: say('اكتمل إصلاح الإقلاع', 'من المرة القادمة اختر «تشغيل ufast» كالمعتاد، ولو كان في جهازك قرص تالف.'))
    if os.path.exists('/run/ufast/live') and not os.path.exists('/run/ufast/bootfix-1'): threading.Thread(target=fixed, daemon=True).start()
    # ufast's own files are read once into memory after the start, at the lowest priority, so that no program waits for a slow stick the first time.
    def near():
        time.sleep(14)
        try: os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)
        except OSError: pass
        run('ionice', '-c3', '-p', str(threading.get_native_id()))
        for d in (SITE, HERE):
            for q, _, F in os.walk(d):
                for n in F:
                    try:
                        with open(os.path.join(q, n), 'rb', 0) as f:
                            while f.read(1 << 18): time.sleep(.002)
                    except OSError: pass
    threading.Thread(target=near, daemon=True).start()
    # What is copied in any program is remembered by «سجل النسخ», unless the program marks it as a password. Asked for from beside the desktop:
    # a program that does not answer must not hold the desktop up.
    clip = threading.Event()
    def clips():
        last = None
        while clip.wait():
            time.sleep(.15); clip.clear(); k = run('xclip', '-o', '-selection', 'clipboard', '-t', 'TARGETS', t=3).stdout
            if 'passwordManagerHint' in k or not re.search(r'UTF8_STRING|text/plain', k): continue
            x = run('xclip', '-o', '-selection', 'clipboard', t=3).stdout
            if x and x != last and len(x) <= 60000: last = x; tell('CLIP.add', x)
    threading.Thread(target=clips, daemon=True).start(); app.clipboard().dataChanged.connect(clip.set)
    t = QTimer(); t.start(15000); t.timeout.connect(lambda: tell('PC.tick')); sys.exit(app.exec())
