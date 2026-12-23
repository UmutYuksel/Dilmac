# Dilmaç

**English** · [Türkçe](README.tr.md)

Live Turkish subtitles for PS5 games that have none. While you play, a Windows PC reads the game's English subtitles,
translates them into Turkish and shows them on the TV, on top of the game, right where the English line is. *Dilmaç* is
an old Turkish word for "interpreter".

![Dilmaç running: the latest translated subtitles](docs/images/main.png)

```
PS5 ──HDMI──> TV  (you play here; the Turkish subtitle appears over the game)
 │             ▲
 └──Wi-Fi──> Windows PC: reads the subtitle, translates it, sends it to the TV
```

> The app's interface is in Turkish; the code and the technical docs are in English.

## What you need

- A **Windows 10 or 11** PC. It stays on while you play.
- A **PS5** and a **TV** on the same home network:
  - Android TV / Google TV (Philips, Sony, TCL…): tested, recommended.
  - LG (webOS, 2018 and later) or Samsung (Tizen, 2017 and later): supported, not yet tested on a real TV. If you
    try it: [test checklist](docs/tv-deneme.md) (in Turkish).
- A **PSN account**. A second, free account is recommended, so you keep playing on your own.

It works with any game that has English subtitles. The more a game is played, the better its translation gets: lines
seen before go into the game's **pack** and come back next time with a ready, careful translation.

## Setup

### 1. Get the app

