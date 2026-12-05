"""Exercise the background queue without requiring a display or network."""
import importlib.machinery
import importlib.util
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

loader = importlib.machinery.SourceFileLoader('radio_app', str(Path(__file__).resolve().parents[1] / 'app.pyw'))
spec = importlib.util.spec_from_loader(loader.name, loader)
app = importlib.util.module_from_spec(spec)
loader.exec_module(app)


class QueueTests(unittest.TestCase):
    def run_queue(self, folder, inputs, retry=False):
        fake = SimpleNamespace(
            worker=None, failed=list(inputs) if retry else [],
            links=Mock(), path=Mock(), bitrate=Mock(), cookie=Mock(),
            edition=Mock(), expand_lists=Mock(), tree=Mock(),
            stop=threading.Event(), events=queue.Queue(),
            set_busy=Mock(), progress={},
        )
        fake.links.get.return_value = '\n'.join(inputs)
        fake.path.get.return_value = folder
        fake.bitrate.get.return_value = '192'
        fake.cookie.get.return_value = '不使用'
        fake.edition.get.return_value = '传统版 / Legacy'
        fake.expand_lists.get.return_value = True
        fake.tree.get_children.return_value = ()
        with patch.object(app, 'CONFIG', Path(folder) / 'settings.json'):
            app.App.start(fake, retry=retry)
            fake.worker.join(timeout=5)
            self.assertFalse(fake.worker.is_alive())
        return list(fake.events.queue)

    def test_expansion_failure_and_track_failure_continue_then_retry(self):
        a, b = [f'https://www.youtube.com/watch?v={v}' for v in ('abcdefghijk', '123456789_-')]
        good = 'https://www.youtube.com/playlist?list=PLgood'
        bad = 'https://www.youtube.com/playlist?list=PLbad'
        def expand(source, *args):
            if source == bad:
                raise ValueError('Permission denied')
            return [(a, 'First'), (b, 'Second')]
        def download(source):
            if source == a:
                raise ValueError('Video unavailable')
            return 'done', Path('Second.mp3')
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'expand_playlist', side_effect=expand), patch.object(app, 'Downloader') as downloader:
            downloader.return_value.download.side_effect = download
            events = self.run_queue(folder, [bad, good, b])
            self.assertEqual([call.args[0] for call in downloader.return_value.download.call_args_list], [a, b])
            failed = [item for kind, item, value in events if kind == 'failure']
            self.assertEqual(failed, [bad, a])
            counts = next(value for kind, item, value in events if kind == 'finished')
            self.assertEqual(counts, {'done': 1, 'skipped': 1, 'failed': 2, 'cancelled': 0})
            # New rows have unique IDs and are created before their updates.
            added = [item for kind, item, value in events if kind == 'add']
            self.assertEqual(len(added), len(set(added)))
            downloader.return_value.download.reset_mock()
            downloader.return_value.download.side_effect = lambda source: ('done', Path('song.mp3'))
            with patch.object(app, 'expand_playlist', return_value=[(b, 'Second')]) as expansion:
                retry_events = self.run_queue(folder, failed, retry=True)
                expansion.assert_called_once()
            self.assertEqual([call.args[0] for call in downloader.return_value.download.call_args_list], [b, a])
            self.assertFalse(any(kind == 'failure' for kind, _, _ in retry_events))


if __name__ == '__main__':
    unittest.main()
