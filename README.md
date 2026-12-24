# nba_condensed

**Watch the game, not the breaks.**

nba_condensed takes a recording of a full NBA broadcast and cuts out everything that happens while the game clock is
stopped: timeouts, free throws, replays, commercials and the halftime break. It knows when to cut by reading the game
clock on the on-screen scoreboard.

It is made for people who love watching the game, not everything around it.

## Before → after

Five real games, full broadcast recordings at 1080p:

| Game      | Recording | Condensed | Shorter |
|-----------|-----------|-----------|---------|
| MIL @ PHI | 1:51:48   | 54:58     | 2.0×    |
| DET @ PHI | 2:01:08   | 55:28     | 2.2×    |
| LAL @ UTA | 2:08:22   | 55:40     | 2.3×    |
| PHI @ IND | 2:08:12   | 55:57     | 2.3×    |
| MIN @ HOU | 2:13:39   | 55:46     | 2.4×    |

Two hours of broadcast become under an hour of basketball.

## What gets cut

```
broadcast    |=== play ===|-- timeout --|=== play ===|-- free throws --|=== play ===|--- halftime ---|=== play
game clock      running       stopped       running        stopped          running        stopped         running
result       |=== kept ===|     cut     |=== kept ===|       cut        |=== kept ===|      cut       |=== kept
```

- The clock is running → kept.
- The clock is stopped → cut.
- Around every cut, 3 seconds are kept before play resumes and 2 seconds after the clock stops, so you see the
  inbound and the whistle instead of a hard jump.
- Stops shorter than 6 seconds are kept — a quick whistle is not worth a jump in the picture.

## What you need

- **Linux on x86-64** (that is what it is tested on).
- **Docker** with Docker Compose. The image is built locally and takes about 1.1 GB.
- **Time to read the clock** — once per game:
  - Intel GPU: about 12 minutes for a 2-hour game;
  - CPU only: about 40 minutes for a 2-hour game (measured on a 16-thread CPU; slower on fewer cores).
