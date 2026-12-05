"""Download to isolation, convert, then atomically import completed tracks."""
from __future__ import annotations
import ctypes
import os
import re
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path
from urllib.parse import urlparse, parse_qs

class Cancelled(Exception):
    pass

def parse_links(text, expand_playlists=True):
    result, seen = [], set()
    for value in re.split(r'[\s,，;；]+', text.strip()):
        if not value:
            continue
        parsed = urlparse(value)
        host = (parsed.hostname or '').lower()
        if parsed.scheme not in ('http', 'https') or host not in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be') or parsed.username or parsed.password or parsed.port:
            raise ValueError(f'不是有效的 YouTube 视频链接：{value}')
        query = parse_qs(parsed.query)
        playlist = query.get('list', [''])[0]
        if parsed.path == '/playlist' or (expand_playlists and playlist):
            if not re.fullmatch(r'[A-Za-z0-9_-]+', playlist):
                raise ValueError(f'不是有效的播放列表链接：{value}')
            canonical = f'https://www.youtube.com/playlist?list={playlist}'
            if canonical not in seen:
                result.append(canonical)
                seen.add(canonical)
            continue
        parts = parsed.path.strip('/').split('/')
        video = parts[0] if host == 'youtu.be' else (parse_qs(parsed.query).get('v', [''])[0] if parsed.path == '/watch' else (parts[1] if len(parts) == 2 and parts[0] in ('shorts', 'live', 'embed') else ''))
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video):
            raise ValueError(f'请使用视频或播放列表链接：{value}')
        canonical = f'https://www.youtube.com/watch?v={video}'
        if canonical not in seen:
            result.append(canonical)
            seen.add(canonical)
    if not result:
        raise ValueError('请先粘贴至少一个 YouTube 视频或播放列表链接。')
    return result

def expand_playlist(url, stop, emit, cookie_browser=None):
    """Read playlist metadata only; media downloads happen separately per video."""
    import yt_dlp
    if stop.is_set():
        raise Cancelled()
    class Logger:
        def debug(self, message):
            pass
        def warning(self, message):
            emit('log', message)
        def error(self, message):
            emit('log', message)
    options = {
        'extract_flat': 'in_playlist', 'skip_download': True,
        'ignoreerrors': True, 'quiet': True, 'logger': Logger(),
        'socket_timeout': 20, 'retries': 3, 'lazy_playlist': True, 'cachedir': False,
    }
    if cookie_browser:
        options['cookiesfrombrowser'] = (cookie_browser,)
    tracks, seen = [], set()
    with yt_dlp.YoutubeDL(options) as client:
        info = client.extract_info(url, download=False)
        if stop.is_set():
            raise Cancelled()
        if not info or info.get('_type') not in ('playlist', 'multi_video'):
            raise ValueError('无法读取播放列表，请检查链接、网络或账号权限。')
        for entry in info.get('entries') or ():
            if stop.is_set():
                raise Cancelled()
            if not entry:
                emit('log', '播放列表中有不可读取的条目，已跳过。')
                continue
            video_id = entry.get('id') or ''
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
                emit('log', '播放列表中有无效视频条目，已跳过。')
                continue
            canonical = f'https://www.youtube.com/watch?v={video_id}'
            if canonical not in seen:
                seen.add(canonical)
                tracks.append((canonical, entry.get('title') or canonical))
                emit('status', f'正在展开列表 · 已找到 {len(tracks)} 首')
    if not tracks:
        raise ValueError('播放列表为空或没有可读取的视频，请检查账号权限。')
    return tracks

def documents_dir():
    if os.name == 'nt':
        # CSIDL_PERSONAL follows redirected Documents, including OneDrive.
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:
            return Path(buf.value)
    return Path.home() / 'Documents'

def music_dir(enhanced=False):
    return documents_dir() / 'Rockstar Games' / ('GTAV Enhanced' if enhanced else 'GTA V') / 'User Music'

