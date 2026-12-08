#!/usr/bin/env python3
"""Video wallpaper for Linux Mint Cinnamon (X11 session).

libmpv draws a muted video into an off-screen X11 window. A Cinnamon
extension clones that window into the wallpaper layer, under the icons.
"""

import ast
import ctypes
import json
import os
import select
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

TITLE = 'llivewallpaper'
UUID = 'llivewallpaper@llivewallpaper'

MESSAGES = {
    'en': {
        'app_name': 'LLiveWallpaper',
        'comment': 'Muted video wallpaper for Linux Mint Cinnamon',
        'heading': 'Video on the desktop',
        'note': 'The video is muted. Icons, panels, and windows stay on top.',
        'none': 'No video selected',
        'stopped': 'Stopped: {path}',
        'choose': 'Choose video…',
        'replace': 'Replace video…',
        'remove': 'Remove video',
        'autostart': 'Start when I log in',
        'language': 'Language',
        'need_extension': 'The Cinnamon extension is not enabled. Run the installer.',
        'chooser_title': 'Choose a video',
        'cancel': 'Cancel',
        'set': 'Set',
        'videos': 'Video',
        'failed': 'Something went wrong',
        'play_failed': 'Could not set the video',
        'stop_failed': 'Could not remove the video',
        'file_missing': 'File not found: {path}',
        'player_down': 'Could not start libmpv',
        'player_empty': 'mpv_create returned an empty context',
        'player_idle': 'Player is not running',
        'player_command': 'mpv command failed',
        'unknown_command': 'Unknown command: {command}',
        'daemon_silent': 'The daemon did not answer. Log: {path}',
        'empty_reply': 'Empty reply from the daemon',
        'no_display': 'No DISPLAY. An X11 session is required.',
        'not_cinnamon': 'This build is for Cinnamon on X11.',
        'installed': 'Installed. Menu item “{name}”, command llivewallpaper',
        'extension_line': 'Cinnamon extension: {uuid}',
        'need_path': 'A path to a video is required',
    },
    'ru': {
        'app_name': 'LLiveWallpaper',
        'comment': 'Видео на фоне рабочего стола Cinnamon, без звука',
        'heading': 'Видео на рабочем столе',
        'note': 'Звук ролика выключен. Иконки, панель и окна остаются сверху.',
        'none': 'Видео не выбрано',
        'stopped': 'Остановлено: {path}',
        'choose': 'Выбрать видео…',
        'replace': 'Заменить видео…',
        'remove': 'Убрать видео',
        'autostart': 'Запускать при входе в систему',
        'language': 'Язык',
        'need_extension': 'Расширение Cinnamon не включено. Запустите установку.',
        'chooser_title': 'Выберите видео',
        'cancel': 'Отмена',
        'set': 'Поставить',
        'videos': 'Видео',
        'failed': 'Не получилось',
        'play_failed': 'Не удалось поставить видео',
        'stop_failed': 'Не удалось убрать видео',
        'file_missing': 'Файл не найден: {path}',
        'player_down': 'Не удалось запустить libmpv',
        'player_empty': 'mpv_create вернул пустой контекст',
        'player_idle': 'Проигрыватель не запущен',
        'player_command': 'Команда mpv не выполнена',
        'unknown_command': 'Неизвестная команда: {command}',
        'daemon_silent': 'Демон не ответил. Журнал: {path}',
        'empty_reply': 'Пустой ответ демона',
        'no_display': 'Нет DISPLAY. Нужна графическая сессия X11.',
        'not_cinnamon': 'Эта сборка рассчитана на Cinnamon в сессии X11.',
        'installed': 'Установлено. Пункт меню «{name}», команда llivewallpaper',
        'extension_line': 'Расширение Cinnamon: {uuid}',
        'need_path': 'Нужен путь к видео',
    },
}

