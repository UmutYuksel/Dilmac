# Dilmaç: how it works

**English** · [Back to the README](../README.md)

For developers and the curious. Using the app is explained in the [README](../README.md).

```
PS5 ──HDMI──> TV (you play here)
 │                        ▲
 │                        │ Wi-Fi: the Turkish text, drawn over the game (the TV app)
 └──picture──> PC: reads the subtitle (Windows OCR) → translates → sends it to the TV
```

The PC takes the picture straight from the PS5 (Remote Play protocol, through
[chiaki-ng](https://github.com/streetpea/chiaki-ng)'s library) or from the official PS Remote Play window. Nothing in
the pipeline is tied to one game; what is known about a game lives in its glossary (`pc/glossary/*.json`) and its
packs.

## Parts

| Part | Module | What it does |
|---|---|---|
| Capture | `subtitler.py`, `ps5_direct.py` | the direct PS5 stream (H.264 decoded with PyAV) or the Remote Play window (PrintWindow) |
| Subtitle area | `autoregion.py` | finds where the subtitles are while playing (below) |
| Reading | `ocr.py` | Windows OCR on two preparations (raw / white text with a dark shadow), picks the more English-looking read, sorts rows into speech / objective / dropped, splits overlapping subtitles |
| Timing | `stabilizer.py` | when a line is stable enough to translate, when it was corrected, when it is gone |
| Translation | `translation.py`, `pack.py` | game pack first, then a per-sentence cache, then the engine with the game's glossary and similar pack lines as examples |
| Voice | `audio.py` | game audio from the direct stream, a clip per line, speaker profiles, cosine match |
| TV | `tv/` (Android), `tv-web/` (LG, Samsung) | draws the Turkish text over the game |
| GUI | `gui.py`, `gui_web.py`, `ui/`, `checks.py` | HTML in a WebView2 window (pywebview): setup wizard, main screen, settings; `gui_tk.py` is the Tkinter fallback |
| Packs | `pack_server.py`, `nightly.py`, `pack_tool.py`, `server/` | the pack server, the pool job, the pack tools |

## Reading the subtitles

- **Subtitle area** (`autoregion.py`, `"region_mode": "auto"`): reading starts on a wide band of the lower picture.
  After a few clean, centered subtitles the band's top comes down to just above the highest one, with room for two more
  rows; the bottom never moves up, so objective text below the subtitles is never cut. A subtitle reaching the top edge
  widens the band at once, so does a long quiet spell. The band only narrows on a frame with no text. The learned band
  is kept per game (`regions.json`). A game whose subtitles never start above some height (the glossary's
  `speech_top`, 0.68 for GTA VI) never has the band reach higher, not even after a quiet spell. `"region_mode":
  "manual"` uses the area drawn in the settings instead.
- **Two preparations** (`ocr.py`): the area is read as it is; if that is not clean English it is read once more with
  only "white text + a dark shadow" pixels kept, and the more English-looking read wins. That works on bright
  backgrounds (sky, a white shirt). Turkish text (PS5 menus and notifications) is never translated.
- **Rows** (`ocr.classify`, the glossary's `screen` section): when a game's layout is known, a row whose center is not
  at the picture's center is dropped (phone messages, signs, button hints) and a centered row below `objective_y` is
  objective text, translated and shown apart. HUD text is dropped too: a speech row above `speech_top`, and with
  `caps_hud` a row in capitals ("HAND OVER BAG"; also "e HAND OVER BAG" without punctuation, the button's icon read
  as a lower-case letter). GTA VI shows such prompts in the middle of the picture, centered like a subtitle.
  Without a layout, short rows stuck to the area's edge are dropped.
- **Overlapping subtitles** (`ocr.split_into_blocks`, `subtitler.process_blocks`): some games stack a few subtitles
  (a passer-by shouting while someone talks). The wrapped rows of one subtitle sit closer together than separate
  subtitles; the threshold is the glossary's `block_step`. A row starting with a speaker name always starts a new
  subtitle; a row that continues the one above (lower-case start, or the row above stops mid-sentence) stays with it a
  little past the threshold, and rows already tracked as one line stay together. Each subtitle is tracked, translated
  and shown in its own box.
- **Stabilizer** (`stabilizer.py`): a clean line ending in punctuation is translated on its first frame. Half-faded
  reads are not translated, different reads of the same line are not translated again, nor is a piece of it (one of
  its rows missed for a frame), a growing line only sends its new sentence, a better read corrects the translation
  once. A new line with nothing to show (skipped) takes the previous translation off the TV.

## Translating

- **Order:** the glossary's ready lines, then the game pack, then the per-sentence cache (`translation-cache.json`),
  then the engine. Engines: OPUS-MT on the CPU (CTranslate2), a local model through Ollama, Gemini, Google Translate as
  the fallback.
- **The prompt** gets the game's name, the names to keep and the terms that occur in the line (glossary), the last
  three lines for context, and the three most similar pack lines as examples, so a small model picks up the game's
  tone.
- **Speaker names** the game writes before a line ("JASON:", or a colored name OCR misreads as "Jåson:") are split
  off, mapped to the known characters, kept untranslated, and used as the line's speaker.
- **Glossary** (`pc/glossary/<game>.json`): `keep` (names), `aliases` (other names of the game), `nicknames`,
  `address_terms` and `terms` (preferred Turkish), `lines` (ready translations, e.g. WASTED → ÖLDÜN), `screen` (the
  layout thresholds) and `colors` (speaker colors). A new game works without one; a glossary makes it better.

## Packs

- **Hand-made packs** (`pc/packs/<game>.json`, a private repo): lines seen while playing, translated once with the
  scene's context and labeled with their speaker. `pack_tool.py pending` lists the lines no pack has yet, scene by
  scene; `pack_tool.py add` merges a translated file; `pack_tool.py publish` signs and uploads.
- **The pool:** lines no pack had are sent to the pack server (only the English text and the game). A pool job
  (`nightly.py`) translates them every 10 minutes with a local model and publishes the `pool-<game>` pack; the
  hand-made pack wins over it.
- **No English text is published.** Game subtitles belong to their publishers. The server and the exe give the apps
  hashed copies only (`pack.to_hashed`): the Turkish lines under a hash of the normalized English, plus a MinHash of
  its letter trigrams so lines with a misread letter or two are still found. Hashed lines give the model no prompt
  examples.

The pack server, its API and its security: [server/README.md](../server/README.md).

## Speaker colors and voices

- The pack labels a line's speaker; on the TV the text takes that speaker's color from the glossary's `colors`
  (main characters their own color, other characters yellow, pedestrians and police gray). Unlabeled lines stay white.
- **Voice** (`audio.py`, direct connection only): a mono 16 kHz clip of every new line is saved, and after 1.6 s its
  voice vector (NVIDIA TitaNet-small through sherpa-onnx) is compared with the characters' profiles; a close enough
  match colors the box. Profiles are learned from lines whose speaker is known; `voice_tool.py profile` rebuilds them
  and `voice_tool.py validate` measures them. The model (`nemo_en_titanet_small.onnx`, 40 MB) is downloaded by the
  release build; without it voice recognition stays off.

## TV apps

- **Android / Google TV** (`tv/`): an overlay service listening on TCP 8787; installed over adb from the app.
- **LG webOS and Samsung Tizen** (`tv-web/`): these TVs do not let apps draw over the HDMI input, so the app stays in
  front, shows the PS5's HDMI input inside itself and draws the subtitles above it; it connects to the PC (port 8788).
  The PC builds, signs and installs the package (LG: developer mode over SSH; Samsung: certificates for that TV).

The protocol is one JSON object per line, for example:

```json
{"type": "show", "id": "speech", "text": "Hadi gidelim.", "ttl": 10, "box": [0.33, 0.886, 0.34, 0.029],
 "lineh": 0.0296, "opacity": 0.9, "color": "#8CCBFF", "fade_ms": 180, "new": true, "old_secs": 3}
```

## Running from source

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~en-US~0.0.1.0"   # English OCR, in an administrator PowerShell
py -m pip install -r pc\requirements.txt
py pc\gui.py                                                         # the app
```

Useful commands:

- `py pc\subtitler.py --image frame.png`: reads a screenshot (no PS5 needed).
- `py pc\subtitler.py --translate "Dude, where are you?"`: translates one line.
- `py pc\subtitler.py --tv-test "Merhaba"`: sends a test caption to the TV.
- `"save_frames": true` in `config.json`: every translated line's area image goes to `frames\` with its reads and
  timings, for OCR tuning. The log is `log.txt`.

## Development

```powershell
py -m unittest discover -s pc\tests        # no PS5 or TV needed
py pc\build_exe.py                          # one-file Dilmac.exe (PyInstaller)
.\tv\build.ps1                              # the Android TV APK without Gradle (Android SDK + JDK 17)
```

Releases build themselves: every push to `main` that touches the Windows app runs `.github/workflows/release.yml`,
which builds the chiaki bridge, the TV app, `Dilmac.exe` and the setup on a GitHub Windows runner and publishes a
release with `latest.json`. The app (`pc/updater.py`) checks it at start and every few hours; one click downloads,
checks the SHA-256, installs and restarts.

The chiaki bridge (`pc\chiaki_bridge\bridge.c`) is built in an MSYS2 UCRT64 shell:

```bash
bash pc/chiaki_bridge/build.sh <chiaki-ng source> <build dir> pc/chiaki_bridge/bin
```

The Mac and iPhone apps are in `ios/` ([ios/README.md](../ios/README.md)).

## Adding a game

1. Play it with any game name: lines are translated live and go to the pool, so its pack starts to grow.
2. For better results add `pc/glossary/<game>.json`: the names to keep, the game's other names, its terms. Measure
   its `screen` values (subtitle center tolerance, objective line, row step) from saved frames if the game needs them.
