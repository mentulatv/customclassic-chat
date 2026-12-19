# Guild setup

One bot links your guild's chat with a channel in your guild's Discord: what members read in guild chat
goes to the channel. The same guide is on [mscw.chat/guilds](https://mscw.chat/guilds).

## Admins (once)

1. **Add the bot** to your guild's Discord: **[Add the bot](https://mscw.chat/guilds)** (choose
   **Add to Server**, not *Add to My Apps*). It asks for what it needs: to see and post in the channel,
   read its history, make a webhook and pin a message.
2. **Make a channel** for guild chat, say `#guild-chat`, and keep it to your guild's members.
3. **Bind it:** in that channel, type `/bind guild_name:Your Guild`. The bot pins how to join, with your
   guild's code.

## Members

1. Type `/guildcode` in the guild's channel: the bot shows you the code, privately.
2. Open the guild relay, the [Windows app](https://github.com/mentulatv/customclassic-chat/releases/latest/download/CustomClassicRelay-setup.exe)
   or [mscw.chat/guild](https://mscw.chat/guild) in the browser, enter the code and press **Join**.
3. In the game, turn on **Options → Social → Show Chat Timestamps**, then play.

Power users can join from the full chat app instead: Settings → Guild ↔ Discord. Its **Guild** tab shows
the channel too, and members can type back from it.

## Commands

| Command | |
|---|---|
| `/online` | Who in the guild is relaying right now. |
| `/guildcode` | The guild's code and how to join, shown only to whoever asks. |
| `/chatlink` | A personal link that puts your Discord name (✓) on what you type in the full chat app's Guild tab. |
| `/bind` | Admins: links the guild to the channel it's typed in. In another channel, the same guild name moves there and keeps its code. |
| `/rename` | Admins: a new name for the guild; the code stays. |
| `/offlinenotice` | Admins: on or off (on at first). When nobody has been relaying for 15 minutes (no relay open, or the game closed), the bot says so in the channel, at most once every 12 hours. |
| `/relaystatus` | Admins: on or off (on at first). One message in the channel names who is relaying, updated when someone new starts. |
| `/unbind` | Admins: unlinks the channel. Members' apps stop sharing. |

## If something's off

| Problem | Fix |
|---|---|
| `/bind` doesn't show up | Re-add the bot with **Add to Server**; commands can take a minute. |
| Nothing reaches the channel | Check **Show Chat Timestamps** is on. Try the relay's **Test it on map chat** link to see what it reads. |
| Still nothing | Check the bot can see the channel (Edit Channel → Permissions → the mscw.chat bot: View Channel, Send Messages, Read Message History, Manage Webhooks), then `/bind` again. |
| *"Waiting for the guild's details…"* | Give it a minute; check the code with `/guildcode`. |
| The `/chatlink` link doesn't work | It expired: `/chatlink` again. |

## Privacy

- Only guild chat is shared, with the speaker's name and time. Nothing is typed into the game.
- Guild chat travels encrypted with your code, from members' apps to each other and your channel,
  through public relays that can't read it. No chat is kept on any server of ours.
- **The code is the key:** anyone with it can read and post your guild chat. Someone left on bad terms?
  `/unbind`, then `/bind` again for a new code, and pass the new one around.