HOME = Path.home()
CONFIG_DIR = HOME / '.config' / 'llivewallpaper'
CONFIG_PATH = CONFIG_DIR / 'config.json'
RUNTIME_DIR = Path(os.environ.get('XDG_RUNTIME_DIR', f'/tmp/llivewallpaper-{os.getuid()}'))
SOCK_PATH = RUNTIME_DIR / 'llivewallpaper.sock'
LOG_PATH = HOME / '.cache' / 'llivewallpaper' / 'daemon.log'
AUTOSTART_PATH = HOME / '.config' / 'autostart' / 'llivewallpaper.desktop'
DESKTOP_PATH = HOME / '.local' / 'share' / 'applications' / 'llivewallpaper.desktop'
INSTALL_DIR = HOME / '.local' / 'share' / 'llivewallpaper'
EXTENSION_DIR = HOME / '.local' / 'share' / 'cinnamon' / 'extensions' / UUID
SOURCE_DIR = Path(__file__).resolve().parent


def log(message):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y-%m-%d %H:%M:%S')
    line = f'{stamp} {message}\n'
    with LOG_PATH.open('a', encoding='utf-8') as handle:
        handle.write(line)
    if sys.stderr.isatty():
        print(line, end='', file=sys.stderr)


def load_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        data = {}
    data.setdefault('video', '')
    data.setdefault('enabled', False)
    data.setdefault('autostart', False)
    data.setdefault('language', 'en')
    return data


def language():
    lang = load_config().get('language', 'en')
    return lang if lang in MESSAGES else 'en'


def tr(key, **kwargs):
    text = MESSAGES[language()].get(key) or MESSAGES['en'][key]
    return text.format(**kwargs) if kwargs else text


def save_config(data):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def desktop_entry(exec_args, hidden=False):
    hidden_line = 'Hidden=true\n' if hidden else ''
    script = INSTALL_DIR / 'llivewallpaper.py'
    if not script.exists():
        script = SOURCE_DIR / 'llivewallpaper.py'
    return (
        '[Desktop Entry]\n'
        'Type=Application\n'
        f'Name={tr("app_name")}\n'
        f'Comment={tr("comment")}\n'
        f'Exec=python3 {script} {exec_args}\n'
        'Icon=preferences-desktop-wallpaper\n'
        'Terminal=false\n'
        'Categories=Settings;DesktopSettings;\n'
        'StartupNotify=false\n'
        f'{hidden_line}'
    )


def write_autostart(enabled):
    AUTOSTART_PATH.parent.mkdir(parents=True, exist_ok=True)
    if enabled:
        AUTOSTART_PATH.write_text(desktop_entry('daemon'), encoding='utf-8')
    elif AUTOSTART_PATH.exists():
        AUTOSTART_PATH.unlink()


def enabled_extensions():
    raw = subprocess.check_output(
        ['gsettings', 'get', 'org.cinnamon', 'enabled-extensions'],
        text=True,
    ).strip()
    if raw in ('@as []', '[]'):
        return []
    return list(ast.literal_eval(raw))


def extension_loaded():
    try:
        return UUID in enabled_extensions()
    except (OSError, subprocess.CalledProcessError, SyntaxError, ValueError):
        return False


