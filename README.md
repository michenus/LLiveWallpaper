# LLiveWallpaper

Minimal video wallpaper for **Linux Mint Cinnamon** on the **X11** session (Mint’s default).

The video is drawn in the wallpaper layer, behind desktop icons, panels, and windows. Sound from the file is always muted.

## What it does

- Choose a video and set it as the wallpaper
- Replace the current video
- Remove the video and go back to the normal wallpaper
- Start the wallpaper at login
- English interface by default, with Russian in the language menu

## Install

```bash
./install.sh
```

Open **LLiveWallpaper** from the menu, or run `llivewallpaper`.

Needs `python3`, `python3-gi`, `gir1.2-gtk-3.0`, `python3-xlib`, and `libmpv2`. The installer prints the `apt` line if something is missing. No root install: files go into the home directory.

## Commands

```bash
llivewallpaper play /path/to/video.mp4
llivewallpaper stop
llivewallpaper status
```

Wayland sessions are not supported.

## Author and license

Copyright (c) 2026 Kyril Michenus. The project is released under the [MIT License](LICENSE), an open license. You can use, change, and share it.

The program is provided as is. The author is not responsible for technical problems on a computer where it is installed.

The installer does not add extra software. It copies this program into the home directory, adds a menu entry, and enables its Cinnamon extension. If a required package is already missing, the script stops and only prints the `apt` command. It does not run that command.
