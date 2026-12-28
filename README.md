# nba_condensed

**Watch the game, not the breaks.**

Turn a full NBA broadcast into about an hour of basketball. nba_condensed reads the game clock on the scoreboard and
cuts timeouts, free throws, replays, commercials and the halftime break. It works on recorded video files with Docker
on Linux.

## Before → after

| Game      | Recording | Condensed | Shorter |
|-----------|-----------|-----------|---------|
| MIL @ PHI | 1:51:48   | 54:58     | 2.0×    |
| DET @ PHI | 2:01:08   | 55:28     | 2.2×    |
| LAL @ UTA | 2:08:22   | 55:40     | 2.3×    |
| PHI @ IND | 2:08:12   | 55:57     | 2.3×    |
| MIN @ HOU | 2:13:39   | 55:46     | 2.4×    |

## Quick start

You need **Linux x86-64**, **Docker with Docker Compose** and about **1.1 GB** for the image.

1. Clone and build:

   ```
   git clone https://github.com/evgenlipin/nba_condensed.git nba_condensed
   cd nba_condensed
   docker compose build
   ```

2. Put a full-game recording in `games/` (a regular file, not a symlink). Your own TV or League Pass recording or a
   downloaded file works; pre-game and halftime content is fine.

3. Run:

   ```
   ./condense
   ```

   Every new recording gets a normal video file, `output/<game>.condensed.mkv`, for VLC, a TV or any other player.
   It has the original picture quality and takes about half the space. Clock readings are cached in `cache/`, so later
   runs are fast; don't delete it, or every game will be read and made again. To redo one game, pass its quoted
   filename: `./condense "games/<game>.mkv"`.

If `id -u` prints something other than `1000`, or you want GPU decoding, open **GPU and file permissions** below.

### Watch instantly with mpv

```
./condense --mpv
mpv "output/mpv/<game>.edl"
```

This writes only a playlist for [mpv](https://mpv.io), without making a new video file. Keep the original recording:
mpv reads it and jumps over the breaks.

<details>
<summary><strong>GPU and file permissions</strong></summary>

If your user id is not 1000, run this once so Docker can write to `output/` and `cache/`:

```
printf 'UID=%s\nGID=%s\n' "$(id -u)" "$(id -g)" > .env
```

For Intel GPU decoding (AMD should also work, but is untested), check that `ls /dev/dri` shows a device, then run:

```
cp docker-compose.gpu.example.yml docker-compose.override.yml
getent group render
```

In `docker-compose.override.yml`, replace the `group_add` number with the number after `x:` in the `getent` output.
If GPU decoding fails, the program falls back to CPU. NVIDIA is not supported.

Reading a two-hour game takes about 12 minutes on an Intel GPU or 40 minutes on a 16-thread CPU. Only the first run
needs this reading; later runs reuse the cache.

</details>

## What gets cut

- Clock running → play stays.
- Clock stopped → timeouts, free throws, replays, commercials and halftime are cut.
- Three seconds before play resumes and two seconds after the whistle stay, so cuts do not feel abrupt.
- Stops shorter than six seconds stay.

## Reading the report

```
condensed: 55:46 ✓
```

**✓** means the game clock adds up. **⚠** means part of the game may be missing: watching is still possible, but
please [open an issue](https://github.com/evgenlipin/nba_condensed/issues) with the report line and
`cache/<game>.readings.csv` (numbers only, no video). `--details` shows the source duration, compression ratio, periods,
overtimes and other spoilers.

## Keeping free throws (experimental)

```
./condense --keep-free-throws "games/<game>.mkv"
```

This keeps whole free-throw stoppages in separate `.ft.condensed.mkv` and `.ft.edl` files. On five checked games it
kept about 3 free-throw trips out of 4; about 1 in 10 kept stoppages was something else. Trips where every shot
misses are always cut.

<details>
<summary><strong>Advanced options</strong></summary>

```
--mpv                 only the mpv playlist, no new video file
--keep-free-throws    experimental: keep free-throw stoppages whole
--details             spoilers: periods, overtimes, game clock
--pad-before S        seconds kept before the clock starts (default 3.0)
--pad-after S         seconds kept after the clock stops (default 2.0)
--min-gap S           stops shorter than this are kept (default 6.0)
--fps F               clock readings per second on a fresh read (default 2.0)
--joints N            contact sheet at N joins: cache/<game>.joints.jpg
```

Several games can be given in one command. `./condense --help` lists everything.

</details>

## Limitations

- The scoreboard with the game clock must be in the lower part of the picture.
- Checked on ESPN, Prime Video, NBC, NBCS, Spectrum, DAZN, BTVN, GCSE and SCHN broadcasts at 1080p.
- Tested on Linux x86-64 only; macOS, Windows and ARM are untested.
- Recorded files only, not live streams.

## How it works

Finds the scoreboard → reads the clock twice per second with RapidOCR → builds the game timeline → joins the pieces
where the clock runs, without re-encoding.

## Development

```
docker compose build
docker compose run --rm analyze pytest
```

Tests include saved clock readings, so no game download is needed. They run on
[GitHub Actions](https://github.com/evgenlipin/nba_condensed/actions) for every push and pull request.

## License

MIT — see [LICENSE](LICENSE).