class Mpv:
    def __init__(self):
        self.lib = ctypes.CDLL('libmpv.so.2')
        self.lib.mpv_create.restype = ctypes.c_void_p
        self.lib.mpv_set_option_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        self.lib.mpv_set_option_string.restype = ctypes.c_int
        self.lib.mpv_initialize.argtypes = [ctypes.c_void_p]
        self.lib.mpv_initialize.restype = ctypes.c_int
        self.lib.mpv_command.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
        self.lib.mpv_command.restype = ctypes.c_int
        self.lib.mpv_terminate_destroy.argtypes = [ctypes.c_void_p]
        self.lib.mpv_wait_event.argtypes = [ctypes.c_void_p, ctypes.c_double]
        self.lib.mpv_wait_event.restype = ctypes.c_void_p
        self.lib.mpv_get_property_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.lib.mpv_get_property_string.restype = ctypes.c_void_p
        self.lib.mpv_free.argtypes = [ctypes.c_void_p]
        self.lib.mpv_error_string.argtypes = [ctypes.c_int]
        self.lib.mpv_error_string.restype = ctypes.c_char_p
        self.ctx = None
        self.path = ''

    def error(self, code):
        if code >= 0:
            return ''
        text = self.lib.mpv_error_string(code)
        return text.decode() if text else str(code)

    def _set(self, ctx, key, value):
        code = self.lib.mpv_set_option_string(ctx, key.encode(), str(value).encode())
        if code < 0:
            raise RuntimeError(f'{key}={value}: {self.error(code)}')

    def start(self, wid, path):
        self.stop()
        last_error = tr('player_down')
        for vo in ('gpu', 'x11'):
            ctx = self.lib.mpv_create()
            if not ctx:
                raise RuntimeError(tr('player_empty'))
            try:
                self._set(ctx, 'wid', str(int(wid)))
                self._set(ctx, 'vo', vo)
                self._set(ctx, 'hwdec', 'auto-safe')
                self._set(ctx, 'audio', 'no')
                self._set(ctx, 'mute', 'yes')
                self._set(ctx, 'loop-file', 'inf')
                self._set(ctx, 'panscan', '1.0')
                self._set(ctx, 'keepaspect', 'yes')
                self._set(ctx, 'osc', 'no')
                self._set(ctx, 'osd-level', '0')
                self._set(ctx, 'input-default-bindings', 'no')
                self._set(ctx, 'input-vo-keyboard', 'no')
                self._set(ctx, 'cursor-autohide', 'no')
                self._set(ctx, 'border', 'no')
                self._set(ctx, 'title', TITLE)
                self._set(ctx, 'keep-open', 'yes')
                self._set(ctx, 'idle', 'yes')
                self._set(ctx, 'terminal', 'no')
                self._set(ctx, 'force-window', 'no')
                self._set(ctx, 'ontop', 'no')
                self._set(ctx, 'fullscreen', 'no')
                code = self.lib.mpv_initialize(ctx)
                if code < 0:
                    last_error = f'vo={vo}: {self.error(code)}'
                    self.lib.mpv_terminate_destroy(ctx)
                    continue
                self.ctx = ctx
                self.load(path)
                log(f'playing via vo={vo}: {path}')
                return
            except Exception:
                self.lib.mpv_terminate_destroy(ctx)
                self.ctx = None
                raise
        raise RuntimeError(last_error)

    def command(self, args):
        if not self.ctx:
            raise RuntimeError(tr('player_idle'))
        packed = (ctypes.c_char_p * (len(args) + 1))()
        for index, arg in enumerate(args):
            packed[index] = arg.encode()
        packed[len(args)] = None
        code = self.lib.mpv_command(self.ctx, packed)
        if code < 0:
            raise RuntimeError(self.error(code) or tr('player_command'))

    def load(self, path):
        self.command(['loadfile', path, 'replace'])
        self.path = path

    def prop(self, name):
        if not self.ctx:
            return ''
        pointer = self.lib.mpv_get_property_string(self.ctx, name.encode())
        if not pointer:
            return ''
        try:
            return ctypes.cast(pointer, ctypes.c_char_p).value.decode()
        finally:
            self.lib.mpv_free(pointer)

    def pump(self):
        if self.ctx:
            self.lib.mpv_wait_event(self.ctx, 0)

    def stop(self):
        ctx = self.ctx
        self.ctx = None
        self.path = ''
        if ctx:
            self.lib.mpv_terminate_destroy(ctx)


