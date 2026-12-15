<img src="assets/CamForFree.png" width="96" alt="CamForFree">

# CamForFree 1.2 · Blink Mini 2K+ local recording

**Save home security footage on your Mac or Windows PC without paying for cloud storage.** CamForFree records Blink Mini 2K+ Live View as local MP4 files. Loop recording automatically deletes the oldest unlocked clips when storage limits are reached.

**Blink Mini 2K 家用监控｜免云存储订阅，录像保存在电脑上。** 支持本地回放和循环录像，空间不足时自动删除最早的未锁定视频。仍需 Blink 账号和网络，直播重连时录像可能中断。

You still need an activated camera, a Blink account and internet access. [Blink limits standard Live View sessions to five minutes](https://support.blinkforhome.com/faq-mini-2k). Reconnects can leave gaps in recordings.

**Created and designed by gandl.**

**For education and research purposes only. Commercial use is prohibited.**
Read the [license](LICENSE) before installing. CamForFree is an independent, unofficial project. It is not affiliated with Blink or Amazon.

Use the private browser dashboard to monitor one camera at a time, play clips, take snapshots and review motion markers. English is the default interface language. You can choose from 16 language options.

USB-C supplies power to the Mini 2K+. Video travels over Wi-Fi through Blink services. You do not need OBS, screen mirroring or a phone displaying Live View while CamForFree runs.

## Test without a computer USB cable

Power your activated Blink Mini 2K+ from its wall adapter. Keep it on 2.4 GHz Wi-Fi. Your computer can use Ethernet or 5 GHz Wi-Fi with internet access. Sign in with Blink. Check for live video and a growing MP4 size in the connection bar. This counter resets for each new segment. Pause to finalize the clip and verify playback. This mode still uses Blink services.

**LAN RTSP beta for other cameras.** From the sign-in screen open **LAN · RTSP (Beta)** and enter the camera manufacturer's stream URL. Signing out of Blink first removes the saved login. Only one camera runs at a time. Use a trusted, isolated network. This test supports RTSP over TCP with private IPv4 addresses and simple paths only. It does not accept credentials or query strings. Do not disable camera authentication to test. The address is session-only. Back stops the stream. This does not enable RTSP on a Blink camera.

## 1. Register and prepare the camera

1. Install the official **Blink Home Monitor** app on your phone. Create a Blink account and complete email and phone verification as prompted. Existing users can sign in.
2. In Blink, tap **+ → Mini Cameras**, scan the camera QR code and choose or create a system.
3. Connect the camera to its power adapter. Follow the app prompts to join the temporary Blink network and connect the camera to **2.4 GHz Wi-Fi**. See [Blink's Mini 2K+ setup guide](https://support.blinkforhome.com/en_US/getting-started-with-mini-2k).
4. For 2K on a Mini 2K+, open **Device Settings → Video and Photo Settings → Video Quality → Best (2K)** in Blink. Blink specifies at least **6 Mbps upload** for 2560 × 1440. See [Blink's video quality guide](https://support.blinkforhome.com/en_GB/mini-2k-troubleshooting/troubleshooting-mini-2k).
5. Confirm that Live View works in the official app. **End Live View** and stop any old Blink relay before starting CamForFree. A competing session can block the new connection.

## 2. Install on your computer

Download [the source ZIP](https://github.com/gandlsuperuser/camforfree/archive/refs/heads/main.zip). Extract the entire archive into a writable local folder. Keep all files together. Use the launchers in the top-level folder. First installation downloads dependencies from PyPI, including FFmpeg through imageio-ffmpeg.

### Windows 10 or 11, x64

1. Install **64-bit Python 3.13** from [python.org for Windows](https://www.python.org/downloads/windows/). Include pip and the Python launcher. Enable **Add Python to PATH** if offered.
2. Open a new Command Prompt. Run `py -3.13 --version` or `python --version` and confirm Python 3.13.x.
3. In File Explorer, select **Extract All** on the ZIP. Open the extracted folder and double-click **Start Windows.cmd**. The first run creates a private environment in `.venv-win` and installs dependencies. On a normal launch, the app creates a CamForFree desktop shortcut with the CF icon when the local Desktop folder is available. Keep the extracted folder in place. No separate FFmpeg or OBS install is needed.
4. Keep the command window open while recording. Your default browser opens automatically. Use the same launcher for subsequent starts.
5. To check the installation without connecting a camera, open Command Prompt in the extracted folder and run `"Start Windows.cmd" --test`. To explore the dashboard with synthetic video use `"Start Windows.cmd" --demo`. Quit the demo before connecting your camera.

The Windows test covers x64 installation, synthetic capture and playback. It does not certify every PC, corporate security policy, Windows on ARM, or real Blink connectivity. Check the [Windows test results](https://github.com/gandlsuperuser/camforfree/actions/workflows/check.yml).

### macOS

1. Install [Python 3.13 for macOS](https://www.python.org/downloads/macos/) and open Terminal. If the Python installer includes **Install Certificates.command**, run it.
2. In Terminal type `cd `, drag the extracted folder into Terminal and press Return.
3. Run `bash "Install Mac.command"`. The script creates a virtual environment, downloads dependencies and builds the app locally. If prompted to install Apple command line tools, complete that installation and rerun the command.
4. The installer launches **CamForFree.app** from `~/Applications`. If a previous copy exists, it is kept and the new build launches from `dist/1.2/CamForFree.app`. Quit the old app before upgrading. Use the new app for future launches.

### Run from source on macOS or Linux

From the extracted folder with Python 3.13 installed:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --demo
```

Select **Quit app** to end the demo. Run `.venv/bin/python main.py` for your camera. Linux is experimental.

## 3. Sign in and start recording

1. On the local dashboard, enter the email and password for your **existing Blink account**. Enter the Blink verification code if requested. Never post credentials or codes in GitHub issues.
2. Select a camera if prompted. A single camera connects automatically. Look for **Live** and **Recording**. On first launch, recording is enabled. **Stop recording** keeps the preview active. **Pause** disconnects the stream.
3. Open **Settings** to choose language, recording quality, clip length, motion sensitivity, storage limit and free-space reserve. Click **Save**. Existing preferences are retained on upgrade. Choose **Source · 2K** if you previously selected 1080p.
4. Open **Playback** after the first clip finishes. Play a clip to see its actual pixel dimensions. Click **Open folder** to view the local files.
5. Closing the browser tab leaves the recorder running. Select **Quit app** to stop the service and finalize the current clip. If the tab was closed, relaunch the program or open the URL stored in `~/.camforfree/dashboard.url` on the same computer. Keep that URL private.

## Storage, quality and privacy

| Item | Default |
|---|---|
| Windows folder | `%USERPROFILE%\blink` |
| macOS / Linux folder | `~/blink` |
| Recording quality | Source, up to 2560 × 1440 on Mini 2K+ |
| Recording mode | Continuous (choose Motion only in Settings) |
| Video compression | Smaller files |
| Clip length | 1 minute |
| Shared recording limit | 5 GB |
| Keep free on disk | 2 GB |

**Motion only** keeps Live View connected for local detection. While waiting, compressed fragments stay in memory. When movement is detected, the app saves a few seconds of context and continues until roughly 8–10 seconds after the last trigger. Long events split at the configured clip length. Frame changes from lights or shadows can trigger recordings. Reduce sensitivity if needed. The recording switch must stay on. Switching mode or compression restarts capture and ends active guest links.

**Smaller files** increases compression at the selected resolution. Fine detail may soften. Select **Standard** for the previous encoding settings. Existing videos are unchanged.

Completed clips use the local start time, for example `2026-12-13_18-45-30.mp4` (YYYY-MM-DD_HH-MM-SS, 24-hour clock). If the name is taken, the next clip gets a suffix such as `-01`. Earlier clips retain their names. Keep the hidden `.camforfree-clips` folder in place. It holds the current segment and tracks which recordings belong to this app.

The quality setting limits local encoding. A 1080p source stays 1080p even when 2K is selected. The silent live preview is 960 pixels wide to reduce load. MP4 recordings include AAC audio when supplied by the camera. See [all recording profiles](SETTINGS.md).

When the limit is exceeded or free space runs low, CamForFree deletes the oldest unlocked recordings first. Locked clips and photos remain. Back up important footage separately. Settings apply across cameras. Motion markers are estimates based on frame changes.

Recordings and session tokens are stored **unencrypted** under your user profile. The app saves session information in `~/.camforfree` and excludes your password from its session file. Sign out to remove the local session. This does not delete recordings. Use only cameras you are authorized to access, with appropriate consent for video and audio.

## Uninstall CamForFree

Keep the extracted folder until you uninstall. Run the file for your computer from that folder, with Python still installed.

| System | Double-click |
|---|---|
| macOS | **Uninstall Mac.command** |
| Windows | **Uninstall Windows.cmd** |

1. Review the removal list. Press Enter to cancel, or type **UNINSTALL** and press Enter to confirm. To preview without a prompt, run the launcher with `--preview`.
2. The uninstaller asks the local recorder to quit and waits for it to finish the current clip. If it cannot close the app, select **Quit app** in the dashboard and retry. Close any separate demo windows first.
3. It removes recognized CamForFree app bundles, the dedicated environment in this installation, and the current user's saved CamForFree session and settings. This signs you out locally and resets preferences shared by other copies. It keeps system Python, your Blink account, recordings and snapshots in `~/blink` or `%USERPROFILE%\blink`.
4. In an extracted release, unchanged distribution files are removed too. Your own files, changed source files, Git checkouts and the downloaded ZIP remain. You can discard the empty extraction folder. If you moved the Mac app outside the supported locations, remove that copy separately.

## Troubleshooting

- **Stuck on Reconnecting** — close other Live View sessions, verify power and internet, then pause and resume. Sign out and sign in again if requested.
- **No clips** — check that recording is enabled, wait for a segment to finish and verify available disk space. Unlock or back up old clips if the disk is full.
- **Lower resolution** — verify Best in Blink and Source in CamForFree. Inspect a newly completed file, not the preview.
- **Installation fails** — check Python version, architecture, network and write permissions. Do not run from inside the ZIP. Do not disable system security controls.
- **Gaps in footage** — Blink session expiry, rate limits, reconnects, sleep or network outages can interrupt recording. Continuous coverage is not guaranteed. Keep the computer awake. See [Blink Live View limits](https://support.blinkforhome.com/en_US/faq-mini-2k/mini-2k-faq).

## Licensing and credits

CamForFree 1.2 is source-available. Its original 1.2 material is distributed under a proprietary license for noncommercial education and research only. Earlier MIT-licensed code retains its [original license](LICENSE-MIT-legacy). Third-party materials retain their own licenses. This repository includes selected files from [Blink Camera Relay](https://github.com/centauri/blink-camera-relay/tree/7e749c10faff4ff752de7206bf19d733266a647c) and its adapted BlinkPy client. See [relay license](relay/LICENSE), [BlinkPy license](relay/BlinkPy-LICENSE.md), [notices](relay/NOTICE), [upstream provenance](relay/THIRD-PARTY.md) and [certificate provenance](relay/certificates/PROVENANCE.txt). Installers obtain dependencies separately. Check applicable redistribution requirements before sharing builds.

## Remote live sharing (beta)

On macOS or Windows, select **Share live** while the camera is live, pick 5, 15 or 30 minutes and choose **Start sharing**. Send the complete link privately. Recipients open it in a current browser. No Blink account is needed to watch. The preview is silent, reduced resolution and low frame rate. It never includes the archive or recorder controls.

Sharing is off by default. First use downloads a checksum-verified cloudflared connector from the official GitHub release. A [Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) serves a separate viewer. This temporary service can be rate limited or unavailable. It handles traffic metadata and delivers the viewer code. Preview frames are encrypted with AES-GCM, with the decryption key in the link fragment. Anyone with the full link can forward it or capture images.

Closing a browser tab does not revoke the link. Click **Sharing → Stop sharing** to revoke it. Pausing, changing cameras, restarting capture or quitting also stops sharing. Keep the computer online and awake.
