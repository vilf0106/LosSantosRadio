# 洛圣都自电台 · Los Santos Radio

Windows 中文桌面工具：**批量 YouTube 视频 / Playlist → MP3 → GTA Online 自电台**。

[下载最新完整启动包](https://github.com/vilf0106/LosSantosRadio/releases/latest) · [安全说明](SECURITY.md) · [更新记录](CHANGELOG.md)

## 安装与使用

1. 在 Releases 下载 **LosSantosRadio-Windows-Setup-v1.2.0.zip**，完整解压到自己的可写目录。
2. 双击 **Start.bat**。首次启动自动准备 Python 环境和依赖，需要联网下载约 100 MB 以上。若缺少 Python，会通过 winget 为当前用户安装 Python 3.12；没有 winget 时按窗口提示从 [Python 官网](https://www.python.org/downloads/windows/) 安装 Python 3.12 64 位，保留 Tcl/Tk。
3. 粘贴视频或播放列表链接，每行一条，选择 GTA V **传统版 / Legacy** 或 **增强版 / Enhanced** 并核对 `User Music` 目录。
4. 点击“开始下载并导入”。失败项不影响后续曲目，可单独重试。
5. 准备至少 4 首曲目，在游戏中执行 **设置 → 音频 → 完整扫描音乐**，然后选择 **Self Radio / 自电台**。

支持 Windows 10/11 x64、Python 3.12/3.13。发布包是双击启动的完整源码包，首次联网安装依赖，**不是免安装 EXE**。不需要手动执行 Python 命令。Python 3.10+ 可用于开发，官方验证目标为 3.12/3.13。

## 功能

- 支持普通视频、Shorts、已结束直播及 YouTube / YouTube Music 播放列表。
- 视频链接含 `list=` 时默认展开整个列表；取消界面勾选可只下载当前视频。独立 `/playlist` 链接始终展开列表。
- 单曲与多个列表可以混合输入，按列表返回顺序展开，跨列表按视频 ID 去重。
- 自动转换 128 / 192 / 256 / 320 kbps MP3；默认 192 kbps，提高码率不会提升源音频质量。
- 逐曲进度、可滚动队列、停止、失败重试；列表展开失败可重试该列表，单曲失败仅重试该曲。
- 临时目录内完成转换后才导入；保留已有音乐，已导入的视频跳过，不覆盖同名文件。
- 自动定位实际“文档”目录，包括 OneDrive 重定向，也可手动选择路径。

默认路径：

```text
文档\Rockstar Games\GTA V\User Music
文档\Rockstar Games\GTAV Enhanced\User Music
```

目录因版本或本机配置不同可能变化，请以游戏实际使用的目录为准。软件不修改游戏安装目录，也不操作游戏进程；游戏内扫描仍需手动执行。

## 网络、登录和隐私

电脑需要能访问 YouTube。地区限制、私密视频、账号权限、限流或机器人验证可能导致失败。空列表会报错，不可读取的列表条目会跳过；有 ID 的受限视频会作为单曲尝试并显示结果。

默认不读取浏览器 Cookie。只有主动选择 Firefox、Chrome 或 Edge 后，yt-dlp 才读取该浏览器 Cookie 并用于请求 YouTube；程序不把 Cookie 保存到设置文件。浏览器加密机制可能阻止读取，此时可尝试已登录 YouTube 的 Firefox。只在信任此软件及其依赖时开启该选项。

本项目无服务端、无遥测、无上传音乐功能。网络请求由依赖直接发往 YouTube 和媒体 CDN；首次安装访问 PyPI，安装 Python 时访问 winget 的包源。

仅下载你有权保存的内容。不支持 DRM 绕过，与 Rockstar Games / YouTube 无关联。

## 更新与排错

- 新版本：从本仓库 Releases 下载，关闭应用后覆盖原目录，保留 `.venv`。依赖由 SHA-256 校验并锁定版本。
- `Update.bat`：重新安装当前发布版本的锁定依赖，**不会自动升级未经本项目验证的最新版**。
- 不要在压缩包内运行，也不要移动或删除 `.venv` 中的单个文件。
- 停止需要等待正在进行的网络请求或转码结束；强制结束进程可能留下系统临时文件。
- 无自电台：核对版本和目录，至少准备 4 首曲目，然后执行游戏内“完整扫描音乐”。
- 设置位于 `%LOCALAPPDATA%\LosSantosRadio\settings.json`，仅存目录、游戏版本和码率；链接、Cookie 选项和日志不持久保存。

## 开发与验证

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe check_dependencies.py
.venv\Scripts\python.exe app.pyw
```

GitHub Actions 在 Windows 上运行自动测试，包括真实本地音频下载、FFmpeg MP3 转换与解码、中文路径导入、去重、失败重试、取消、文件不覆盖、恶意元数据拒绝，以及 PowerShell 5.1 启动冒烟测试。Playlist 网络返回使用受控模拟数据，**不等同于真实 YouTube 下载或 GTA 游戏内验收**。

锁定依赖更新：修改 `requirements.in`，在 Python 3.12 开发环境用 `pip-compile --generate-hashes --strip-extras --no-header --no-emit-index-url --no-emit-trusted-host --output-file requirements.txt requirements.in` 生成，重新跑 Windows 测试并审查依赖。

`Build-EXE.bat` 可用于本机实验性构建，需要先成功运行 `Start.bat` 并退出。生成的目录需整体保留；官方 Releases 当前只分发启动源码包。二进制再分发请先阅读 [第三方声明](THIRD_PARTY_NOTICES.md)。

## 许可证

原创代码采用 [MIT](LICENSE)。依赖及 FFmpeg 的许可证独立，见 [第三方声明](THIRD_PARTY_NOTICES.md)。
