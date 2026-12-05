from __future__ import annotations
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from engine import Downloader, Cancelled, parse_links, music_dir, expand_playlist

CONFIG = Path(os.getenv('LOCALAPPDATA', str(Path.home() / '.config'))) / 'LosSantosRadio' / 'settings.json'
FONT = 'Microsoft YaHei UI' if os.name == 'nt' else 'Noto Sans CJK SC'
BG, PANEL, FG, MUTED, ACCENT = '#10141b', '#1b2330', '#edf2fa', '#9cacc1', '#5de2b2'

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('洛圣都自电台 · Los Santos Radio v1.2')
        self.geometry('1060x880')
        self.minsize(960, 850)
        self.configure(bg=BG)
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.failed = []
        self.closed = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('.', background=BG, foreground=FG, font=(FONT, 10))
        style.configure('TButton', background=PANEL, padding=(12, 8))
        style.map('TButton', background=[('active', '#304056')])
        style.configure('Accent.TButton', background=ACCENT, foreground=BG)
        style.configure('TEntry', fieldbackground=PANEL, foreground=FG, insertcolor=FG)
        style.configure('TCombobox', fieldbackground=PANEL, foreground=FG, arrowcolor=FG)
        style.map('TCombobox', fieldbackground=[('readonly', PANEL)], foreground=[('readonly', FG)], selectbackground=[('readonly', PANEL)], selectforeground=[('readonly', FG)])
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=29)
        style.configure('Treeview.Heading', background='#273346', foreground=FG)
        style.configure('TProgressbar', background=ACCENT, troughcolor=PANEL)
        try:
            config = json.loads(CONFIG.read_text('utf-8'))
        except (OSError, ValueError):
            config = {}
        self.path = tk.StringVar(value=config.get('path', str(music_dir())))
        self.edition = tk.StringVar(value=config.get('edition', '传统版 / Legacy'))
        self.bitrate = tk.StringVar(value=config.get('bitrate', '192'))
        self.status = tk.StringVar(value='就绪 · 粘贴链接，开始建立你的车载歌单')
        self.cookie = tk.StringVar(value='不使用')
        self.expand_lists = tk.BooleanVar(value=True)
        root = ttk.Frame(self, padding=24)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='LOS SANTOS / 自电台', font=(FONT, 23, 'bold'), foreground=ACCENT).pack(anchor='w')
        ttk.Label(root, text='YouTube → MP3 → GTA Online     给洛圣都的夜路配上你的音乐', foreground=MUTED).pack(anchor='w', pady=(5, 16))
        ttk.Label(root, text='01   粘贴 YouTube 视频 / Playlist 链接 · 每行一条，自动去重').pack(anchor='w')
        self.links = tk.Text(root, height=5, bg=PANEL, fg=FG, insertbackground=FG, relief='flat', padx=12, pady=10, font=('Consolas', 11), undo=True)
        self.links.pack(fill='x', pady=(8, 4))
        self.playlist_check = ttk.Checkbutton(root, text='视频链接含 list= 时，也下载整个播放列表', variable=self.expand_lists)
        self.playlist_check.pack(anchor='w', pady=(0, 8))
        row = ttk.Frame(root)
        row.pack(fill='x')
        ttk.Label(row, text='02   自电台目录').pack(side='left')
        self.edition_box = ttk.Combobox(row, textvariable=self.edition, values=['传统版 / Legacy', '增强版 / Enhanced'], state='readonly', width=22)
        self.edition_box.pack(side='right')
        self.edition_box.bind('<<ComboboxSelected>>', self.change_edition)
        pathrow = ttk.Frame(root)
        pathrow.pack(fill='x', pady=8)
        self.path_entry = ttk.Entry(pathrow, textvariable=self.path)
        self.path_entry.pack(side='left', fill='x', expand=True)
        self.browse = ttk.Button(pathrow, text='选择目录', command=self.choose)
        self.browse.pack(side='left', padx=(8, 0))
        ttk.Button(pathrow, text='打开', command=self.open_folder).pack(side='left', padx=(8, 0))
        options = ttk.Frame(root)
        options.pack(fill='x', pady=(0, 12))
        ttk.Label(options, text='MP3 码率').pack(side='left')
        self.quality_box = ttk.Combobox(options, textvariable=self.bitrate, values=['128', '192', '256', '320'], state='readonly', width=7)
        self.quality_box.pack(side='left', padx=8)
        ttk.Label(options, text='kbps    登录受限时读取本机浏览器 Cookie：', foreground=MUTED).pack(side='left')
        self.cookie_box = ttk.Combobox(options, textvariable=self.cookie, values=['不使用', 'firefox', 'chrome', 'edge'], state='readonly', width=10)
        self.cookie_box.pack(side='left')
        queue_frame = ttk.Frame(root)
        queue_frame.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(queue_frame, columns=('title', 'state'), show='headings', height=7)
        self.tree.heading('title', text='曲目 / 链接')
        self.tree.heading('state', text='状态')
        self.tree.column('title', width=620)
        self.tree.column('state', width=140, stretch=False)
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar = ttk.Scrollbar(queue_frame, orient='vertical', command=self.tree.yview)
        scrollbar.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=scrollbar.set)
        bar = ttk.Frame(root)
        bar.pack(fill='x', pady=(12, 8))
        self.start_button = ttk.Button(bar, text='开始下载并导入', style='Accent.TButton', command=self.start)
        self.start_button.pack(side='left')
        self.retry_button = ttk.Button(bar, text='重试失败项', command=lambda: self.start(retry=True), state='disabled')
        self.retry_button.pack(side='left', padx=8)
        self.stop_button = ttk.Button(bar, text='停止', command=self.cancel, state='disabled')
        self.stop_button.pack(side='left')
        self.progress = ttk.Progressbar(bar, maximum=100)
        self.progress.pack(side='left', fill='x', expand=True, padx=(16, 0))
        ttk.Label(root, textvariable=self.status, wraplength=900).pack(anchor='w')
        self.log = tk.Text(root, height=3, bg=PANEL, fg=MUTED, relief='flat', font=(FONT, 9), state='disabled')
        self.log.pack(fill='x', pady=(8, 8))
        ttk.Label(root, text='导入后：游戏「设置 → 音频 → 完整扫描音乐」，然后切换至 Self Radio。\n至少准备 4 首曲目。仅下载你有权保存的内容；320 kbps 不会提升原始音质。', foreground=MUTED).pack(anchor='w')
        self.after(100, self.poll)

    def change_edition(self, event=None):
        self.path.set(str(music_dir('Enhanced' in self.edition.get())))

    def choose(self):
        path = filedialog.askdirectory(title='选择 GTA V User Music 目录')
        if path:
            self.path.set(path)

    def open_folder(self):
        try:
            path = Path(self.path.get()).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            if os.name == 'nt':
                os.startfile(path)
            else:
                subprocess.Popen(['xdg-open', str(path)])
        except OSError as error:
            messagebox.showerror('无法打开目录', str(error))

    def write_log(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', str(text) + '\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    def start(self, retry=False):
        if self.worker and self.worker.is_alive():
            return
        try:
            urls = list(self.failed) if retry else parse_links(self.links.get('1.0', 'end'), self.expand_lists.get())
            if not urls:
                return
            if not self.path.get().strip():
                raise ValueError('请选择音乐目录。')
            destination = Path(self.path.get()).expanduser().resolve()
            destination.mkdir(parents=True, exist_ok=True)
            if self.bitrate.get() not in ('128', '192', '256', '320'):
                raise ValueError('请选择有效码率。')
            CONFIG.parent.mkdir(parents=True, exist_ok=True)
            CONFIG.write_text(json.dumps({'path': str(destination), 'edition': self.edition.get(), 'bitrate': self.bitrate.get()}, ensure_ascii=False), 'utf-8')
        except (OSError, ValueError) as error:
            messagebox.showerror('请检查输入', str(error))
            return
        self.failed = []
        self.stop.clear()
        self.tree.delete(*self.tree.get_children())
        for i, url in enumerate(urls):
            self.tree.insert('', 'end', iid=str(i), values=(url, '等待'))
        self.set_busy(True)
        self.progress['value'] = 0
        bitrate, browser = self.bitrate.get(), self.cookie.get()
        def run():
            counts = {'done': 0, 'skipped': 0, 'failed': 0, 'cancelled': 0}
            try:
                jobs, seen = [], set()
                for i, source in enumerate(urls):
                    iid = str(i)
                    emit = lambda kind, value, item=iid: self.events.put((kind, item, value))
                    if self.stop.is_set():
                        emit('row', '已停止')
                        counts['cancelled'] += 1
                        continue
                    if '/playlist?' in source:
                        emit('row', '正在展开播放列表…')
                        try:
                            tracks = expand_playlist(source, self.stop, emit, None if browser == '不使用' else browser)
                            added = 0
                            for track, title in tracks:
                                if track in seen:
                                    continue
                                seen.add(track)
                                item = str(len(urls) + len(jobs))
                                jobs.append((item, track))
                                self.events.put(('add', item, (title, '等待')))
                                added += 1
                            emit('row', f'已展开 · 新增 {added} 首')
                        except Exception as error:
                            if self.stop.is_set() or isinstance(error, Cancelled):
                                counts['cancelled'] += 1
                                emit('row', '已停止')
                            else:
                                counts['failed'] += 1
                                emit('row', '展开失败 · 可重试')
                                self.events.put(('failure', source, str(error)))
                    elif source not in seen:
                        seen.add(source)
                        jobs.append((iid, source))
                    else:
                        emit('row', '队列重复 · 跳过')
                        counts['skipped'] += 1
                for iid, url in jobs:
                    emit = lambda kind, value, item=iid: self.events.put((kind, item, value))
                    if self.stop.is_set():
                        counts['cancelled'] += 1
                        emit('row', '已停止')
                        continue
                    downloader = Downloader(destination, bitrate, self.stop, emit, None if browser == '不使用' else browser)
                    emit('row', '获取视频信息…')
                    emit('progress', 0)
                    try:
                        result, path = downloader.download(url)
                        counts[result] += 1
                        emit('row', '已导入' if result == 'done' else '已存在 · 跳过')
                        emit('log', f'{"导入" if result == "done" else "跳过"}：{path.name}')
                        emit('progress', 100)
                    except Exception as error:
                        if self.stop.is_set() or isinstance(error, Cancelled):
                            counts['cancelled'] += 1
                            emit('row', '已停止')
                        else:
                            counts['failed'] += 1
                            emit('row', '失败 · 可重试')
                            self.events.put(('failure', url, str(error)))
                self.events.put(('finished', '', counts))
            except BaseException as error:
                self.events.put(('fatal', '', str(error)))
        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def set_busy(self, busy):
        for widget in (self.start_button, self.browse, self.playlist_check):
            widget.configure(state='disabled' if busy else 'normal')
        self.path_entry.configure(state='disabled' if busy else 'normal')
        for widget in (self.edition_box, self.quality_box, self.cookie_box):
            widget.configure(state='disabled' if busy else 'readonly')
        self.links.configure(state='disabled' if busy else 'normal')
        self.stop_button.configure(state='normal' if busy else 'disabled')
        self.retry_button.configure(state='normal' if not busy and self.failed else 'disabled')

    def cancel(self):
        self.stop.set()
        self.stop_button.configure(state='disabled')
        self.status.set('正在停止… 当前网络请求或转换结束后停止，已导入的音乐会保留。')

    def poll(self):
        try:
            while True:
                kind, item, value = self.events.get_nowait()
                if kind == 'add':
                    self.tree.insert('', 'end', iid=item, values=value)
                elif kind in ('row', 'status'):
                    values = list(self.tree.item(item, 'values'))
                    values[1] = value
                    self.tree.item(item, values=values)
                    if not self.stop.is_set():
                        self.status.set(f'正在处理 · {value}')
                elif kind == 'title':
                    values = list(self.tree.item(item, 'values'))
                    values[0] = value
                    self.tree.item(item, values=values)
                elif kind == 'progress':
                    self.progress['value'] = value
                elif kind == 'log':
                    self.write_log(value)
                elif kind == 'failure':
                    self.failed.append(item)
                    self.write_log(f'{item}\n{value}')
                elif kind == 'finished':
                    self.set_busy(False)
                    self.status.set(f'本批完成：导入 {value["done"]} · 跳过 {value["skipped"]} · 失败 {value["failed"]} · 停止 {value["cancelled"]}')
                elif kind == 'fatal':
                    self.set_busy(False)
                    self.status.set('任务异常终止，请查看日志。')
                    self.write_log(value)
        except queue.Empty:
            pass
        if self.closed and (not self.worker or not self.worker.is_alive()):
            self.destroy()
            return
        self.after(100, self.poll)

    def close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno('正在下载', '停止任务并退出？当前网络请求或转换结束后会自动关闭。'):
                return
            self.closed = True
            self.cancel()
        else:
            self.destroy()

if __name__ == '__main__':
    app = App()
    if '--smoke-test' in sys.argv or os.getenv('LOS_SANTOS_RADIO_SMOKE_TEST') == '1':
        app.after(500, app.destroy)
    app.mainloop()
