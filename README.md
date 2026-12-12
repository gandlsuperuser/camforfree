# CamForFree

A local loop recorder for a Wi-Fi configured Blink camera. Built for the Mini 2K+ and the IMMIS Live View transport. No OBS or phone mirroring. Unofficial, experimental, Chinese interface.

**[Download the installer bundle](https://github.com/gandlsuperuser/camforfree/raw/main/packages/CamForFree-0.1.0.zip)** · [Source ZIP](https://github.com/gandlsuperuser/camforfree/archive/refs/heads/main.zip)

## 安装和启动

1. 先用 Blink 官方应用完成摄像头首次配网。电脑需要联网并保持唤醒。摄像头使用稳定电源，USB 只供电。直播仍依赖 Blink 云端。
2. 安装 [Python 3.13](https://www.python.org/downloads/)，解压安装包。Mac 双击 **Install Mac.command**，首次安装需要联网下载依赖并构建应用。也可以在解压目录运行 `bash "Install Mac.command"`。完成后打开用户目录 Applications 下的 CamForFree.app。已有同名应用时，新版本保留在 dist 中。
3. Windows 的 **Start Windows.cmd** 是实验性启动脚本，需要 Python 3.13 及 py 启动器。尚未在 Windows 实机验证。Linux 可使用下方源码命令。
4. 停止其他正在观看同一台摄像头的直播程序。浏览器自动打开仅限本机的控制台。登录自己的 Blink 账号，按要求完成验证。若检测到旧版 Mobot 会话，可以选择复用，旧程序可能需要重新登录。
5. 只有一台摄像头时自动开始；多台时先选择一台。以后打开应用会尝试恢复登录和连接。可自行将 Mac 应用加入登录项。程序运行时会重试断线的直播。没有 USB 插入触发器。
6. 关闭浏览器标签页不会停止录像。点击「关闭程序」结束后台服务。Mac 重新打开面板可在终端运行下面的命令。不要分享这个本地链接。

```sh
open "$(cat ~/.camforfree/dashboard.url)"
```

## 录像库

- 默认写入用户主目录下的 **blink** 文件夹。MP4 目标每段 60 秒，15 fps，宽度最高 1920，源有音轨时编码为 AAC。实时预览为无声 JPEG，每秒约 6 帧。截图取自预览。
- 默认上限 20 GB，可配置 1–5000 GB，每 10 秒检查。空间不足 2 GB 或超限时，按修改时间清理最早的未锁定 CamForFree 片段。可能短暂超限。空间仍不足会暂停并重试。截图、锁定文件及其他命名的文件不自动删除。请另行备份重要片段。请勿在录像目录放入同样命名的无关文件。
- 单击已完成片段回放，可按日期、移动或锁定筛选。时间显示片段最后写入的本机时间。移动标记通过画面亮度变化估计，灯光也可能触发。锁定及移动标签使用同名 .lock 和 .motion 文件。切换设备后共用同一录像库。
- 暂停监控断开直播；停止录像切换至仅预览，切换时短暂重连。Blink 会话到期、网络、限流、休眠及供电均可能造成录像空档。不能保证全天无缝录像，不适合作为唯一安防措施。
- 不提供双向通话、手机推送、人物识别、远程访问、红外灯控制或多路同时录像。其他 Blink 机型、非 IMMIS 传输及实际音频兼容性未验证。

## Privacy and compatibility

Account authentication and Live View require Blink services. This application does not upload your archive. Browser controls bind to IPv4 loopback with a random capability URL. Video files and session tokens are stored unencrypted under your user account. Use a private computer with disk encryption. Sign out to remove this app's session file from ~/.camforfree. Signing out does not remove old Mobot credentials, recordings or browser history. Use only with permission. Never include session files, dashboard links, credentials or footage in bug reports.

Apple Silicon macOS tested with synthetic video, including decoding recorded segments and retention tests. Actual camera testing of this standalone build is pending. No Apple notarization. The earlier OBS prototype was reported working with one Mini 2K+. Blink can change the service at any time. See [Blink Mini 2K+ FAQ](https://support.blinkforhome.com/faq-mini-2k).

## Run from source

Python 3.13 recommended. The installer builds locally and obtains the FFmpeg executable via imageio-ffmpeg on supported platforms.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --demo
# Quit the demo using the dashboard before launching the real monitor
.venv/bin/python main.py
```

Tests use temporary folders and a generated video signal. No account is needed.

```sh
.venv/bin/python -m unittest -v
.venv/bin/python smoke.py
```

## License and credits

MIT for original CamForFree code. Independent project, unaffiliated with Amazon or Blink. Includes selected files from [centauri/blink-camera-relay](https://github.com/centauri/blink-camera-relay/tree/7e749c10faff4ff752de7206bf19d733266a647c) and its adapted BlinkPy 0.26.0b0. The version constant is set locally for packaging. See [relay license](relay/LICENSE), [BlinkPy license](relay/BlinkPy-LICENSE.md), [upstream notes](relay/THIRD-PARTY.md) and [certificate provenance](relay/certificates/PROVENANCE.txt). The upstream ONVIF, dashboard and MediaMTX components are not included. Third-party packages retain their own licenses. This repository distributes source and bootstrap scripts only. Check the FFmpeg build and all redistribution obligations before sharing compiled binaries.