class WallpaperWindow:
    """Off-screen X11 window. Clicks pass through it if it ever lands on screen."""

    def __init__(self):
        from Xlib import X, Xatom, Xutil, display
        from Xlib.ext import shape

        self.X = X
        self.Xatom = Xatom
        self.Xutil = Xutil
        self.shape = shape
        self.display = display.Display()
        self.screen = self.display.screen()
        self.root = self.screen.root
        self.window = None
        self.size = (0, 0)

    def monitors(self):
        info = self.root.xrandr_get_monitors(is_active=True)
        found = []
        for monitor in info.monitors:
            if monitor.width_in_pixels < 2 or monitor.height_in_pixels < 2:
                continue
            found.append((monitor.x, monitor.y, monitor.width_in_pixels, monitor.height_in_pixels))
        if not found:
            found.append((0, 0, self.screen.width_in_pixels, self.screen.height_in_pixels))
        return found

    def open(self):
        if self.window is not None:
            return self.window.id
        monitors = self.monitors()
        width = max(item[2] for item in monitors)
        height = max(item[3] for item in monitors)
        self.size = (width, height)
        # Below every monitor, so nothing covers the frame and the frame
        # covers nothing. A covered frame leaves black rectangles on the
        # other monitor, and an always-on-top frame makes Cinnamon minimize windows.
        origin_y = self.screen.height_in_pixels
        self.window = self.root.create_window(
            0, origin_y, width, height, 0,
            self.screen.root_depth,
            self.X.InputOutput,
            self.X.CopyFromParent,
            background_pixel=self.screen.black_pixel,
            override_redirect=1,
            event_mask=self.X.StructureNotifyMask,
        )
        self.window.set_wm_normal_hints(
            flags=self.Xutil.PPosition | self.Xutil.PSize | self.Xutil.PMinSize | self.Xutil.PMaxSize,
            x=0, y=origin_y,
            width=width, height=height,
            min_width=width, min_height=height,
            max_width=width, max_height=height,
        )
        self.claim()
        self.window.map()
        self.display.flush()
        self._wait_mapped()
        self.claim()
        log(f'window {self.window.id} {width}x{height}')
        return self.window.id

    def claim(self):
        if self.window is None:
            return
        display = self.display
        window = self.window
        window.set_wm_name(TITLE)
        window.set_wm_class(TITLE, TITLE)
        window.set_wm_hints(
            flags=self.Xutil.InputHint | self.Xutil.StateHint,
            input=0,
            initial_state=self.Xutil.NormalState,
        )
        utf8 = display.intern_atom('UTF8_STRING')
        window.change_property(display.intern_atom('_NET_WM_NAME'), utf8, 8, TITLE.encode())
        window.change_attributes(override_redirect=1)
        # Empty input shape in case the window is ever placed on screen.
        window.shape_rectangles(self.shape.SO.Set, self.shape.SK.Input, 0, 0, 0, [])
        display.flush()

    def _wait_mapped(self):
        deadline = time.time() + 2
        while time.time() < deadline:
            if self.display.pending_events():
                event = self.display.next_event()
                if event.type == self.X.MapNotify:
                    return
            else:
                time.sleep(0.02)
        self.display.flush()

    def pump(self):
        while self.display.pending_events():
            self.display.next_event()

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.display.flush()
            self.window = None
        self.size = (0, 0)