def safe_name(title):
    title = ''.join(c for c in title if not unicodedata.category(c).startswith('C'))
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title).strip(' .')[:100]
    return cleaned or 'Track'

def find_existing(destination, video_id):
    return next((p for p in destination.glob('*.mp3') if p.name.endswith(f'[{video_id}].mp3') and p.stat().st_size > 0), None)

def atomic_import(source, destination, stop):
    """Only complete MP3s become visible to the game's scanner."""
    fd, pending = tempfile.mkstemp(prefix='.radio-', suffix='.tmp', dir=destination.parent)
    try:
        with os.fdopen(fd, 'wb') as target, open(source, 'rb') as origin:
            while chunk := origin.read(1024 * 1024):
                if stop.is_set():
                    raise Cancelled()
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())
        if stop.is_set():
            raise Cancelled()
        # Windows rename fails when the destination exists. On POSIX, link
        # reserves the name atomically without replacing an existing file.
        if os.name == 'nt':
            os.rename(pending, destination)
        else:
            os.link(pending, destination)
    finally:
        Path(pending).unlink(missing_ok=True)

class Downloader:
    def __init__(self, destination, bitrate, stop, emit, cookie_browser=None):
        self.destination = Path(destination)
        self.bitrate = bitrate
        self.stop = stop
        self.emit = emit
        self.cookie_browser = cookie_browser

    def check_stop(self):
        if self.stop.is_set():
            raise Cancelled()

    def download(self, url):
        import yt_dlp
        import imageio_ffmpeg
        self.check_stop()
        self.destination.mkdir(parents=True, exist_ok=True)
        def progress(data):
            self.check_stop()
            if data['status'] == 'downloading':
                total = data.get('total_bytes') or data.get('total_bytes_estimate') or 0
                self.emit('progress', min(99, data.get('downloaded_bytes', 0) * 100 / total) if total else 0)
            elif data['status'] == 'finished':
                self.emit('status', '正在转换 MP3…')
        class Logger:
            def debug(self, message):
                pass
            def warning(_, message):
                self.emit('log', message)
            def error(_, message):
                pass
        with tempfile.TemporaryDirectory(prefix='lsradio-') as temporary:
            options = {
                'format': 'bestaudio/best', 'noplaylist': True,
                'outtmpl': str(Path(temporary) / '%(id)s.%(ext)s'),
                'ffmpeg_location': imageio_ffmpeg.get_ffmpeg_exe(),
                'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': self.bitrate}],
                'progress_hooks': [progress], 'logger': Logger(),
                'windowsfilenames': True, 'retries': 3, 'fragment_retries': 3,
                'socket_timeout': 20, 'quiet': True, 'cachedir': False,
                'js_runtimes': {'deno': {'path': str((Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(sys.executable).parent) / ('deno.exe' if os.name == 'nt' else 'deno'))}},
            }
            if self.cookie_browser:
                options['cookiesfrombrowser'] = (self.cookie_browser,)
            with yt_dlp.YoutubeDL(options) as client:
                info = client.extract_info(url, download=False)
                self.check_stop()
                video_id = info['id']
                if not isinstance(video_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', video_id):
                    raise ValueError('视频元数据包含无效 ID，已拒绝写入。')
                title = info.get('title') or video_id
                self.emit('title', title)
                existing = find_existing(self.destination, video_id)
                if existing:
                    return 'skipped', existing
                if info.get('is_live'):
                    raise ValueError('直播尚未结束，请使用已发布的视频。')
                client.process_ie_result(info, download=True)
                self.check_stop()
                source = Path(temporary) / f'{video_id}.mp3'
                if not source.is_file() or source.stat().st_size == 0:
                    raise RuntimeError('转换未产生有效 MP3，未导入。')
                output = self.destination / f'{safe_name(title)} [{video_id}].mp3'
                if output.parent.resolve() != self.destination.resolve():
                    raise ValueError('输出路径超出音乐目录，已拒绝写入。')
                atomic_import(source, output, self.stop)
                return 'done', output
