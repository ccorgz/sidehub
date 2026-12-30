<p align="center"><img src="app/icon-192.png" alt="SideHub" width="96"></p>

<p align="center">
  <img src="docs/cover.jpg" alt="SideHub on a tablet: a map of your projects, drawn as a brain" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/macOS-14%2B-101316?style=for-the-badge&logo=apple&logoColor=white" alt="macOS 14+">
  <img src="https://img.shields.io/badge/Android-tablet-101316?style=for-the-badge&logo=android&logoColor=white" alt="Android tablet">
  <img src="https://img.shields.io/badge/Claude%20Code-desktop%20%2B%20terminal-D97757?style=for-the-badge" alt="Claude Code">
  <a href="https://github.com/alexistb2904/DashHub"><img src="https://img.shields.io/badge/built%20on-DashHub-10A37F?style=for-the-badge" alt="Built on DashHub"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6F6B62?style=for-the-badge" alt="MIT"></a>
</p>

<p align="center">
  <b>Turn a spare Android tablet into a desk copilot for your Mac and Claude Code.</b><br>
  Glance sideways and you know what Claude is doing, what needs you, and what is playing.
</p>

<p align="center">
  English · <a href="README.pt-BR.md">Português</a>
</p>

---

> **SideHub runs on top of [DashHub](https://github.com/alexistb2904/DashHub), by [Alexis Thierry-Bellefond](https://github.com/alexistb2904).**
> DashHub is the app that connects the tablet to the computer, draws the screens and runs the actions. SideHub is not a fork and does not include DashHub: it adds an extension, a theme and three ready-made pages, and can build a copy of your installed DashHub with the SideHub name and icon. If you like this, [star DashHub](https://github.com/alexistb2904/DashHub) too.

## What you get

### Claude at a glance

Plan usage (5-hour session, week and per-model limits), running sessions, requests that are waiting for you, and your tokens per day as a 3D chart you turn with two fingers.

<img src="docs/claude.jpg" alt="Claude page: plan usage, sessions, token chart and a request waiting" width="100%">

### A map of your projects

Every conversation of the last 7 days, grouped by project. Tap a project to see its conversations, then open any of them on the Mac.

<table>
  <tr>
    <td width="50%"><img src="docs/map.jpg" alt="Map with four sample projects"></td>
    <td width="50%"><img src="docs/project.jpg" alt="One project open, with its conversations as cards"></td>
  </tr>
</table>

### Mac and music

<img src="docs/music.jpg" alt="Music page: open windows, player, system load, shortcuts and volumes" width="100%">

- **Music:** tap the cover to play or pause, swipe sideways to change track, tap the song name for the lyrics. The colour of the cover spreads behind the player.
- **Shortcuts that focus the tab you already have open** in Firefox, instead of opening another one.
- **Open windows**, CPU, memory, GPU and storage, with colours that change as the load goes up.
- **Two volumes:** one for the Mac, one for Firefox only (optional).
- **Microphone button** that starts dictation in Claude.
- **Rearrange everything from the tablet:** press and hold a tile, or tap *Organizar*.

*The names, numbers and cover in these images are made up.*

## Requirements

| | |
|---|---|
| **Mac** | macOS 14 or later (14.4 for the Firefox-only volume), with Apple's Command Line Tools (`xcode-select --install`) |
| **[DashHub](https://github.com/alexistb2904/DashHub)** | Built and tested with 0.5.7 |
| **[Claude Alerta](https://github.com/ccorgz/claude-alerta)** | Collects plan usage, daily tokens and pending requests |
| **Claude Code** | Desktop app or terminal. The map reads the desktop app's conversations |
| **Tablet** | Android 5 or later with the [DashHub Companion app](https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md), on the same Wi-Fi. Made on a Samsung Galaxy Tab A7 |
| **Firefox** | Only for the tab shortcuts and the Firefox-only volume |

The interface is in Brazilian Portuguese for now.

## Install with an AI agent

The easiest way. Paste this into Claude Code, or another coding agent that can run commands **on the Mac you want to set up**:

````text
Install SideHub on this Mac: https://github.com/ccorgz/sidehub

SideHub is an extension, a theme and three pages for DashHub (https://github.com/alexistb2904/DashHub), which shows a dashboard on an Android tablet. Read the SideHub README first, then follow these steps in order. After each one, tell me in a short line what you did and how you checked it.

Rules
- Before you install anything or change anything outside the cloned folders, tell me what it is and wait for my OK.
- Read an install script before you run it. Never use sudo unless I agree.
- Do not grant macOS permissions yourself, type passwords or pair the tablet. Tell me exactly where to click and wait.
- If DashHub is already here, keep my pages and settings. Never replace or delete deck.json.
- If a step fails, stop, show me the error and suggest a fix. Do not skip it silently.

1. Check the Mac: macOS 14 or later (sw_vers), Command Line Tools (xcode-select -p), python3, git, and Claude Code. If the tools are missing, run xcode-select --install and wait until I finish the installer.
2. DashHub: look for /Applications/DashHub.app or ~/Applications/DashHub.app. If it is missing, install it with the official script described in https://github.com/alexistb2904/DashHub/blob/main/docs/getting-started/install.md. Open it and ask me to finish its first-run assistant. This folder must exist before you go on: ~/Library/Application Support/com.dashhub.desktop
3. Claude Alerta: if ~/.claude-alerta/bin/alerta is missing, clone https://github.com/ccorgz/claude-alerta, read macos/README.md and run: bash macos/instalar.sh
   It opens at login and adds hooks to ~/.claude/settings.json without touching the rest of that file: tell me this before you ask for my OK.
   Then check that ~/.claude-alerta/uso.json and ~/.claude-alerta/atividade.json appear. If they do not, run "~/.claude-alerta/bin/alerta uso" and "~/.claude-alerta/bin/alerta atividade".
4. SideHub: clone https://github.com/ccorgz/sidehub and enter the folder. Quit DashHub with osascript -e 'quit app "DashHub"' and wait until the process is gone. Run python3 sidehub.py app, which builds SideHub.app next to DashHub.app without changing it, and then python3 sidehub.py install.
5. Open it with open -a SideHub. It uses the same pages and settings as DashHub, so never run both at once.
6. Theme and pages: run python3 sidehub.py theme, then python3 sidehub.py layout. Each one saves a backup of my pages first and prints its path: show it to me. The layout step also turns on DashHub's "Now playing" extension.
7. Ask me whether I use Firefox and want a volume control for it alone. If I do, and macOS is 14.4 or later, run: bash music-volume/install.sh
   If I do not, tell me I can remove the "Música" slider in the DashHub editor.
8. Permissions: ask me to turn on SideHub in System Settings > Privacy & Security > Accessibility. It is needed for the Firefox tabs and the microphone button. If I installed the music volume, macOS also asks for permission to capture audio the first time I use it.
9. Tablet: help me install the DashHub Companion app and pair it by following https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md. The Mac and the tablet must be on the same Wi-Fi.
10. Check the result: read the port in ~/Library/Application Support/com.dashhub.desktop/settings.json, confirm that http://127.0.0.1:PORT/api/manifest answers, that deck.json has the pages shclaude, shmapa and shmac, and that dashhub.log lists "alerta" under "Extensions on". Then ask me to confirm on the tablet that the three pages show up.
11. Offer to change the shortcuts on the "Mac e música" page to the sites and apps I use. They can be edited in the DashHub editor, or through its actions "Focar aba do Firefox" and "Trazer um app para a frente".

Finish with what is working, what is not, and anything I still have to do.
````

## Install by hand

1. Install [DashHub](https://github.com/alexistb2904/DashHub/blob/main/docs/getting-started/install.md) and open it once.
2. Install Claude Alerta:

   ```sh
   git clone https://github.com/ccorgz/claude-alerta.git
   bash claude-alerta/macos/instalar.sh
   ```

3. Quit DashHub, then build SideHub.app and install the extension:

   ```sh
   git clone https://github.com/ccorgz/sidehub.git
   cd sidehub
   python3 sidehub.py app
   python3 sidehub.py install
   ```

4. Open **SideHub** from Applications, then add the theme and the pages:

   ```sh
   python3 sidehub.py theme
   python3 sidehub.py layout
   ```

5. Turn on **SideHub** in **System Settings → Privacy & Security → Accessibility**.
6. Pair the tablet with the [DashHub Companion app](https://github.com/alexistb2904/DashHub/blob/main/docs/screens/android.md).
7. Optional, for the Firefox-only volume: `bash music-volume/install.sh`

Your own pages stay where they are. Each change saves a backup of them in `~/Library/Application Support/com.dashhub.desktop/`, as `deck.before-sidehub-….json`.

**Update:** `git pull`, quit SideHub, run `python3 sidehub.py app` and `python3 sidehub.py install` again, and open it. After an update of DashHub itself, `app` brings the SideHub name back; macOS then asks you to turn Accessibility on again.
**Remove:** `python3 sidehub.py uninstall`, delete the three pages in the editor, quit SideHub, move SideHub.app to the Trash and open DashHub again.

## Make it yours

- **Shortcuts:** in the DashHub editor, select a button and change its action. *Focar aba do Firefox* takes the site's name and address; *Trazer um app para a frente* takes a Mac app.
- **Icons:** the pages use DashHub's built-in icons. You can upload your own images in the editor.
- **Position and size:** press and hold any tile on the tablet, or tap *Organizar*.

## Privacy

Everything runs between your Mac and your tablet, on your own network.

- The extension reads local files from Claude Code and Claude Alerta. The tablet gets titles, statuses and short summaries of your conversations, so **anyone looking at the tablet can read them**.
- To focus a tab, it reads the titles and addresses of the tabs open in Firefox. Only the site you asked for is used, and nothing is stored.
- When a song has no cover, its title and artist are searched on iTunes and Deezer. You can turn this off in the extension's settings. Lyrics come from DashHub, which looks them up online.

## Known limits

- **Dictation outside Claude** needs a version of Claude Alerta with voice support, which is not published yet. Inside the Claude app, the microphone button works without it.
- macOS reports one audio source per browser. If another Firefox tab plays a sound, it takes over the music tile until the music plays again.
- Tab shortcuts work with Firefox only.
- DashHub's Android app keeps its own name and icon, DashHub Companion. `android/rebrand.py` turns a copy of its source into a SideHub app that you build yourself with the Android SDK. The original logo still shows for a moment while the Mac app starts.
- A DashHub update can change something the extension relies on. If a tile stops working, [open an issue](https://github.com/ccorgz/sidehub/issues) with your DashHub version.

## What's in here

| Folder | |
|---|---|
| `extension/alerta/` | The DashHub extension: sessions, map, chart, microphone, tabs and music gestures |
| `theme/` | Colours, background and font |
| `layout/` | The three pages |
| `music-volume/` | Small Swift app that changes Firefox's volume only |
| `app/` | SideHub logo and icons |
| `android/` | Optional: puts the SideHub name and icon on DashHub's Android app |
| `sidehub.py`, `rebrand.py` | Installer, and the step that builds SideHub.app |

## Credits and license

- **[DashHub](https://github.com/alexistb2904/DashHub)**, © 2026 Alexis Thierry-Bellefond, MIT. It makes all of this possible. Its license is in [`licenses/DashHub-MIT.txt`](licenses/DashHub-MIT.txt).
- **[Inter](https://github.com/rsms/inter)**, © The Inter Project Authors, SIL Open Font License 1.1, in [`licenses/Inter-OFL.txt`](licenses/Inter-OFL.txt).
- SideHub is a personal project under the [MIT license](LICENSE). It is not affiliated with or endorsed by DashHub, Anthropic or the other brands mentioned. Claude is a trademark of Anthropic.
