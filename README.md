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
