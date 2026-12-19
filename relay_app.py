"""mscw.chat Relay (formerly CustomClassic Relay): the guild relay alone, as a small Windows tray app. It finds the game's window and
its chat by itself (no "share window" prompt), reads only when the chat shows guild chat's colour (so
the rest of the chat costs next to nothing), and passes guild lines to the guild (guild_relay.py),
whose apps take turns posting them to the guild's Discord channel. Built from the same code as
CustomClassic Chat; downloaded from mscw.chat.

It reads with CustomClassic Chat's own text recognition, on a picture of the chat with only guild
chat's lilac kept, light on black (the chat is see-through: the scene behind garbles letters). What it
leaves out to stay small are the app's features: no overlay, tabs, watch list, Twitch or settings window.

It only reads what's on screen (Windows' own window capture): it never opens the game's process or
sends input. Settings are in %APPDATA%\\CustomClassic Relay\\relay.json."""
from __future__ import annotations

import ctypes
import json
import os
import queue
import sys
import threading
import time
from pathlib import Path

import customclassic_chat as mc
import guild_relay
import reader as core
import updates

APP = "mscw.chat Relay"  # its name, as the player sees it
OLD_NAME = "CustomClassic Relay"  # its name until 2.1.17: still its settings folder and its autostart entry
DIR = Path(os.environ["APPDATA"]) / OLD_NAME if os.environ.get("APPDATA") else mc.HERE
SETTINGS = DIR / "relay.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SETUP = f"https://github.com/{updates.REPO}/releases/latest/download/CustomClassicRelay-setup.exe"
UPDATE_EVERY_MS = 6 * 3600 * 1000  # how often GitHub is asked for a newer version (and 15 s after starting)
LOOK_S, FIND_S = 0.4, 1.5                      # a new picture; where the chat is (from its scrollbar's pixels)
NAME_S, NAME_KNOWN_S = 10.0, 300.0             # the character's name: looked for, then now and then
GUILD_RGB = (225, 172, 254)                    # guild chat's lilac: no pixels of it, nothing to read


def load() -> dict:
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(opts: dict) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(opts, indent=1), encoding="utf-8")


def starts_with_windows() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, OLD_NAME)
            return True
    except OSError:
        return False


def start_with_windows(on: bool) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, OLD_NAME, 0, winreg.REG_SZ, f'"{sys.executable}" --tray')
        else:
            try:
                winreg.DeleteValue(k, OLD_NAME)
            except OSError:
                pass


CHAR_NAME = __import__("re").compile(r"[A-Za-z0-9]{2,12}")
WORD = __import__("re").compile(r"[^\W_]{2}")  # a line that's all asterisks (censored by the game) isn't one
NO_STAMPS = "No time stamps in your chat, so nothing can be shared: in the game, open Options → Social and tick Show Chat Timestamps."


def no_stamps(parsed: list, count: int) -> int:
    """Reads in a row whose guild lines all came without the game's time stamp (each line is posted once by
    its stamp, so none can be shared): two in a row and the player is told to switch them on."""
    if any(p.get("time") for p in parsed):
        return 0
    return count + 1 if parsed else count


def lilac(arr):
    """How close each pixel is to guild chat's lilac, 0 to 255 (light text on black, the scene gone)."""
    import numpy as np
    a = arr.astype(np.int16)
    d = np.abs(a - np.array(GUILD_RGB, dtype=np.int16)).sum(axis=2)
    near = np.clip((90 - d) / 45, 0, 1)
    # and it must be clearly purple, not just light: white chat over a bright map is close to lilac by distance alone
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    purple = np.clip((np.minimum(b - g, (r - g) * 1.5) - 40) / 25, 0, 1)
    return (near * purple * 255).astype(np.uint8)


