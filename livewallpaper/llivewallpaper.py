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
        'layout': 'Screen layout',
        'detected': '{count} detected',
        'selected_badge': 'Selected',
        'schematic': 'Screen arrangement',
        'selected_monitor': 'Selected monitor: №{number}',
        'primary': 'Primary',
        'assign': 'Wallpaper for the selected monitor',
        'video_type': 'Video',
        'image_type': 'Image',
        'settings': 'Settings',
        'choose_image': 'Choose image…',
        'replace_image': 'Replace image…',
        'images': 'Images',
        'chooser_image': 'Choose an image',
        'none_assigned': 'Nothing assigned to this monitor',
        'clear': 'Remove',
        'no_monitors': 'No monitors detected',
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
        'layout': 'Расположение экранов',
        'detected': '{count} обнаружено',
        'selected_badge': 'Выбран',
        'schematic': 'Схематическое расположение экранов',
        'selected_monitor': 'Выбранный монитор: №{number}',
        'primary': 'Основной',
        'assign': 'Назначение обоев для выбранного монитора',
        'video_type': 'Видео',
        'image_type': 'Изображение',
        'settings': 'Настройки',
        'choose_image': 'Выбрать изображение…',
        'replace_image': 'Заменить изображение…',
        'images': 'Изображения',
        'chooser_image': 'Выберите изображение',
        'none_assigned': 'Для этого монитора ничего не назначено',
        'clear': 'Убрать',
        'no_monitors': 'Мониторы не обнаружены',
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
    if not isinstance(data.get('monitor_config'), dict):
        data['monitor_config'] = {}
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


MONITOR_TYPES = ('video', 'image')
MONITOR_FITS = ('cover', 'contain', 'stretch')
MONITOR_OWNED = {
    'type', 'source', 'volume', 'loop', 'fit',
    'name', 'width', 'height', 'x', 'y', 'primary',
}


def default_monitor_settings():
    return {
        'type': 'video',
        'source': '',
        'volume': 0,
        'loop': True,
        'fit': 'cover',
    }


def monitor_number(key):
    tail = str(key).rsplit('_', 1)[-1]
    return tail if tail.isdigit() else str(key)


def monitor_sort_key(key):
    tail = str(key).rsplit('_', 1)[-1]
    if tail.isdigit():
        return (0, int(tail), str(key))
    return (1, 0, str(key))


def monitor_settings_from(saved):
    settings = default_monitor_settings()
    extra = {}
    if not isinstance(saved, dict):
        return settings, extra
    if saved.get('type') in MONITOR_TYPES:
        settings['type'] = saved['type']
    if isinstance(saved.get('source'), str):
        settings['source'] = saved['source']
    try:
        volume = int(saved.get('volume', 0))
    except (TypeError, ValueError):
        volume = 0
    settings['volume'] = max(0, min(100, volume))
    if 'loop' in saved:
        settings['loop'] = bool(saved.get('loop'))
    fit = saved.get('fit', 'cover')
    settings['fit'] = fit if fit in MONITOR_FITS else 'cover'
    for key, value in saved.items():
        if key not in MONITOR_OWNED:
            extra[key] = value
    return settings, extra


def bind_monitors(live, saved_config, legacy_video=''):
    """Map connected screens to monitor_1, monitor_2, … and keep each screen's settings.

    Saved entries are matched by output name, then by the same monitor_N key.
    A video saved before per-monitor settings existed is attached to the primary screen.
    """
    saved_config = saved_config if isinstance(saved_config, dict) else {}
    saved_by_name = {}
    for item in saved_config.values():
        if isinstance(item, dict) and item.get('name'):
            saved_by_name.setdefault(item['name'], item)
    any_source = any(
        isinstance(item, dict) and item.get('source')
        for item in saved_config.values()
    )
    result = {}
    for index, monitor in enumerate(live, start=1):
        key = f'monitor_{index}'
        name = monitor.get('name') or ''
        saved = saved_by_name.get(name)
        if saved is None and isinstance(saved_config.get(key), dict):
            candidate = saved_config[key]
            candidate_name = candidate.get('name') or ''
            if not candidate_name or candidate_name == name:
                saved = candidate
        settings, extra = monitor_settings_from(saved)
        entry = {
            'name': name,
            'width': int(monitor['width']),
            'height': int(monitor['height']),
            'x': int(monitor['x']),
            'y': int(monitor['y']),
            'primary': bool(monitor.get('primary')),
            'type': settings['type'],
            'source': settings['source'],
            'volume': settings['volume'],
            'loop': settings['loop'],
            'fit': settings['fit'],
        }
        entry.update(extra)
        result[key] = entry
    if not any_source and legacy_video and result:
        target = next((key for key, item in result.items() if item['primary']), next(iter(result)))
        result[target]['type'] = 'video'
        result[target]['source'] = legacy_video
    return result