class Daemon:
    def __init__(self):
        self.player = Mpv()
        self.surface = WallpaperWindow()
        self.running = True
        self.video = ''
        self.last_claim = 0.0

    def status(self):
        position = self.player.prop('time-pos') if self.player.ctx else ''
        return {
            'ok': True,
            'playing': bool(self.player.ctx and self.video),
            'video': self.video,
            'position': position,
            'window': self.surface.window.id if self.surface.window is not None else 0,
        }

    def play(self, path):
        video = Path(path).expanduser().resolve()
        if not video.is_file():
            raise RuntimeError(tr('file_missing', path=video))
        wid = self.surface.open()
        try:
            if self.player.ctx:
                self.player.load(str(video))
            else:
                self.player.start(wid, str(video))
        except Exception:
            if not self.player.ctx:
                self.surface.close()
            raise
        self.video = str(video)
        self.surface.claim()
        config = load_config()
        config['video'] = self.video
        config['enabled'] = True
        save_config(config)
        return self.status()

    def stop(self):
        self.player.stop()
        self.surface.close()
        self.video = ''
        config = load_config()
        config['enabled'] = False
        save_config(config)
        return self.status()

    def handle(self, payload):
        try:
            message = json.loads(payload.decode())
            command = message.get('cmd')
            if command == 'play':
                return self.play(message.get('path', ''))
            if command == 'stop':
                return self.stop()
            if command == 'status':
                return self.status()
            if command == 'quit':
                self.running = False
                return {'ok': True}
            return {'ok': False, 'error': tr('unknown_command', command=command)}
        except Exception as error:
            log(f'command error: {error}')
            return {'ok': False, 'error': str(error)}

    def serve(self):
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        if SOCK_PATH.exists():
            try:
                SOCK_PATH.unlink()
            except OSError:
                pass
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(SOCK_PATH))
        os.chmod(SOCK_PATH, 0o600)
        server.listen(4)
        server.setblocking(False)
        clients = {}
        log('daemon started')

        config = load_config()
        if config.get('enabled') and config.get('video'):
            try:
                self.play(config['video'])
            except Exception as error:
                log(f'autostart failed: {error}')

        while self.running:
            try:
                readable, _, _ = select.select([server, *clients], [], [], 0.2)
            except InterruptedError:
                continue
            for item in readable:
                if item is server:
                    connection, _ = server.accept()
                    connection.setblocking(False)
                    clients[connection] = b''
                    continue
                try:
                    chunk = item.recv(65536)
                except BlockingIOError:
                    continue
                except OSError:
                    chunk = b''
                if not chunk:
                    item.close()
                    clients.pop(item, None)
                    continue
                clients[item] += chunk
                while b'\n' in clients[item]:
                    line, clients[item] = clients[item].split(b'\n', 1)
                    reply = self.handle(line)
                    try:
                        item.sendall((json.dumps(reply, ensure_ascii=False) + '\n').encode())
                    except OSError:
                        pass
            self.player.pump()
            self.surface.pump()
            now = time.time()
            if self.surface.window is not None and now - self.last_claim > 2:
                self.surface.claim()
                self.last_claim = now

        try:
            self.player.stop()
            self.surface.close()
        finally:
            server.close()
            if SOCK_PATH.exists():
                try:
                    SOCK_PATH.unlink()
                except OSError:
                    pass
            log('daemon stopped')


def socket_alive():
    if not SOCK_PATH.exists():
        return False
    try:
        request({'cmd': 'status'})
        return True
    except (OSError, ValueError, RuntimeError):
        return False


def spawn_daemon():
    script = Path(__file__).resolve()
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log_handle = LOG_PATH.open('a', encoding='utf-8')
    subprocess.Popen(
        [sys.executable, str(script), 'daemon'],
        stdout=log_handle,
        stderr=log_handle,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.time() + 4
    while time.time() < deadline:
        if socket_alive():
            return
        time.sleep(0.1)
    raise RuntimeError(tr('daemon_silent', path=LOG_PATH))


def request(message, autostart=False):
    if autostart and not socket_alive():
        spawn_daemon()
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(5)
    connection.connect(str(SOCK_PATH))
    connection.sendall((json.dumps(message) + '\n').encode())
    buffer = b''
    while b'\n' not in buffer:
        chunk = connection.recv(65536)
        if not chunk:
            break
        buffer += chunk
    connection.close()
    if not buffer:
        raise RuntimeError(tr('empty_reply'))
    return json.loads(buffer.decode())


def ensure_session():
    if not os.environ.get('DISPLAY'):
        raise SystemExit(tr('no_display'))
    if os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland' and os.environ.get('XDG_CURRENT_DESKTOP', '') != 'X-Cinnamon':
        raise SystemExit(tr('not_cinnamon'))


def install():
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)
    target_script = INSTALL_DIR / 'llivewallpaper.py'
    source_script = SOURCE_DIR / 'llivewallpaper.py'
    target_script.write_text(source_script.read_text(encoding='utf-8'), encoding='utf-8')
    target_script.chmod(0o755)
    extension_source = SOURCE_DIR / 'extension'
    installed_ext = INSTALL_DIR / 'extension'
    installed_ext.mkdir(parents=True, exist_ok=True)
    EXTENSION_DIR.mkdir(parents=True, exist_ok=True)
    for name in ('extension.js', 'metadata.json'):
        text = (extension_source / name).read_text(encoding='utf-8')
        (installed_ext / name).write_text(text, encoding='utf-8')
        (EXTENSION_DIR / name).write_text(text, encoding='utf-8')

    DESKTOP_PATH.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_PATH.write_text(desktop_entry('gui'), encoding='utf-8')
    local_bin = HOME / '.local' / 'bin'
    local_bin.mkdir(parents=True, exist_ok=True)
    link = local_bin / 'llivewallpaper'
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(target_script)

    current = enabled_extensions()
    if UUID not in current:
        current.append(UUID)
        subprocess.check_call([
            'gsettings', 'set', 'org.cinnamon', 'enabled-extensions',
            str(current),
        ])
        time.sleep(0.6)
    subprocess.run([
        'gdbus', 'call', '--session', '--dest', 'org.Cinnamon',
        '--object-path', '/org/Cinnamon', '--method', 'org.Cinnamon.Eval',
        "const Extension = imports.ui.extension; "
        f"Extension.reloadExtension('{UUID}', Extension.Type.EXTENSION); 'ok'",
    ], check=False)
    if shutil_which('update-desktop-database'):
        subprocess.run(['update-desktop-database', str(DESKTOP_PATH.parent)], check=False)
    print(tr('installed', name=tr('app_name')))
    print(tr('extension_line', uuid=UUID))


