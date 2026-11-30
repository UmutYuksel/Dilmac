# Dilmaç pack server

A Cloudflare Worker (free plan): the one place translation packs are collected and handed out.

## What it does

- **Pool (D1):** lines no pack had when someone played are sent here (`POST /v1/lines`), once per install. Only the
  English text, its normalized key and the game are stored; no IP, account or name.
- **Packs (R2):** `index.json` and `packs/<id>.json.gz`. The app downloads changed packs at start (at most every 10
  minutes) and checks them (`pc/pack_server.py`).
- **The pool job (on a maintainer's PC, not here):** reads the waiting lines with an admin token, translates them with a
  local model and publishes them as the `pool-<game>` pack (`pc/nightly.py`). Hand-made packs stay ahead of the pool
  pack: for a line, the first file wins.
- **Voice profiles:** published as `voices-<game>` (a signed pack with no lines, `"voices": {speaker: {"sum", "n"}}`).
  Players' apps send the voice summary (192 numbers, not audio) of lines whose speaker is known (`POST /v1/voices`,
  off with "Ortak havuza katkı"). The D1 table `voices` keeps one sum per game, speaker and network. The pool job takes
  a network's row only if it is close to the published profile of that character and closer than to any other, counts
  one network as at most 50 clips, and publishes `voices-pool-<game>`.
- **Clip vectors (maintainers' PCs only):** the voice vectors of saved clips, never audio (`/v1/admin/clips`), so the
  voice profiles can be rebuilt on a PC without the voice model.

## Security

- **Packs are signed by the maintainers, not by the server.** Every pack carries an Ed25519 signature over
  `dilmac-pack-v1\n<id>\n<sha256 of the .json.gz>`, made with a publisher key that never leaves its PC
  (`pc\pack-signing-key`, DPAPI). The app accepts a pack only if a key in `pack_server.PUBLISHER_KEYS` signed it (and
  checks the sha256, the unpacked size and the content's shape). Someone who gets the Cloudflare account or an admin
  token still cannot put text on anyone's TV. The server refuses unsigned uploads too.
- **The pool cannot be flooded into a pack.** A line counts once per network (HMAC of the IP with `POOL_SALT`; no IP,
  account or install id is stored). The pool job only takes lines at least two networks sent (`pool_min_sources`) or a
  maintainer's PC sent. 3000 lines a day per network, 256 KB and 200 lines per request, keys and lines checked; the pool
  job drops translations that bring links or addresses the English did not have.
- **The app's requests** are signed with a shared secret (`x-dilmac-time`, `x-dilmac-signature` =
  hex(HMAC-SHA256(APP_SECRET, METHOD + "\n" + path + "\n" + time)), ±5 min). The secret is in the app, so it only keeps
  casual callers out. HTTPS only (plain http only to 127.0.0.1 for tests). Admin calls need
  `Authorization: Bearer <admin token>`, compared in constant time; each maintainer PC has its own token (the Worker
  secret `ADMIN_TOKEN_<NAME>`), so one can be shut out without touching the others.
- **No English text goes out.** Every pack has two copies: the apps' copy is hashed (`pack.to_hashed`, `"format":
  "hashed-v1"`: the Turkish under a hash of the normalized English line, MinHash of its letter trigrams for misread
  lines) at `packs/<id>.json.gz`; the full copy with the English is at `full/<id>.json.gz`, given only with an admin
  token and signed as `<id>#full`, so it cannot pass for the apps' copy. The app secret is not in git: a release build
  gets it at build time (`pc\_build_config.py`, git-ignored).

## API

| | Path | |
|---|---|---|
| app | `GET /v1/packs` (app signature or an admin token, for all three app calls) | `{"packs":[{id,game,title,version,sha256,size,entries,updated,auto}]}` |
| app | `GET /v1/packs/:id` | the `.json.gz`, `x-pack-sha256`, `etag` (`If-None-Match` → 304) |
| app | `POST /v1/lines` | `{"game","lines":[{"key","en","track"}]}`, at most 200 lines / 256 KB; with an admin token: trusted, no daily limit |
| app | `POST /v1/voices` | `{"game","voices":[{"speaker","v":[…]}]}`, unit vectors of 64–1024 numbers, at most 50 per request and 600 per network a day |
| admin | `GET /v1/admin/voices?game=` | `{"voices":[{game,speaker,source,n,sum}]}` |
| admin | `GET /v1/admin/lines?game=&after=&limit=&state=&min_sources=` | waiting lines (state 0) sent by `min_sources` networks (default 2) or trusted |
| admin | `POST /v1/admin/lines/state` | `{"ids":[…],"state":1\|2}` in a pack / junk |
| admin | `POST /v1/admin/clips` | `{"game","clips":[{file,key,en,time,speaker,label,voice_speaker,similarity,loudness,pitch,end,vec_long,vec_live}]}`, unit vectors of 64–1024 numbers (one may be null), at most 50 per request / 1 MB; a known (game, file) is ignored |
| admin | `GET /v1/admin/clips?game=&after=&limit=` | `{"clips":[…],"next"}` oldest first, at most 500 per page |
| admin | `PUT /v1/admin/packs/:id` | body: `.json.gz`; headers `x-pack-game`, `x-pack-title` (percent-encoded), `x-pack-entries`, `x-pack-auto`, `x-pack-key`, `x-pack-signature` (required) |
| admin | `GET /v1/admin/packs/:id/full` | the full copy (`x-pack-variant: full` on the PUT uploads it, after the apps' copy) |
| admin | `DELETE /v1/admin/packs/:id` | both copies |

## Running your own

Node.js is needed for Cloudflare's `wrangler` tool (`npm install` in this folder installs the pinned version).

1. Create a free account at https://dash.cloudflare.com and sign in here: `npx wrangler login`. R2 must be turned on
   once in the dashboard.
2. Create the database and the bucket; put the `database_id` it prints into `wrangler.toml`:
   ```powershell
   npx wrangler d1 create dilmac-pool
   npx wrangler r2 bucket create dilmac-packs
   npx wrangler d1 execute dilmac-pool --remote --file=schema.sql
   ```
3. `npx wrangler deploy` prints the address (`https://dilmac.<account>.workers.dev`); set it as
   `pack_server.DEFAULT_URL` (or `"pack_server"` in `pc\config.json`).
4. Two random secrets: `npx wrangler secret put APP_SECRET` and `npx wrangler secret put POOL_SALT`. The app secret
   stays out of git: `"pack_secret"` in `pc\config.json` (encrypted on first start), or put into the build.
5. A maintainer PC's admin token: `py pc\pack_tool.py admin-token <NAME>` makes it, uploads it as `ADMIN_TOKEN_<NAME>`
   and stores it in that PC's `config.json` (DPAPI); it is never printed.
6. A publisher key: `py pc\pack_tool.py keygen`, and add its public line to `pack_server.PUBLISHER_KEYS`. Publish a
   pack with `py pc\pack_tool.py publish <name>`.
7. The pool job: `py pc\nightly.py --install-nightly` on a PC with a local model (Ollama) registers a Windows task that
   runs every 10 minutes; `py pc\nightly.py` runs it once.

## Development

```powershell
npm install
npm test          # the Worker in wrangler's local mode (workerd + local D1/R2), driven over HTTP
npm run dev       # local server; secrets from .dev.vars (APP_SECRET=…, ADMIN_TOKEN_<NAME>=…, 32+ chars)
```

`pc\tests\test_pool_e2e.py` runs the whole chain against the local Worker: app queue → pool → pool job (OPUS-MT) →
pool pack → another PC downloads and uses it.