def ink(mask, top: int, bottom: int):
    """A line's look on the mask: its lit pixels, cut to where they are. The scene is gone from the mask,
    so a line the chat only moved up looks the same however text recognition reads it the second time."""
    import numpy as np
    rows = mask[max(0, top - 2):bottom + 2] > 100
    ys, xs = np.nonzero(rows)
    return rows[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(ys) else None


def same_ink(a, b) -> bool:
    """The same line drawn twice: about the same size, and nearly all of its lit pixels in the same places."""
    import numpy as np
    if a is None or b is None or abs(a.shape[0] - b.shape[0]) > 2 or abs(a.shape[1] - b.shape[1]) > 3:
        return False
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    a, b = a[:h, :w], b[:h, :w]
    lit = int((a | b).sum())
    return lit > 0 and int((a ^ b).sum()) / lit < 0.12


def scrolled(before, now, line: float):
    """How many pixels the chat moved up between two pictures of it (int16 RGB), read as a whole: the
    lines still there sit the same, a whole number of lines higher. None when no move fits clearly
    (the map behind the see-through chat moved too, or a whole chat of new lines came)."""
    import numpy as np
    if before is None or before.shape != now.shape:
        return None
    h, fits = now.shape[0], []
    for n in range(int(h / line)):
        s = round(n * line)
        if h - s < line * 1.5:
            break
        fits.append((float((np.abs(now[:h - s] - before[s:]).max(axis=2) > 60).mean()), s))
    if len(fits) < 2:
        return None
    fits.sort()
    (best, s), (second, _) = fits[0], fits[1]
    return s if best < 0.01 and second > best * 3 + 0.01 else None


class SeenInk:
    """Guild lines already shared, by their look (for 20 minutes)."""

    def __init__(self, minutes: float = 20, keep: int = 300):
        self.minutes, self.keep, self.items = minutes, keep, []

    def seen(self, look, now: float) -> bool:
        self.items = [(t, x) for t, x in self.items if now - t < self.minutes * 60][-self.keep:]
        return any(same_ink(look, x) for _, x in self.items)

    def add(self, look, now: float) -> None:
        if look is not None:
            self.items.append((now, look))




class Relay:
    """The reading: a thread that follows the game's window and chat and shares its guild lines."""

    def __init__(self, opts: dict):
        self.opts = opts
        self.peer = None
        self.stop = threading.Event()
        self.state = {"game": "Looking for the game…", "region": None, "read": 0, "found_name": False}
        self.unstamped = 0  # reads in a row with guild lines but no time stamps: the game's are switched off
        self.seen_chat = 0.0  # when the game's chat was last in view: without it, this isn't relaying
        self.reader = core.Reader(core.Config.load())
        self.dedupe = mc.Dedupe()
        self.seen_ink = SeenInk()
        threading.Thread(target=self.run, daemon=True).start()

    # the guild ----------------------------------------------------------------------

    def join(self, code: str) -> None:
        if self.peer:
            self.peer.stop()
            self.peer = None
        key = guild_relay.guild_key(code)
        self.opts["code"] = key
        save(self.opts)
        if key:
            self.opts.setdefault("reader", guild_relay.reader_id())
            save(self.opts)
            self.peer = guild_relay.GuildPeer(key, self.opts["reader"], lambda e: None, True, False,
                                              cfg=self.opts.get("cfg", {}).get(key), login=self.opts.get("login", ""))
            self.peer.game_name = self.opts.get("game_name", "")
            self.peer.seen_chat = self.seen_chat

    # the game -------------------------------------------------------------------------

    def run(self) -> None:
        cap, hwnd, region, line = None, None, None, 16.0
        last_find = last_name = 0.0
        base, names = None, []
        import numpy as np
        while not self.stop.wait(LOOK_S):
            try:
                game = mc.game_geometry()
                if not game:
                    if cap:
                        cap.stop()
                    cap, hwnd, region = None, None, None
                    self.state.update(game="Waiting for MapleStory to start…", region=None)
                    continue
                if game["hwnd"] != hwnd or (cap and cap.closed):
                    if cap:
                        cap.stop()
                    cap, hwnd, region = mc.GameCapture(game["hwnd"]), game["hwnd"], None
                frame = cap.latest()
                if frame is None:
                    continue
                c, ox, oy = game["client"], game["ox"], game["oy"]
                img = mc.frame_image(frame, ox, oy, ox + c["width"], oy + c["height"])
                if img is None:
                    continue
                now = time.time()
                top = int(img.height * 0.35)
                if now - last_find >= FIND_S or region is None:  # where the chat is: from its scrollbar's pixels
                    last_find = now
                    lower = img.crop((0, top, img.width, img.height))
                    box = core.chat_box_by_scrollbar(lower)
                    if box:
                        line = box["width"] / 548 * 16  # the line spacing: 16 at the chat's usual 548 wide
                        region = {**box, "top": box["top"] + top}
                    elif region:
                        region = None
                        self.state["game"] = "Can't see the game's chat: it's closed, or something is over it."
                if not region:
                    if self.state["game"].startswith(("Looking", "Waiting", "Reading")):
                        self.state["game"] = "Looking for the game's chat: open it, at least 2 lines tall."
                    self.state["region"] = None
                    continue
                self.state["region"] = region
                self.seen_chat = now
                if self.peer:
                    self.peer.seen_chat = now
                crop = img.crop((region["left"], region["top"], region["left"] + region["width"],
                                 region["top"] + region["height"]))
                arr = np.asarray(crop, dtype=np.int16)
                changed = base is None or base.shape != arr.shape or mc.chat_changed(base, arr)
                self.state["game"] = NO_STAMPS if self.unstamped >= 2 else "Reading the game's chat"
                if changed:
                    before, base = base, arr
                    self.read_guild(np.asarray(crop), line, now, before)
                if now - last_name >= (NAME_KNOWN_S if self.state["found_name"] else NAME_S):
                    last_name = now
                    name = self.read_name(img, region)
                    if name:
                        names = (names + [name])[-3:]
                        if names.count(name) >= 2:
                            self.state["found_name"] = True
                            if name != self.opts.get("game_name"):
                                self.opts["game_name"] = name
                                save(self.opts)
                            if self.peer:
                                self.peer.game_name = name
            except Exception as e:
                mc.log_error(f"relay: {e.__class__.__name__}: {e}")
                self.state["game"] = "Couldn't read the game for a moment; still trying."
        if cap:
            cap.stop()

    def read_guild(self, rgb, line: float, now: float, before=None) -> None:
        """The guild lines in a picture of the chat: read with only its lilac kept, so no other chat
        type and none of the scene behind is there to read (a wrapped line joins the one above)."""
        from PIL import Image
        mask = lilac(rgb)
        if int((mask > 0).sum()) < 30:
            return  # no guild chat in view
        import numpy as np
        moved = scrolled(before, rgb.astype(np.int16), line)  # the chat as a whole: which lines were there last time
        old_mask = lilac(before) if moved is not None else None
        pic = Image.fromarray(mask).convert("RGB")
        lines = core.merge_wrapped(mc.trim_scene(self.reader.read(pic), line), pic.height, pic.width)
        parsed = [p for p in (mc.parse(ln.text.replace("：", ":")) for ln in lines) if p and p.get("name") and p.get("body")]
        self.unstamped = no_stamps(parsed, self.unstamped)
        above = ""  # the guild line above, as read: where this one sits, for matching other members' readings
        for ln in lines:
            text = ln.text.replace("：", ":").replace("；", ";")
            p = mc.parse(text)
            if not p or not p.get("time") or not WORD.search(p["body"]):
                continue
            after, above = above, f'{p["time"]} {p["name"]}: {p["body"]}'[:120]
            look = ink(mask, ln.top, ln.bottom)
            if old_mask is not None and same_ink(look, ink(old_mask, ln.top + moved, ln.bottom + moved)):
                self.seen_ink.add(look, now)  # the same line was on screen at the last read, just lower: not new
                continue
            if self.seen_ink.seen(look, now):  # moved up the chat and read differently ("(all" / "y (ll")
                continue
            self.seen_ink.add(look, now)
            if not self.dedupe.is_new(text, now):
                continue
            self.state["read"] += 1
            if self.peer:
                self.peer.send({"kind": "guild", "name": p["name"], "body": p["body"], "stamp": p["time"], "after": after})

    def read_name(self, img, region: dict) -> str:
        """The character's name, from the status bar under the chat (as CustomClassic Chat reads it)."""
        bar = img.crop((region["left"], region["top"] + region["height"], region["left"] + region["width"], img.height))
        return mc.character_name(self.reader.read(bar)) if bar.height > 4 else ""


# ------------------------------------------------------------------------------- the window


def main() -> None:
    import tkinter as tk
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "CustomClassicRelay.single")
    if ctypes.windll.kernel32.GetLastError() == 183:  # already running: that one comes to the front
        win = ctypes.windll.user32.FindWindowW(None, APP)
        if win:
            ctypes.windll.user32.ShowWindow(win, 9)
            ctypes.windll.user32.SetForegroundWindow(win)
        return
    opts = load()
    relay = Relay(opts)
    if opts.get("code"):
        relay.join(opts["code"])

    root = tk.Tk()
    root.title(APP)
    root.configure(bg=mc.PANEL, padx=18, pady=14)
    root.resizable(False, False)
    try:
        root.iconbitmap(mc.save_icon(mc.CACHE_DIR / "customclassic_chat.ico"))
    except Exception:
        pass
    font, field = ("Segoe UI", 10), "#1a2336"

    def label(parent, text="", fg=mc.INK, size=10, **kw):
        return tk.Label(parent, text=text, bg=mc.PANEL, fg=fg, font=("Segoe UI", size), anchor="w",
                        justify="left", **kw)

    def button(parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command, bg="#3d6fd1" if primary else "#26314f", fg="white",
                         relief="flat", padx=12, pady=3, font=font, activebackground="#4f80e0", activeforeground="white")

    label(root, "Guild relay", size=13).grid(row=0, column=0, columnspan=3, sticky="w")
    label(root, "Shares your guild chat with your guild's Discord. Leave it running while you play.",
          fg=mc.SOFT, size=9, wraplength=380).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
    label(root, "Guild code").grid(row=2, column=0, sticky="w")
    code = tk.StringVar(value=guild_relay.key_label(opts.get("code", "")))
    entry = tk.Entry(root, textvariable=code, width=22, bg=field, fg=mc.INK, insertbackground=mc.INK,
                     relief="flat", font=font)
    entry.grid(row=2, column=1, sticky="we", padx=8, ipady=3)
    note = label(root, "Type /guildcode in your guild's Discord channel for the code.", fg=mc.SOFT, size=9)
    note.grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 8))

    def join_or_leave(*_):
        if relay.peer:
            code.set("")
            relay.join("")
        else:
            key = guild_relay.guild_key(code.get())
            if not key:
                note.configure(text="That isn't a guild code: it looks like ABCD-EFGH-JKLM, or a word of 6 to 24 letters.")
                return
            note.configure(text="Type /guildcode in your guild's Discord channel for the code.")
            relay.join(key)
            code.set(guild_relay.key_label(key))
        show()
    join = button(root, "Join", join_or_leave, primary=True)
    join.grid(row=2, column=2, sticky="e")
    entry.bind("<Return>", join_or_leave)

    rows = {}
    for i, name in enumerate(("Guild", "You", "Online", "Game chat", "Shared")):
        label(root, name, fg=mc.SOFT).grid(row=4 + i, column=0, sticky="nw", pady=2)
        rows[name] = label(root, "–", wraplength=290)
        rows[name].grid(row=4 + i, column=1, columnspan=2, sticky="w", pady=2)

    autostart = tk.BooleanVar(value=starts_with_windows())

    def toggle_autostart():
        try:
            start_with_windows(autostart.get())
        except OSError:
            autostart.set(starts_with_windows())
    tk.Checkbutton(root, text="Start with Windows (in the tray)", variable=autostart, command=toggle_autostart,
                   bg=mc.PANEL, fg=mc.INK, selectcolor=field, activebackground=mc.PANEL, activeforeground=mc.INK,
                   font=font, anchor="w").grid(row=9, column=0, columnspan=3, sticky="w", pady=(10, 0))
    bottom = tk.Frame(root, bg=mc.PANEL)
    bottom.grid(row=10, column=0, columnspan=3, sticky="we", pady=(10, 0))
    label(bottom, f"Version {updates.VERSION}", fg=mc.SOFT, size=8).pack(side="left")

    events: queue.Queue = queue.Queue()
    tray = None

    def hide():
        root.withdraw()

    def show_window():
        root.deiconify()
        root.lift()
        root.focus_force()

    def quit_app():
        relay.stop.set()
        if relay.peer:
            relay.peer.stop()
        if tray:
            tray.stop()
        root.destroy()

    # a newer version on GitHub: a bar above the buttons, and a note from the tray icon (once)
    update_bar = tk.Frame(root, bg="#2d4a8a")
    update_text = tk.Label(update_bar, bg="#2d4a8a", fg="white", font=("Segoe UI", 9), anchor="w", justify="left",
                           wraplength=270)
    update_text.pack(side="left", padx=(10, 6), pady=6)

    def get_update():
        import webbrowser
        webbrowser.open(SETUP)
    button(update_bar, "Download", get_update, primary=True).pack(side="right", padx=6, pady=6)

    def check_updates():
        threading.Thread(target=updates.check, args=(events.put,), kwargs={"kind": "relay"}, daemon=True).start()
        root.after(UPDATE_EVERY_MS, check_updates)
    root.after(15000, check_updates)

    def offer_update(version: str):
        if update_text.cget("text").startswith(f"Version {version} "):
            return
        update_text.configure(text=f"Version {version} is out (you have {updates.VERSION}). Download it, quit this "
                                   f"relay, then run the installer.")
        update_bar.grid(row=11, column=0, columnspan=3, sticky="we", pady=(10, 0))
        if tray:
            try:
                tray.notify(f"Version {version} is out: open the relay to download it.", APP)
            except Exception:
                pass

    def open_discord():
        import webbrowser
        webbrowser.open(updates.DISCORD)

    button(bottom, "Quit", quit_app).pack(side="right")
    button(bottom, "Hide to tray", hide).pack(side="right", padx=(0, 6))
    button(bottom, "Help", open_discord).pack(side="right", padx=(0, 6))

    # the first start (after installing, or updating to a version that asks): our Discord, once
    if not opts.get("discord_asked"):
        discord_bar = tk.Frame(root, bg="#5865f2")
        tk.Label(discord_bar, text="New here? Join our Discord for help, and to hear about new versions first.",
                 bg="#5865f2", fg="white", font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=230).pack(side="left", padx=(10, 6), pady=6)

        def discord_answered(join: bool):
            opts["discord_asked"] = True
            save(opts)
            discord_bar.destroy()
            if join:
                open_discord()
        tk.Button(discord_bar, text="No thanks", command=lambda: discord_answered(False), bg="#4752c4", fg="white",
                  relief="flat", padx=8, pady=3, font=font, activebackground="#3c45a5",
                  activeforeground="white").pack(side="right", padx=(0, 6), pady=6)
        tk.Button(discord_bar, text="Join", command=lambda: discord_answered(True), bg="white", fg="#3c45a5",
                  relief="flat", padx=12, pady=3, font=font, activebackground="#e3e5ff",
                  activeforeground="#3c45a5").pack(side="right", padx=6, pady=6)
        discord_bar.grid(row=12, column=0, columnspan=3, sticky="we", pady=(10, 0))
    try:
        import pystray
        menu = pystray.Menu(pystray.MenuItem("Show", lambda: events.put("show"), default=True),
                            pystray.MenuItem("Help (our Discord)", lambda: open_discord()),
                            pystray.MenuItem("Quit", lambda: events.put("quit")))
        tray = pystray.Icon("CustomClassicRelay", mc.tray_image(), APP, menu)
        tray.run_detached()
        root.protocol("WM_DELETE_WINDOW", hide)  # closing it keeps it running, in the tray
    except Exception:
        root.protocol("WM_DELETE_WINDOW", quit_app)

    def show():
        peer, st = relay.peer, relay.state
        join.configure(text="Leave" if peer else "Join")
        entry.configure(state="disabled" if peer else "normal")
        if not peer:
            rows["Guild"].configure(text="Not joined", fg=mc.SOFT)
        elif peer.cfg.get("closed"):
            rows["Guild"].configure(text="Closed by the guild's admins", fg=mc.WARN)
        else:
            name = peer.cfg.get("name")
            rows["Guild"].configure(text=name or "Joined, waiting for the guild's details…", fg=mc.INK if name else mc.SOFT)
            if name and opts.get("cfg", {}).get(peer.code) != peer.cfg:
                opts.setdefault("cfg", {})[peer.code] = dict(peer.cfg)
                save(opts)
        you = opts.get("game_name")
        rows["You"].configure(text=you + (" (read from the game)" if st["found_name"] else "") if you
                              else "Read from the game's status bar, under the chat")
        who = peer.online() if peer else []
        rows["Online"].configure(text=f"{len(who)}: " + ", ".join(who[:10]) + (f" and {len(who) - 10} more" if len(who) > 10 else "")
                                 if who else "–")
        rows["Game chat"].configure(text=st["game"], fg=mc.INK if st["region"] and st["game"] != NO_STAMPS else mc.WARN)
        rows["Shared"].configure(text=f"{st['read']} guild lines read · {peer.posted if peer else 0} posted to Discord"
                                 + (f" · Problem: {peer.error}" if peer and peer.error else ""))

    def tick():
        while not events.empty():
            what = events.get()
            if what == "show":
                show_window()
            elif what == "quit":
                quit_app()
                return
            elif isinstance(what, tuple) and what[0] == "update":
                offer_update(what[1][0])
        show()
        root.after(1000, tick)

    if "--tray" in sys.argv and tray:
        root.withdraw()
    tick()
    root.mainloop()
    del mutex


if __name__ == "__main__":
    try:
        main()
    except Exception:  # without a console a crash would vanish: keep it, and say where
        import traceback
        DIR.mkdir(parents=True, exist_ok=True)
        (DIR / "crash.log").write_text(traceback.format_exc(), encoding="utf-8")
        ctypes.windll.user32.MessageBoxW(None, f"{APP} stopped because of an error. The details are in "
                                         f"{DIR / 'crash.log'}.", APP, 0x40)