def merge_preserved(visible, previous):
    """Keep assignments for outputs that are unplugged, without showing them."""
    merged = {key: dict(item) for key, item in visible.items()}
    live_names = {item.get('name') for item in visible.values() if item.get('name')}
    for key in sorted(previous, key=monitor_sort_key):
        item = previous[key]
        if not isinstance(item, dict):
            continue
        name = item.get('name') or ''
        if not name or name in live_names or not item.get('source'):
            continue
        slot = key if key not in merged else f'saved_{name}'
        if slot in merged:
            continue
        merged[slot] = dict(item)
    return merged


def write_monitor_config(monitor_config):
    data = load_config()
    data['monitor_config'] = monitor_config
    video = ''
    ordered = sorted(monitor_config.items(), key=lambda pair: monitor_sort_key(pair[0]))
    for _key, item in ordered:
        if item.get('primary') and item.get('type') == 'video' and item.get('source'):
            video = item['source']
            break
    if not video:
        for _key, item in ordered:
            if item.get('type') == 'video' and item.get('source'):
                video = item['source']
                break
    data['video'] = video
    save_config(data)


def monitor_signature(monitor_config):
    return json.dumps(monitor_config, ensure_ascii=False, sort_keys=True)


def read_monitors(xdisplay, root):
    found = []
    try:
        info = root.xrandr_get_monitors(is_active=True)
        monitors = list(info.monitors)
    except Exception:
        monitors = []
    for monitor in monitors:
        width = int(monitor.width_in_pixels)
        height = int(monitor.height_in_pixels)
        if width < 2 or height < 2:
            continue
        try:
            name = xdisplay.get_atom_name(monitor.name) or ''
        except Exception:
            name = ''
        if isinstance(name, bytes):
            name = name.decode('utf-8', 'replace')
        found.append({
            'name': name,
            'x': int(monitor.x),
            'y': int(monitor.y),
            'width': width,
            'height': height,
            'primary': bool(getattr(monitor, 'primary', False)),
        })
    if not found:
        screen = xdisplay.screen()
        found.append({
            'name': 'default',
            'x': 0,
            'y': 0,
            'width': int(screen.width_in_pixels),
            'height': int(screen.height_in_pixels),
            'primary': True,
        })
    found.sort(key=lambda item: (item['y'], item['x'], item['name']))
    used = set()
    for index, item in enumerate(found, start=1):
        if not item['name'] or item['name'] in used:
            item['name'] = f'output-{index}'
        used.add(item['name'])
    return found


def detect_monitors():
    from Xlib import display as xdisplay

    connection = xdisplay.Display()
    try:
        return read_monitors(connection, connection.screen().root)
    finally:
        connection.close()


def monitor_rows(monitors):
    rows = []
    ordered = sorted(monitors, key=lambda item: (item['y'], item['x'], item.get('name', '')))
    for monitor in ordered:
        placed = False
        for row in rows:
            if any(_rows_overlap(monitor, other) for other in row):
                row.append(monitor)
                placed = True
                break
        if not placed:
            rows.append([monitor])
    for row in rows:
        row.sort(key=lambda item: (item['x'], item.get('name', '')))
    return rows


def _rows_overlap(left, right):
    return left['y'] < right['y'] + right['height'] and right['y'] < left['y'] + left['height']