- **A video player**: [mpv](https://mpv.io) for the instant way, or any player (VLC etc.) if you make a new file.
- **Disk space** for the new file: about half the size of the recording (none with `--mpv`).

## Quick start

1. Get the code and build the image (once):

   ```
   git clone https://github.com/evgenlipin/nba_condensed.git nba_condensed
   cd nba_condensed
   docker compose build
   ```

   If Docker says permission denied, run `sudo usermod -aG docker $USER`, then log out and back in.

2. Put your recording in the `games` folder: move or copy the file there; a symlink won't work.

3. Run it in the project folder:

   ```
   ./condense
   ```

   It processes every recording in `games/` it hasn't made a file for yet and writes `output/<game>.condensed.mkv` —
   a normal video file for VLC or any other player. A file you delete after watching is not made again. To redo one
   game, name it (in quotes — recordings usually have spaces in
   their names): `./condense "games/NBA_20261104_MIN @ HOU_1080p60_SCHN.mkv"`. Starting the same game twice by
   accident is safe: the second run says it's already being processed and skips it.

   What you watch goes to the `output/` folder; the program's own working files (saved clock readings) go to
   `cache/` — you only need it to attach a file to an issue; don't delete it, or every game in `games/` will be read and
   made again. `./condense` is a shortcut for
   `docker compose run --rm analyze python -m nbacondensed`; options go after it (`./condense --help`).

**If your user id is not 1000** (check with `id -u`), tell Docker who you are, otherwise it cannot write to
`output/` and `cache/`. Run this once in the project folder:

```
printf 'UID=%s\nGID=%s\n' "$(id -u)" "$(id -g)" > .env
```

**If you have an Intel GPU** (AMD should work the same way, not tested), turn on hardware decoding — reading the
clock gets several times faster. Do this only if `ls /dev/dri` shows something; otherwise (an NVIDIA-only machine, a
virtual machine) skip this step — the container won't start with this file. NVIDIA is not supported.

```
cp docker-compose.gpu.example.yml docker-compose.override.yml
```

Then check the number in `group_add` inside `docker-compose.override.yml`: it must be the number after `x:` in
`getent group render` on your machine. If the GPU doesn't work out, the program says so and decodes on the CPU
instead. To undo, delete `docker-compose.override.yml`.

## Two ways to watch

**Any player — a new file (default).** `output/<game>.condensed.mkv` opens in VLC, on a TV or in any other player.
It is cut without re-encoding, so the picture quality is the same as the recording; it takes about half the space of
the recording — delete it once you've watched.

**mpv — instant, no new file.** Every run also writes a playlist of the kept pieces, `output/mpv/<game>.edl`; mpv
plays the original recording through it, jumping over the breaks. Add `--mpv` to skip making the new file:

```
./condense --mpv
mpv "output/mpv/NBA_20261104_MIN @ HOU_1080p60_SCHN.edl"
```

Reading the clock happens only once per game: the readings are saved in `cache/<game>.readings.csv`, so running the
same game again takes seconds plus about a minute to make the file. If a run is interrupted, the next one continues
where it stopped.

## Reading the report

A finished game prints:

```
NBA_20261104_MIN @ HOU_1080p60_SCHN:
  2:13:39 → 55:46 (2.4× shorter) ✓
  making the file (about a minute)…
  watch: "output/NBA_20261104_MIN @ HOU_1080p60_SCHN.condensed.mkv" (opens in any player)
  or in mpv, without the file: mpv "output/mpv/NBA_20261104_MIN @ HOU_1080p60_SCHN.edl"
```

- `watch:` — the file to open in VLC or any player.

- `2:13:39 → 55:46` — the length of the recording and of the condensed game.
- **✓** — the game clock adds up: everything from tip-off to the final buzzer is there.
- **⚠ the game clock doesn't add up, so part of the game may be missing** — the clock didn't add up to a full game,
  or it jumps between two kept pieces. Watching is still possible, but some play may have been cut. Please
  [open an issue](https://github.com/evgenlipin/nba_condensed/issues) and attach the report line and the file
  `cache/<game>.readings.csv` (numbers only, no video).

The report is spoiler-free: it doesn't say how many quarters or overtimes there were. `--details` shows that
(periods, overtimes, how long the clock ran) — it is a spoiler, use it after watching.

To be honest about one thing: the length of the condensed game hints at overtime by itself. A regular game comes out
at about 55 minutes; each overtime adds about 6.

## Where to get a recording

Any full-game broadcast recording with the on-screen scoreboard: your own TV or League Pass recording, a downloaded
file. The whole broadcast is fine — pre-game, halftime show and all; the program finds the game in it.

## Keeping free throws (experimental)

Some people like to watch free throws. Add `--keep-free-throws` and stoppages with free throws stay in whole, from
the foul to the last shot; timeouts and everything else are still cut:

```
./condense --keep-free-throws "games/NBA_20261104_MIN @ HOU_1080p60_SCHN.mkv"
```

The program tells free throws from other stoppages by the score going up during the stoppage, so on the first run
it reads the scoreboard around every stoppage — that adds a few minutes; later runs of the same game reuse what it
found. The score is never printed or saved. On five checked games it kept about 3 free-throw trips out of 4, and
about 1 in 10 of the stoppages it kept wasn't free throws; trips where every shot misses are always cut. The result
goes to separate files, `output/<game>.ft.condensed.mkv` and `output/mpv/<game>.ft.edl`; run without
the flag for the regular version. In the example game this made 55:46 into about 1:10.

## Options

```
--mpv                 only the playlist for mpv: instant, no new file
--keep-free-throws    experimental: keep free-throw stoppages whole (see above)
--details             spoilers: periods, overtimes, game clock
--pad-before S        seconds kept before the clock starts (default 3.0)
--pad-after S         seconds kept after the clock stops (default 2.0)
--min-gap S           stoppages shorter than this many seconds are not cut (default 6.0)
--fps F               frames per second for reading the clock; applies only to a fresh read (default 2.0)
--joints N            contact sheet of frames at N joins, for checking: cache/<game>.joints.jpg
```

Several games can be given in one command. `--help` lists everything.

## Limitations

- The scoreboard with the game clock must be in the lower part of the picture, as on US and most international
  broadcasts.
- Checked on broadcasts from ESPN, Prime Video, NBC, NBCS, Spectrum, DAZN, BTVN, GCSE and SCHN, at 1080p.
- Tested on Linux x86-64 only. macOS, Windows and ARM machines are not tested.
- Works on recorded files only — not on live streams.

## How it works

1. Finds the game clock on the scoreboard by sampling frames across the recording.
2. Reads the clock twice per second with text recognition (RapidOCR).
3. Builds the timeline of the game: when the clock ran, in which period.
4. Keeps the pieces where the clock runs, with a little margin around every cut.
5. Joins the pieces into a new file without re-encoding, and writes a playlist for mpv.

## Development

The tests run in the same Docker image and include saved clock readings, so you don't need to download a game:

```
docker compose build
docker compose run --rm analyze pytest
```

Every push and pull request runs this suite on [GitHub Actions](https://github.com/evgenlipin/nba_condensed/actions).

## License

MIT — see [LICENSE](LICENSE).
