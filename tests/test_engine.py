import functools
import http.server
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path
import imageio_ffmpeg
from engine import parse_links, safe_name, atomic_import, Cancelled, Downloader, expand_playlist

class EngineTests(unittest.TestCase):
    def test_links_normalize_and_deduplicate(self):
        self.assertEqual(parse_links('https://youtu.be/abcdefghijk?si=test\nhttps://www.youtube.com/watch?v=abcdefghijk&list=foo\nhttps://youtube.com/shorts/123456789_-', expand_playlists=False), ['https://www.youtube.com/watch?v=abcdefghijk', 'https://www.youtube.com/watch?v=123456789_-'])

    def test_invalid_links_rejected(self):
        for value in ('', 'https://youtube.com.evil.test/watch?v=abcdefghijk', 'file:///tmp/song', 'https://youtube.com/playlist?list=bad%2Fvalue', 'https://youtube.com/watch?v=bad', 'https://user:pass@youtube.com/watch?v=abcdefghijk'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_links(value)

    def test_playlist_urls_and_video_toggle(self):
        playlist = 'https://www.youtube.com/playlist?list=PLabc_123'
        self.assertEqual(parse_links('https://music.youtube.com/playlist?list=PLabc_123&si=xyz\nhttps://youtu.be/abcdefghijk?list=PLabc_123'), [playlist])
        self.assertEqual(parse_links(playlist, expand_playlists=False), [playlist])
        self.assertEqual(parse_links('https://youtube.com/watch?v=abcdefghijk&list=PLabc_123'), [playlist])

    def test_expand_keeps_order_deduplicates_and_passes_cookies(self):
        events = []
        with patch('yt_dlp.YoutubeDL') as factory:
            client = factory.return_value.__enter__.return_value
            client.extract_info.return_value = {'_type': 'playlist', 'entries': iter([
                {'id': 'abcdefghijk', 'title': 'First'}, None,
                {'id': 'bad'}, {'id': 'abcdefghijk', 'title': 'Duplicate'},
                {'id': '123456789_-', 'title': 'Second'},
            ])}
            tracks = expand_playlist('https://youtube.com/playlist?list=PLtest', threading.Event(), lambda *event: events.append(event), 'firefox')
            self.assertEqual(tracks, [('https://www.youtube.com/watch?v=abcdefghijk', 'First'), ('https://www.youtube.com/watch?v=123456789_-', 'Second')])
            options = factory.call_args.args[0]
            self.assertEqual(options['cookiesfrombrowser'], ('firefox',))
            self.assertEqual(options['extract_flat'], 'in_playlist')
            self.assertTrue(options['skip_download'])
            client.extract_info.assert_called_once_with('https://youtube.com/playlist?list=PLtest', download=False)
            self.assertTrue(any(event[0] == 'log' for event in events))

    def test_empty_or_unreadable_playlist_reports_failure(self):
        for info in (None, {'_type': 'playlist', 'entries': []}):
            with self.subTest(info=info), patch('yt_dlp.YoutubeDL') as factory:
                factory.return_value.__enter__.return_value.extract_info.return_value = info
                with self.assertRaises(ValueError):
                    expand_playlist('https://youtube.com/playlist?list=PLtest', threading.Event(), lambda *args: None)

    def test_cancel_during_playlist_iteration(self):
        stop = threading.Event()
        def entries():
            yield {'id': 'abcdefghijk'}
            stop.set()
            yield {'id': '123456789_-'}
        with patch('yt_dlp.YoutubeDL') as factory:
            factory.return_value.__enter__.return_value.extract_info.return_value = {'_type': 'playlist', 'entries': entries()}
            with self.assertRaises(Cancelled):
                expand_playlist('https://youtube.com/playlist?list=PLtest', stop, lambda *args: None)

    def test_filename_and_cancel_cleanup(self):
        self.assertEqual(safe_name('a/b:c?'), 'a_b_c_')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, dest = root / 'source', root / 'song.mp3'
            source.write_bytes(b'new')
            dest.write_bytes(b'old')
            stop = threading.Event()
            stop.set()
            with self.assertRaises(Cancelled):
                atomic_import(source, dest, stop)
            self.assertEqual(dest.read_bytes(), b'old')
            self.assertEqual(list(root.glob('.radio-*')), [])

    def test_atomic_import_never_overwrites_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, target = root / 'source.mp3', root / 'existing.mp3'
            source.write_bytes(b'new track')
            target.write_bytes(b'existing track')
            with self.assertRaises(FileExistsError):
                atomic_import(source, target, threading.Event())
            self.assertEqual(target.read_bytes(), b'existing track')
            self.assertEqual(list(root.glob('.radio-*')), [])

    def test_remote_metadata_cannot_escape_directory(self):
        with tempfile.TemporaryDirectory() as folder, patch('yt_dlp.YoutubeDL') as factory:
            client = factory.return_value.__enter__.return_value
            downloader = Downloader(folder, '192', threading.Event(), lambda *args: None)
            for video_id in ('../escape', '/absolute', 'x\\y', 'a:stream', '..'):
                with self.subTest(video_id=video_id):
                    client.extract_info.return_value = {'id': video_id, 'title': 'untrusted'}
                    with self.assertRaisesRegex(ValueError, 'ID'):
                        downloader.download('https://www.youtube.com/watch?v=abcdefghijk')
            client.process_ie_result.assert_not_called()

    def test_invisible_filename_controls_removed(self):
        self.assertEqual(safe_name('song\u202eexe\u200b'), 'songexe')

    def test_real_download_transcode_import_and_skip(self):
        # A generated tone avoids relying on YouTube availability or copyrighted content.
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'fixture.wav'
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1', str(source)], check=True)
            class Handler(http.server.SimpleHTTPRequestHandler):
                def log_message(self, *args):
                    pass
                def copyfile(self, source, outputfile):
                    try:
                        super().copyfile(source, outputfile)
                    except (BrokenPipeError, ConnectionResetError):
                        pass
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=root))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                events = []
                downloader = Downloader(root / '音乐', '192', threading.Event(), lambda *event: events.append(event))
                url = f'http://127.0.0.1:{server.server_port}/fixture.wav'
                result, output = downloader.download(url)
                self.assertEqual(result, 'done')
                self.assertTrue(output.exists())
                self.assertEqual(output.suffix, '.mp3')
                self.assertGreater(output.stat().st_size, 1000)
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-i', str(output), '-f', 'null', '-'], check=True)
                original = output.stat().st_mtime_ns
                result, second = downloader.download(url)
                self.assertEqual((result, second), ('skipped', output))
                self.assertEqual(output.stat().st_mtime_ns, original)
                self.assertEqual(list(output.parent.glob('.radio-*')), [])
                self.assertTrue(any(event[0] == 'progress' for event in events))
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

if __name__ == '__main__':
    unittest.main()
