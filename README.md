<a href="https://mscw.chat"><img src="docs/lockup.svg" alt="mscw.chat" width="360"></a>

# mscw.chat: your guild chat, live in your guild's Discord

**For MapleStory Classic World guilds.** Members who aren't in the game can follow along, and every
line shows who said it, with their level, job and picture.

<img src="docs/discord.png" alt="Guild chat in a Discord channel: each line under the character's name, level, job and picture" width="560">

- **Live.** Guild chat shows up in your Discord channel within seconds.
- **Several members can relay.** Each line is posted once, read by whoever sees it best.
- **Only guild chat.** Map chat, whispers and the rest are never read or shared.
- **Safe.** It only looks at the game window's picture, like a screen recorder. It never touches the
  game's memory, files, network traffic or keyboard.

Website: **[mscw.chat](https://mscw.chat)** · Help and updates: **[our Discord](https://discord.gg/GjyVTF5mgu)**

> Third-party software, not made or endorsed by Nexon. Nexon's terms don't allow third-party
> programs, so **use it at your own risk.**

## Get the guild relay

**Windows app:** **[⬇ CustomClassicRelay-setup.exe](https://github.com/mentulatv/customclassic-chat/releases/latest/download/CustomClassicRelay-setup.exe)**
(Windows 10/11), or the [portable zip](https://github.com/mentulatv/customclassic-chat/releases/latest/download/CustomClassicRelay-win64.zip).
It sits in the tray while you play and tells you when there's a new version. Windows may warn as it isn't code-signed:
**More info → Run anyway**.

**In your browser:** **[mscw.chat/guild](https://mscw.chat/guild)**. Nothing to install: share the game
window from a browser tab and leave it open behind the game.

<img src="docs/relay-app.png" alt="The relay app: guild code, guild, who's online and how many lines it shared" width="400">

## Up in three steps

1. A guild leader adds the bot to the guild's Discord and types `/bind` in a channel. **[Guild setup →](docs/guild-setup.md)**
2. Members type `/guildcode` in that channel to get the guild's code.
3. Enter the code in the relay and play.

In the game, turn on **Options → Social → Show Chat Timestamps**: lines without a time stamp aren't
shared. Run the game **windowed** or **borderless**.

## Privacy

- **Your chat isn't stored on any server of ours.** Your app reads guild chat on your PC and sends each
  line straight to the other members' apps. One of them posts it to your guild's Discord channel, and
  that channel is the only place it's kept.
- **Encrypted on the way:** each line is encrypted with your guild's code (AES-GCM) and travels over TLS
  through public message relays, which pass it on live, can't read it and keep no copy.
- **The mscw.chat server** only knows the setup (which channel belongs to which guild) and who has a
  relay open. It keeps no chat log. The screen picture never leaves your PC, in the browser too.
- **The code is the key:** anyone with it can read and post your guild chat. Keep it in members-only
  channels; if it leaks, `/unbind` and `/bind` again for a new one.
- ClassicRank is asked for the speaker's level, job and picture (the character's name only).

Read the code: [`guild_relay.py`](guild_relay.py) (sharing), [`reader.py`](reader.py) (reading the
screen), [`relay_app.py`](relay_app.py) (the app). Full text: [mscw.chat/privacy](https://mscw.chat/privacy).

## Reading

Text recognition runs on your PC (PaddleOCR models through ONNX Runtime, bundled). It reads the
Latin alphabet with accents (English, Nordic, Spanish, German, Polish…), Chinese, Japanese and
**Korean**.

## Full chat app (power users)

The game's whole chat in its own window: megaphones in their own tab, tabs for whispers, party and
buddies, a megaphone watch list with a chime, a chat log, Twitch chat and a Guild tab where members can
type back from Discord. **[⬇ CustomClassicChat-2.1.18-setup.exe](https://github.com/mentulatv/customclassic-chat/releases/tag/v2.1.18)**
(under Assets), or in the browser at [mscw.chat/chat](https://mscw.chat/chat). Relay releases are tagged
`relay-v…`, full chat app releases `v…`.

![The full chat app on the game's chat box: megaphones split off above, the rest of the chat below](docs/ingame.jpg)

<details>
<summary>Using the full chat app</summary>

| | |
|---|---|
| **≡** or right-click | Menu: windows, splits, see-through, move, settings |
| **◐** | See-through |
| Tab row | Drag up or down to resize |
| **⚠** | The game's chat is too short or closed |

**Hotkeys:** Ctrl+Alt+F3 reset position · Ctrl+Alt+F6 hide · Ctrl+Alt+F7 quit

Settings are in the tray icon → **Settings…**. **Reading speed** (Advanced → Performance) is Fastest by
default; Balanced and Light save CPU but can miss lines in heavy spam.

<img src="docs/settings-appearance.png" alt="Settings, Appearance" width="49%"> <img src="docs/settings-watch-list.png" alt="Settings, Watch list" width="49%">

<sub>The chat in the screenshots is made up; names in the game are blurred.</sub>
</details>

## Help

- **Nothing reaches Discord:** check Show Chat Timestamps is on, and try the relay's **Test it on map
  chat** link at [mscw.chat/guild](https://mscw.chat/guild).
- **Anything else:** ask in [our Discord](https://discord.gg/GjyVTF5mgu) or open an issue with a screenshot.

**From source:** `setup.bat` once, then `start.bat` (full chat app) or `.venv\Scripts\python relay_app.py`
(relay). `build_relay.bat` and `build.bat` make the zips and installers (with
[Inno Setup 6](https://jrsoftware.org/isinfo.php)); `python -m pytest` runs the tests.

MIT, see [LICENSE](LICENSE). The Korean model is Apache-2.0, see [ocr/README.md](ocr/README.md).
Not affiliated with Nexon. MapleStory is a trademark of Nexon.