Download **Dilmac-Setup-….exe** from the [latest release](https://github.com/UmutYuksel/Dilmac/releases/latest) and
run it. No administrator rights needed. If Windows says "Windows protected your PC", press **More info → Run
anyway** (the exe is not signed). If Windows Firewall asks, allow **Private networks**.

On first start a setup wizard takes you through 6 steps:

### 2. Computer

![The computer step](docs/images/setup-pc.png)

Press the button next to anything red or yellow:

- **English text recognition:** Windows' own OCR pack, installed once.
- **Translation engine:** **Bilgisayarda** (on this PC, free) is enough to start. The model is downloaded once
  (475 MB); no key or graphics card needed. For better slang:

  | Engine | What it is |
  |---|---|
  | Bilgisayarda (on the PC, free) | OPUS-MT on the CPU, ~0.1 s per line |
  | Yapay zekâ (Ollama) | A local language model, ~0.4 s with a GPU, much better with slang |
  | Gemini | Google's model, needs a [free key](https://aistudio.google.com/apikey) |
  | Google Çeviri | No key, but a flat translation |

### 3. PS5

![The PS5 step](docs/images/setup-ps5.png)

1. **Turn the PS5 on.** The app finds it on the network.
2. Press **PSN ile giriş yap** and sign in with your PSN account. Your password goes to Sony's page only.
3. On the PS5 open **Settings → System → Remote Play → Link Device** and type the **8-digit code**.

That's it. The app takes the picture from the PS5 itself; the PS Remote Play app is not needed. Close it if it is
open: the PS5 accepts one connection at a time.

### 4. TV

![The TV step](docs/images/setup-tv.png)

The app finds the TVs on the network. Pick yours; what to do for its brand appears below. For Android TV / Google
TV:

1. On the TV, under **Settings → System → About**, press **Android TV OS build** **7 times**.
2. Turn on **Developer options → USB debugging** (and **Wireless debugging** if there is one).
3. Press **Uygulamayı kur** (install the app). When the TV asks "Allow debugging?", tick **Always** and choose
   **Allow**.

LG and Samsung have different steps; the app shows them in the same place, with live ✓ marks.

### 5. Game

![The game step](docs/images/setup-game.png)

Pick the game you will play. Each card shows what is ready for it: how many lines its translation pack has, how many
characters are recognized by voice. If the game is not listed, type its name under **Listede yok mu?**; its pack grows
as you play.

You don't pick where the subtitles are: the app finds them while you play and widens the area when a long subtitle
shows up.

### 6. Test

Press **TV'ye deneme yazısı gönder** (send a test caption). With the PS5's picture on the TV, a caption in a dark
box should appear where the subtitles go. Adjust the text size here if needed.

## Every time you play

1. Turn on the PS5 and the TV, switch the TV to the PS5's HDMI input.
2. Open Dilmaç on the PC and press **Çeviriyi başlat** (start translating).
3. Play. The Turkish subtitle appears over the English one.

If something is missing, the top of the main screen says what and offers a fix button. The four dots at the top
right are the PS5, the TV, the network and the translation engine.

A translation you don't like: hover over the line on the main screen and press **✎ Düzelt**. Yours is used on
your PC from then on and, with sharing on, sent as a suggestion for everyone's pack.

## Good to know

- **Updates come by themselves.** When a new version is out, an **Update** button appears at the top. One click
  installs it; your settings stay.
- **Speaker colors:** in games with a pack, main characters have their own color, other characters are yellow,
  pedestrians and police gray. Lines with an unknown speaker stay white. If the game shows speaker names, the name
  also appears at the start of the Turkish line.
- **Game packs:** new lines everyone sees while playing go to a shared pool, get translated and join the game's pack.
  The more people play a game, the faster and better its translation gets.
- **Mac and iPhone:** the same subtitles without a PC: [ios/README.md](ios/README.md).

## Trouble?

| Problem | What to do |
|---|---|
| No text on the TV | Settings → TV → **TV'yi değiştir**, then press **Uygulamayı kur** again. |
| The PS5 is not found | Is it on and on the same network? Allow Dilmaç on **Private networks** in Windows Firewall. |
| Subtitles are cut or misread | Play a little, the area adjusts itself. If not: Settings → Altyazılar → **Elle çiz** (draw it). |
| Text too big / small | Settings → TV → **Yazı boyutu**; the button next to it tries it on the TV right away. |
| The English shows through the box | Settings → TV → raise **Kutu opaklığı** (box opacity). |
| LG / Samsung TV leaves the app | Turn off SIMPLINK (LG) or Anynet+ (Samsung) in the TV's settings. |

The log is in the **Günlük** tab of the settings. **Sorun raporu hazırla** there puts the logs and settings
(without keys or passwords) into one zip on the desktop; send it along with your
[issue](https://github.com/UmutYuksel/Dilmac/issues/new). Nothing is sent by itself.

## Privacy

- With the on-PC engines the translation never leaves the PC. With Gemini or Google Translate only the subtitle
  text is sent.
- The pack server only gets **English lines not in the pack yet** and, for lines with a known speaker, **a
  192-number summary of the voice**. No audio is sent, and the voice cannot be recovered from the summary. When you
  correct a translation (**✎ Düzelt** next to a line), the English line, the translation shown and yours go as a
  suggestion; it reaches a pack only after a person has read it. Settings → Altyazılar → **Ortak havuza katkı** turns
  all of this off (your corrections then stay on your PC).
- No picture, recording, PSN data or usage statistics are sent anywhere. The server keeps no IP, account or name.
- The app checks GitHub for a new version (Settings → Gelişmiş → **Güncellemeleri denetle** turns it off); an
  update is installed only when you click. The on-PC translation model is downloaded once, from Hugging Face.
- The setup shows this before it installs anything.

## Game text and rights holders

- Dilmaç ships no game's text. It reads the subtitles on the player's own screen, from a game they own and play, and
  translates them.
- The translation packs are made from lines read while playing; nothing comes from game files or leaked scripts. The
  packs the app gets hold no English: each line is a hash next to its Turkish translation, so a pack is of no use
  without the game on screen.
- Dialogue, names and trademarks belong to their owners. Dilmaç is free and non-commercial, and it is not affiliated
  with Sony or any game publisher.
- **Removal:** if you hold the rights to a game and want its translations removed,
  [open an issue](https://github.com/UmutYuksel/Dilmac/issues/new). We take the game's packs off the pack server and
  out of the next release, and delete the lines collected for it. The app deletes the downloaded packs the next time
  it starts; the copy shipped with it goes with the next update.

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

- Committers and reviewers: [Umut Yüksel](https://github.com/UmutYuksel)
- Approvers: [Umut Yüksel](https://github.com/UmutYuksel)

Only files that this repository's [release workflow](.github/workflows/release.yml) builds on GitHub's own runners,
from the source code here, are signed, and each signing request is approved by hand. Changes from anyone else (pull
requests) are reviewed before they are merged. What the app sends over the network, and how to turn it off:
[Privacy](#privacy). Signing is being set up: releases made before it are unsigned. Details:
[.signpath/README.md](.signpath/README.md).

## More

- How it works, running from source, development: [docs/technical.md](docs/technical.md)
- The pack server, privacy and security in detail: [server/README.md](server/README.md)

## License

[GNU AGPL-3.0](LICENSE). The PS5 connection uses [chiaki-ng](https://github.com/streetpea/chiaki-ng)'s library.
On-PC translation: [OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT) (Helsinki-NLP, CC-BY 4.0) and
[CTranslate2](https://github.com/OpenNMT/CTranslate2). Speaker recognition:
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) and NVIDIA TitaNet. Thanks to CouchSubs for the idea of
community-built subtitle packs.

Not affiliated with Sony Interactive Entertainment or any game publisher. "PlayStation" and "PS5" are trademarks of
Sony Interactive Entertainment Inc.