def arrange_cards(monitors, width, height):
    pad_x = 2
    pad_y = 2
    gap = 12
    row_gap = 12
    if not monitors or width < 40 or height < 40:
        return {}
    rows = monitor_rows(monitors)
    aspects = [
        [max(item['width'] / max(item['height'], 1), 0.5) for item in row]
        for row in rows
    ]
    avail_w = width - pad_x * 2
    avail_h = height - pad_y * 2
    limit = (avail_h - row_gap * (len(rows) - 1)) / max(len(rows), 1)
    for row_aspects in aspects:
        room = avail_w - gap * (len(row_aspects) - 1)
        if room < 1:
            room = avail_w
        limit = min(limit, room / max(sum(row_aspects), 0.01))
    card_h = max(1, limit)
    total_h = card_h * len(rows) + row_gap * (len(rows) - 1)
    top = pad_y + max(0, (avail_h - total_h) / 2)
    rects = {}
    y = top
    for row, row_aspects in zip(rows, aspects):
        widths = [aspect * card_h for aspect in row_aspects]
        used = sum(widths) + gap * (len(row) - 1)
        x = pad_x + max(0, (avail_w - used) / 2)
        for monitor, card_w in zip(row, widths):
            rects[monitor['id']] = (x, y, card_w, card_h)
            x += card_w + gap
        y += card_h + row_gap
    return rects


def preferred_monitor(visible):
    for key, item in visible.items():
        if item.get('primary'):
            return key
    return next(iter(visible), '')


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
        found = read_monitors(self.display, self.root)
        return [(item['x'], item['y'], item['width'], item['height']) for item in found]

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


WINDOW_STYLE = """
.llive-window {
  background-color: #eef1f4;
}

frame.llive-panel {
  background-color: #ffffff;
  border: 1px solid #e4e7ec;
  border-radius: 16px;
}

frame.llive-panel > border {
  border: none;
}

label.llive-title {
  font-size: 17px;
  font-weight: 700;
  color: #1b1d21;
}

label.llive-section {
  font-size: 15px;
  font-weight: 700;
  color: #1b1d21;
}

label.llive-muted {
  color: #8b919a;
  font-size: 12px;
}

label.llive-output {
  color: #5c6570;
  font-size: 13px;
}

label.llive-assign {
  color: #8b919a;
  font-size: 13px;
}

button.settings-button {
  border-radius: 999px;
  padding: 4px 12px;
  background-color: #f4f6f8;
  border: 1px solid #e5e8ee;
  box-shadow: none;
  color: #3c4450;
}

button.settings-button:hover {
  background-color: #e8edf2;
}

frame.mode-row {
  border: 1px solid #e6e8ee;
  border-radius: 12px;
  background-color: #ffffff;
}

frame.mode-row > border {
  border: none;
}

button.mode {
  border-radius: 10px;
  border: none;
  background: transparent;
  background-image: none;
  box-shadow: none;
  padding: 8px 16px;
  color: #3c4450;
  font-weight: 600;
}

button.mode.is-on {
  background-color: #e8f1ff;
  background-image: none;
  color: #1d4fd7;
}

button.mode:hover {
  background-color: #f4f7fb;
  background-image: none;
}

button.mode.is-on:hover {
  background-color: #e8f1ff;
  background-image: none;
}

frame.count-chip {
  background-color: #e5f6ec;
  border: none;
  border-radius: 999px;
}

frame.count-chip > border {
  border: none;
}

frame.count-chip label {
  color: #17803d;
  font-size: 12px;
}
"""


def run_gui():
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    window = create_window()
    window.show_all()
    window.sync_form()
    Gtk.main()