def shutil_which(name):
    from shutil import which
    return which(name)


def run_gui():
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import GLib, Gtk, Pango

    class Window(Gtk.Window):
        def __init__(self):
            super().__init__(title=tr('app_name'))
            self.set_default_size(480, 280)
            self.set_border_width(18)
            self.set_position(Gtk.WindowPosition.CENTER)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.add(box)

            self.heading = Gtk.Label(xalign=0)
            box.pack_start(self.heading, False, False, 0)

            self.path_label = Gtk.Label(xalign=0)
            self.path_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            self.path_label.set_max_width_chars(52)
            self.path_label.set_line_wrap(True)
            box.pack_start(self.path_label, False, False, 0)

            self.note = Gtk.Label(xalign=0)
            self.note.set_line_wrap(True)
            box.pack_start(self.note, False, False, 0)

            buttons = Gtk.Box(spacing=8)
            self.choose_button = Gtk.Button()
            self.choose_button.connect('clicked', self.on_choose)
            self.stop_button = Gtk.Button()
            self.stop_button.connect('clicked', self.on_stop)
            buttons.pack_start(self.choose_button, True, True, 0)
            buttons.pack_start(self.stop_button, True, True, 0)
            box.pack_start(buttons, False, False, 0)

            config = load_config()
            self.autostart = Gtk.CheckButton()
            self.autostart.set_active(bool(config.get('autostart')) or AUTOSTART_PATH.exists())
            self.autostart.connect('toggled', self.on_autostart)
            box.pack_start(self.autostart, False, False, 0)

            lang_row = Gtk.Box(spacing=8)
            self.lang_label = Gtk.Label(xalign=0)
            self.language = Gtk.ComboBoxText()
            self.language.append('en', 'English')
            self.language.append('ru', 'Русский')
            self.language.set_active_id(language())
            self.language.connect('changed', self.on_language)
            lang_row.pack_start(self.lang_label, False, False, 0)
            lang_row.pack_start(self.language, False, False, 0)
            box.pack_start(lang_row, False, False, 0)

            self.warning = Gtk.Label(xalign=0)
            self.warning.set_line_wrap(True)
            box.pack_start(self.warning, False, False, 0)

            self.connect('destroy', Gtk.main_quit)
            self.apply_static_labels()
            GLib.timeout_add(1000, self.refresh)
            self.refresh()
            self.show_all()

        def apply_static_labels(self):
            self.set_title(tr('app_name'))
            self.heading.set_markup(f'<b>{tr("heading")}</b>')
            self.note.set_markup(f'<span foreground="#777">{tr("note")}</span>')
            self.autostart.set_label(tr('autostart'))
            self.lang_label.set_text(tr('language'))
            self.stop_button.set_label(tr('remove'))
            if extension_loaded():
                self.warning.set_text('')
            else:
                self.warning.set_markup(f'<span foreground="#a60">{tr("need_extension")}</span>')

        def refresh(self):
            try:
                status = request({'cmd': 'status'})
            except (OSError, ValueError, RuntimeError):
                status = {'playing': False, 'video': load_config().get('video', '')}
            video = status.get('video') or ''
            if status.get('playing') and video:
                self.path_label.set_text(video)
                self.choose_button.set_label(tr('replace'))
                self.stop_button.set_sensitive(True)
            elif video:
                self.path_label.set_text(tr('stopped', path=video))
                self.choose_button.set_label(tr('replace'))
                self.stop_button.set_sensitive(False)
            else:
                self.path_label.set_text(tr('none'))
                self.choose_button.set_label(tr('choose'))
                self.stop_button.set_sensitive(False)
            return True

        def on_choose(self, _button):
            dialog = Gtk.FileChooserDialog(
                title=tr('chooser_title'),
                parent=self,
                action=Gtk.FileChooserAction.OPEN,
            )
            dialog.add_buttons(tr('cancel'), Gtk.ResponseType.CANCEL, tr('set'), Gtk.ResponseType.ACCEPT)
            video_filter = Gtk.FileFilter()
            video_filter.set_name(tr('videos'))
            for pattern in ('*.mp4', '*.mkv', '*.webm', '*.avi', '*.mov', '*.m4v'):
                video_filter.add_pattern(pattern)
            dialog.add_filter(video_filter)
            current = load_config().get('video') or ''
            if current and Path(current).exists():
                dialog.set_filename(current)
            response = dialog.run()
            filename = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            if not filename:
                return
            try:
                result = request({'cmd': 'play', 'path': filename}, autostart=True)
            except Exception as error:
                self.alert(str(error))
                return
            if not result.get('ok', True):
                self.alert(result.get('error', tr('play_failed')))
            self.refresh()

        def on_stop(self, _button):
            try:
                result = request({'cmd': 'stop'}, autostart=True)
            except Exception as error:
                self.alert(str(error))
                return
            if not result.get('ok', True):
                self.alert(result.get('error', tr('stop_failed')))
            self.refresh()

        def on_language(self, combo):
            chosen = combo.get_active_id() or 'en'
            if chosen not in MESSAGES:
                chosen = 'en'
            config = load_config()
            config['language'] = chosen
            save_config(config)
            self.apply_static_labels()
            self.refresh()

        def on_autostart(self, button):
            enabled = button.get_active()
            config = load_config()
            config['autostart'] = enabled
            save_config(config)
            write_autostart(enabled)

        def alert(self, text):
            dialog = Gtk.MessageDialog(
                parent=self,
                flags=0,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK,
                text=tr('failed'),
            )
            dialog.format_secondary_text(text)
            dialog.run()
            dialog.destroy()

    window = Window()
    del window
    Gtk.main()


def main(argv):
    command = argv[1] if len(argv) > 1 else 'gui'
    if command == 'install':
        install()
        return
    if command == 'daemon':
        ensure_session()
        daemon = Daemon()

        def shutdown(_signum, _frame):
            daemon.running = False

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        daemon.serve()
        return
    if command == 'play':
        if len(argv) < 3:
            raise SystemExit(tr('need_path'))
        print(json.dumps(request({'cmd': 'play', 'path': argv[2]}, autostart=True), ensure_ascii=False))
        return
    if command == 'stop':
        print(json.dumps(request({'cmd': 'stop'}, autostart=True), ensure_ascii=False))
        return
    if command == 'status':
        print(json.dumps(request({'cmd': 'status'}), ensure_ascii=False))
        return
    if command == 'gui':
        ensure_session()
        run_gui()
        return
    raise SystemExit(tr('unknown_command', command=command))


if __name__ == '__main__':
    try:
        main(sys.argv)
    except BrokenPipeError:
        pass
    except KeyboardInterrupt:
        pass