def create_window():
    import math
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    gi.require_version('Pango', '1.0')
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
    import cairo

    provider = Gtk.CssProvider()
    provider.load_from_data(WINDOW_STYLE.encode('utf-8'))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_USER,
    )

    def rounded(ctx, x, y, width, height, radius):
        radius = min(radius, width / 2, height / 2)
        ctx.new_sub_path()
        ctx.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
        ctx.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
        ctx.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
        ctx.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
        ctx.close_path()

    def make_layout(ctx, text, width, size, weight, align='center'):
        layout = PangoCairo.create_layout(ctx)
        font = Pango.FontDescription()
        font.set_absolute_size(size * Pango.SCALE)
        font.set_weight(weight)
        layout.set_font_description(font)
        layout.set_width(int(max(width, 1) * Pango.SCALE))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        if align == 'left':
            layout.set_alignment(Pango.Alignment.LEFT)
        else:
            layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_text(text, -1)
        return layout

    def show_layout(ctx, layout, x, y, color):
        ctx.set_source_rgba(*color)
        ctx.move_to(x, y)
        PangoCairo.show_layout(ctx, layout)

    class MonitorMap(Gtk.DrawingArea):
        def __init__(self, on_select):
            super().__init__()
            self.on_select = on_select
            self.monitors = []
            self.active_id = ''
            self.labels = {}
            self.hover_id = ''
            self.rects = {}
            self.set_hexpand(True)
            self.set_size_request(640, 176)
            self.add_events(
                Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.POINTER_MOTION_MASK
                | Gdk.EventMask.LEAVE_NOTIFY_MASK
            )
            self.connect('draw', self._draw)
            self.connect('button-press-event', self._press)
            self.connect('motion-notify-event', self._motion)
            self.connect('leave-notify-event', self._leave)

        def set_content(self, monitors, active_id, labels):
            self.monitors = monitors
            self.active_id = active_id
            self.labels = labels
            rows = max(1, len(monitor_rows(monitors))) if monitors else 1
            self.set_size_request(640, 16 + rows * 156 + (rows - 1) * 12)
            self.queue_draw()

        def _hit(self, x, y):
            for key, (left, top, width, height) in self.rects.items():
                if left <= x <= left + width and top <= y <= top + height:
                    return key
            return ''

        def _press(self, _widget, event):
            key = self._hit(event.x, event.y)
            if key:
                self.on_select(key)
                return True
            return False

        def _motion(self, _widget, event):
            key = self._hit(event.x, event.y)
            if key != self.hover_id:
                self.hover_id = key
                self.queue_draw()
            window = self.get_window()
            if window is not None:
                cursor = Gdk.Cursor.new_for_display(
                    window.get_display(),
                    Gdk.CursorType.HAND2 if key else Gdk.CursorType.ARROW,
                )
                window.set_cursor(cursor)
            return False

        def _leave(self, *_args):
            if self.hover_id:
                self.hover_id = ''
                self.queue_draw()
            window = self.get_window()
            if window is not None:
                window.set_cursor(Gdk.Cursor.new_for_display(window.get_display(), Gdk.CursorType.ARROW))
            return False

        def _draw(self, widget, ctx):
            width = widget.get_allocated_width()
            height = widget.get_allocated_height()
            self.rects = arrange_cards(self.monitors, width, height)
            for monitor in self.monitors:
                rect = self.rects.get(monitor['id'])
                if rect:
                    self._draw_card(ctx, monitor, rect)
            return False

        def _draw_card(self, ctx, monitor, rect):
            x, y, width, height = rect
            selected = monitor['id'] == self.active_id
            hover = monitor['id'] == self.hover_id and not selected
            if selected:
                fill = (0.961, 0.976, 1.0, 1)
                border = (0.235, 0.514, 0.965, 1)
                line = 2
            elif hover:
                fill = (0.973, 0.976, 0.980, 1)
                border = (0.780, 0.812, 0.855, 1)
                line = 1
            else:
                fill = (1, 1, 1, 1)
                border = (0.894, 0.910, 0.925, 1)
                line = 1
            inset = line / 2
            rounded(ctx, x + inset, y + inset, width - line, height - line, 12)
            ctx.set_source_rgba(*fill)
            ctx.fill_preserve()
            ctx.set_source_rgba(*border)
            ctx.set_line_width(line)
            ctx.stroke()

            icon_color = (0.235, 0.514, 0.965, 1) if selected else (0.545, 0.584, 0.631, 1)
            ctx.save()
            ctx.set_source_rgba(*icon_color)
            ctx.set_line_width(1.4)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            rounded(ctx, x + 14, y + 12, 22, 15, 2.5)
            ctx.stroke()
            ctx.move_to(x + 25, y + 27)
            ctx.line_to(x + 25, y + 30)
            ctx.move_to(x + 21, y + 30.5)
            ctx.line_to(x + 29, y + 30.5)
            ctx.stroke()
            ctx.restore()

            number = monitor_number(monitor['id'])
            resolution = f"{monitor['width']} × {monitor['height']}"
            output = monitor.get('name') or ''
            text_width = max(width - 16, 1)
            text_color = (0.106, 0.114, 0.129, 1)
            muted = (0.545, 0.569, 0.604, 1)
            number_layout = make_layout(ctx, number, text_width, 30, Pango.Weight.BOLD)
            resolution_layout = make_layout(ctx, resolution, text_width, 13, Pango.Weight.NORMAL)
            name_layout = make_layout(ctx, output, text_width, 12, Pango.Weight.NORMAL) if output else None
            lines = [number_layout, resolution_layout]
            if name_layout is not None:
                lines.append(name_layout)
            heights = [layout.get_pixel_size()[1] for layout in lines]
            gap = 5
            block = sum(heights) + gap * (len(lines) - 1)
            badge_reserve = 34
            text_top = y + 28 + max(0, (height - 28 - badge_reserve - block) / 2)
            cursor = text_top
            colors = [text_color, muted, muted]
            for layout, line_height, color in zip(lines, heights, colors):
                show_layout(ctx, layout, x + 8, cursor, color)
                cursor += line_height + gap

            badge = ''
            badge_fill = (0.910, 0.945, 1.0, 1)
            badge_text = (0.169, 0.427, 0.843, 1)
            if selected:
                badge = self.labels.get('selected') or ''
            elif monitor.get('source'):
                badge = self.labels.get(monitor.get('type') or '') or ''
                badge_fill = (0.941, 0.945, 0.953, 1)
                badge_text = (0.420, 0.447, 0.502, 1)
            if not badge:
                return
            badge_layout = make_layout(ctx, badge, max(width - 36, 1), 11, Pango.Weight.BOLD, 'left')
            layout_width, layout_height = badge_layout.get_pixel_size()
            badge_w = min(layout_width + 16, width - 24)
            badge_h = max(layout_height + 8, 22)
            badge_x = x + 12
            badge_y = y + height - badge_h - 10
            rounded(ctx, badge_x, badge_y, badge_w, badge_h, badge_h / 2)
            ctx.set_source_rgba(*badge_fill)
            ctx.fill()
            show_layout(
                ctx, badge_layout, badge_x + 8,
                badge_y + (badge_h - layout_height) / 2, badge_text,
            )

    class Window(Gtk.Window):
        def __init__(self):
            super().__init__(title=tr('app_name'))
            self.set_default_size(760, 560)
            self.set_position(Gtk.WindowPosition.CENTER)
            self.get_style_context().add_class('llive-window')
            self.monitor_config = {}
            self.live_ids = []
            self.active_id = ''
            self.monitor_signature = None
            self.form_lock = False

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            outer.set_border_width(16)
            self.add(outer)

            panel = Gtk.Frame()
            panel.set_shadow_type(Gtk.ShadowType.NONE)
            panel.get_style_context().add_class('llive-panel')
            panel.set_size_request(700, -1)
            outer.pack_start(panel, False, False, 0)

            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            content.set_border_width(18)
            panel.add(content)

            header = Gtk.Box(spacing=8)
            self.heading = Gtk.Label(xalign=0)
            self.heading.get_style_context().add_class('llive-title')
            header.pack_start(self.heading, True, True, 0)

            chip = Gtk.Frame()
            chip.set_shadow_type(Gtk.ShadowType.NONE)
            chip.get_style_context().add_class('count-chip')
            self.count_label = Gtk.Label()
            self.count_label.set_margin_start(10)
            self.count_label.set_margin_end(10)
            self.count_label.set_margin_top(4)
            self.count_label.set_margin_bottom(4)
            chip.add(self.count_label)
            header.pack_start(chip, False, False, 0)

            self.settings_button = Gtk.Button()
            self.settings_button.set_always_show_image(True)
            self.settings_button.set_image(Gtk.Image.new_from_icon_name(
                'preferences-system-symbolic', Gtk.IconSize.BUTTON,
            ))
            self.settings_button.set_image_position(Gtk.PositionType.LEFT)
            self.settings_button.get_style_context().add_class('settings-button')
            self.settings_button.connect('clicked', self.on_settings)
            header.pack_start(self.settings_button, False, False, 0)
            content.pack_start(header, False, False, 0)

            self.map = MonitorMap(self.on_select)
            content.pack_start(self.map, False, False, 0)

            self.schematic = Gtk.Label()
            self.schematic.set_halign(Gtk.Align.CENTER)
            self.schematic.get_style_context().add_class('llive-muted')
            content.pack_start(self.schematic, False, False, 0)

            content.pack_start(
                Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2,
            )

            selected_row = Gtk.Box(spacing=10)
            self.selected_label = Gtk.Label(xalign=0)
            self.selected_label.get_style_context().add_class('llive-section')
            self.output_label = Gtk.Label(xalign=0)
            self.output_label.get_style_context().add_class('llive-output')
            self.primary_label = Gtk.Label(xalign=1)
            self.primary_label.get_style_context().add_class('llive-output')
            selected_row.pack_start(self.selected_label, False, False, 0)
            selected_row.pack_start(self.output_label, False, False, 0)
            selected_row.pack_end(self.primary_label, False, False, 0)
            content.pack_start(selected_row, False, False, 0)

            self.assign_label = Gtk.Label(xalign=0)
            self.assign_label.get_style_context().add_class('llive-assign')
            content.pack_start(self.assign_label, False, False, 0)

            mode_frame = Gtk.Frame()
            mode_frame.set_shadow_type(Gtk.ShadowType.NONE)
            mode_frame.get_style_context().add_class('mode-row')
            mode_box = Gtk.Box()
            mode_box.set_border_width(6)
            self.video_button = Gtk.RadioButton.new_with_label(None, '')
            self.video_button.set_mode(False)
            self.video_button.set_always_show_image(True)
            self.video_button.set_image(Gtk.Image.new_from_icon_name(
                'video-x-generic-symbolic', Gtk.IconSize.BUTTON,
            ))
            self.video_button.set_image_position(Gtk.PositionType.LEFT)
            self.video_button.get_style_context().add_class('mode')
            self.image_button = Gtk.RadioButton.new_with_label_from_widget(self.video_button, '')
            self.image_button.set_mode(False)
            self.image_button.set_always_show_image(True)
            self.image_button.set_image(Gtk.Image.new_from_icon_name(
                'image-x-generic-symbolic', Gtk.IconSize.BUTTON,
            ))
            self.image_button.set_image_position(Gtk.PositionType.LEFT)
            self.image_button.get_style_context().add_class('mode')
            self.video_button.connect('toggled', self.on_kind, 'video')
            self.image_button.connect('toggled', self.on_kind, 'image')
            mode_box.pack_start(self.video_button, False, False, 0)
            mode_box.pack_end(self.image_button, False, False, 0)
            mode_frame.add(mode_box)
            content.pack_start(mode_frame, False, False, 0)

            self.path_label = Gtk.Label(xalign=0)
            self.path_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            self.path_label.set_max_width_chars(72)
            content.pack_start(self.path_label, False, False, 0)

            buttons = Gtk.Box(spacing=8)
            self.choose_button = Gtk.Button()
            self.choose_button.connect('clicked', self.on_choose)
            self.clear_button = Gtk.Button()
            self.clear_button.connect('clicked', self.on_clear)
            buttons.pack_start(self.choose_button, True, True, 0)
            buttons.pack_start(self.clear_button, True, True, 0)
            content.pack_start(buttons, False, False, 0)

            self.note = Gtk.Label(xalign=0)
            self.note.set_line_wrap(True)
            self.note.set_max_width_chars(72)
            self.note.get_style_context().add_class('llive-muted')
            content.pack_start(self.note, False, False, 0)

            self.warning = Gtk.Label(xalign=0)
            self.warning.set_line_wrap(True)
            self.warning.set_max_width_chars(72)
            content.pack_start(self.warning, False, False, 0)

            self._build_settings()
            self.connect('destroy', Gtk.main_quit)
            self.apply_static_labels()
            GLib.timeout_add(1000, self.refresh)
            self.refresh()

        def _build_settings(self):
            self.popover = Gtk.Popover()
            self.popover.set_relative_to(self.settings_button)
            self.popover.set_position(Gtk.PositionType.BOTTOM)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            box.set_border_width(14)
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
            config = load_config()
            self.autostart = Gtk.CheckButton()
            self.autostart.set_active(bool(config.get('autostart')) or AUTOSTART_PATH.exists())
            self.autostart.connect('toggled', self.on_autostart)
            box.pack_start(self.autostart, False, False, 0)
            self.popover.add(box)

        def on_settings(self, _button):
            self.popover.show_all()
            self.popover.popup()

        def apply_static_labels(self):
            self.set_title(tr('app_name'))
            self.heading.set_text(tr('layout'))
            self.schematic.set_text(tr('schematic'))
            self.assign_label.set_text(tr('assign'))
            self.settings_button.set_label(tr('settings'))
            self.video_button.set_label(tr('video_type'))
            self.image_button.set_label(tr('image_type'))
            self.clear_button.set_label(tr('clear'))
            self.note.set_text(tr('note'))
            self.autostart.set_label(tr('autostart'))
            self.lang_label.set_text(tr('language'))
            if extension_loaded():
                self.warning.set_text('')
            else:
                self.warning.set_markup(f'<span foreground="#a60">{tr("need_extension")}</span>')
            self.redraw_map()
            self.show_monitor()

        def sync_form(self):
            self.redraw_map()
            self.show_monitor()

        def refresh(self):
            self.sync_monitors()
            return True

        def sync_monitors(self):
            try:
                live = detect_monitors()
            except Exception as error:
                log(f'monitors: {error}')
                return
            stored = load_config()
            previous = stored.get('monitor_config') or {}
            visible = bind_monitors(live, previous, stored.get('video') or '')
            full = merge_preserved(visible, previous)
            signature = monitor_signature(full)
            if signature == self.monitor_signature:
                return
            self.monitor_config = full
            self.live_ids = list(visible.keys())
            if self.active_id not in self.live_ids:
                self.active_id = preferred_monitor(visible)
            self.monitor_signature = signature
            if full != previous:
                write_monitor_config(full)
            self.redraw_map()
            self.show_monitor()

        def live_items(self):
            items = []
            for key in self.live_ids:
                item = dict(self.monitor_config.get(key) or {})
                item['id'] = key
                items.append(item)
            return items

        def current(self):
            if self.active_id not in self.monitor_config:
                return None
            return self.monitor_config[self.active_id]

        def redraw_map(self):
            self.map.set_content(self.live_items(), self.active_id, {
                'selected': tr('selected_badge'),
                'video': tr('video_type'),
                'image': tr('image_type'),
            })

        def show_monitor(self):
            self.form_lock = True
            try:
                self.count_label.set_text(tr('detected', count=len(self.live_ids)))
                item = self.current()
                if not item:
                    self.selected_label.set_text(tr('no_monitors'))
                    self.output_label.set_text('')
                    self.primary_label.set_text('')
                    self.path_label.set_text('')
                    self.choose_button.set_sensitive(False)
                    self.clear_button.set_sensitive(False)
                    self.video_button.set_sensitive(False)
                    self.image_button.set_sensitive(False)
                    return
                self.video_button.set_sensitive(True)
                self.image_button.set_sensitive(True)
                self.choose_button.set_sensitive(True)
                self.selected_label.set_text(tr('selected_monitor', number=monitor_number(self.active_id)))
                self.output_label.set_text(item.get('name') or '')
                self.primary_label.set_text(tr('primary') if item.get('primary') else '')
                kind = item.get('type') or 'video'
                if kind == 'image':
                    self.image_button.set_active(True)
                else:
                    self.video_button.set_active(True)
                self.mark_kind(kind)
                source = item.get('source') or ''
                self.note.set_visible(kind != 'image')
                self.path_label.set_text(source or tr('none_assigned'))
                if item.get('type') == 'image':
                    self.choose_button.set_label(tr('replace_image') if source else tr('choose_image'))
                else:
                    self.choose_button.set_label(tr('replace') if source else tr('choose'))
                self.clear_button.set_sensitive(bool(source))
            finally:
                self.form_lock = False

        def remember(self):
            write_monitor_config(self.monitor_config)
            self.monitor_signature = monitor_signature(self.monitor_config)

        def mark_kind(self, kind):
            for button, name in ((self.video_button, 'video'), (self.image_button, 'image')):
                style = button.get_style_context()
                if name == kind:
                    style.add_class('is-on')
                else:
                    style.remove_class('is-on')

        def on_select(self, key):
            if key not in self.live_ids or key == self.active_id:
                return
            self.active_id = key
            self.redraw_map()
            self.show_monitor()

        def on_kind(self, button, kind):
            if self.form_lock or not button.get_active():
                return
            item = self.current()
            if not item or item.get('type') == kind:
                return
            item['type'] = kind
            self.remember()
            self.redraw_map()
            self.show_monitor()

        def on_choose(self, _button):
            item = self.current()
            if not item:
                return
            kind = item.get('type') or 'video'
            if kind == 'image':
                title = tr('chooser_image')
                patterns = ('*.jpg', '*.jpeg', '*.png', '*.webp', '*.bmp', '*.gif')
                filter_name = tr('images')
            else:
                title = tr('chooser_title')
                patterns = ('*.mp4', '*.mkv', '*.webm', '*.avi', '*.mov', '*.m4v')
                filter_name = tr('videos')
            dialog = Gtk.FileChooserDialog(
                title=title,
                parent=self,
                action=Gtk.FileChooserAction.OPEN,
            )
            dialog.add_buttons(tr('cancel'), Gtk.ResponseType.CANCEL, tr('set'), Gtk.ResponseType.ACCEPT)
            chooser_filter = Gtk.FileFilter()
            chooser_filter.set_name(filter_name)
            for pattern in patterns:
                chooser_filter.add_pattern(pattern)
            dialog.add_filter(chooser_filter)
            current = item.get('source') or ''
            if current and Path(current).exists():
                dialog.set_filename(current)
            response = dialog.run()
            filename = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            if not filename:
                return
            item['source'] = filename
            self.remember()
            if kind == 'video':
                try:
                    result = request({'cmd': 'play', 'path': filename}, autostart=True)
                except Exception as error:
                    self.alert(str(error))
                    self.redraw_map()
                    self.show_monitor()
                    return
                if not result.get('ok', True):
                    self.alert(result.get('error', tr('play_failed')))
            self.redraw_map()
            self.show_monitor()

        def on_clear(self, _button):
            item = self.current()
            if not item:
                return
            old = item.get('source') or ''
            item['source'] = ''
            self.remember()
            if old and old == self.playing_path():
                try:
                    result = request({'cmd': 'stop'}, autostart=True)
                except Exception as error:
                    self.alert(str(error))
                    self.redraw_map()
                    self.show_monitor()
                    return
                if not result.get('ok', True):
                    self.alert(result.get('error', tr('stop_failed')))
            self.redraw_map()
            self.show_monitor()

        def playing_path(self):
            try:
                status = request({'cmd': 'status'})
            except (OSError, ValueError, RuntimeError):
                return ''
            if status.get('playing'):
                return status.get('video') or ''
            return ''

        def on_language(self, combo):
            chosen = combo.get_active_id() or 'en'
            if chosen not in MESSAGES:
                chosen = 'en'
            config = load_config()
            config['language'] = chosen
            save_config(config)
            self.apply_static_labels()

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

    return Window()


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
