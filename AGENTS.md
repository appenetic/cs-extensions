# AGENTS.md: CoilShift packages that spare the car's flash and CPU

Rules for anyone writing or changing a CoilShift package, people and coding
agents alike. Every number below was measured on one car: a Model Y with an
x86_64 MCU on firmware 2026.32.7 and about 30 packages installed, parked, in
December 2026. Firmware and CoilShift change, so measure again before you rely
on a number.

## Why

- The MCU stores everything on flash, and flash wears out with every write.
  `$CSDK_STATE` and CoilShift's package store live on `/var`, a small SLC
  partition of about 770 MB (ext4). CoilShift's own client state lives on the
  big TLC partition, whose cells take far fewer writes.
- A write costs more than its bytes. ext4 writes whole 4 KB blocks plus journal
  and metadata, and fsync or rename pushes them out at once. So a 100-byte file
  saved every minute means 1,440 block writes a day, plus journal commits.
- The car is meant to run for years, so this adds up per package and per car.
  On the CPU side, it runs about 1,300 processes, and QtCar and the UI come
  first. A package that has nothing to do should cost next to nothing.

## Rules

1. **Report `PUT /v1/status` only when its state or reason changed.** The
   daemon rewrites its whole state file for every status call, even an
   identical one (see below). If a call fails, send it again on the next
   change check.
2. **Write to `$CSDK_STATE` only when the bytes changed, and know the
   worst-case rate.**
   - Keep in memory what you last wrote; at start, take it from the file.
     Compare before every write.
   - Replace the file atomically: write a temp file in the same directory,
     then rename it.
   - Only fsync data you cannot get back.
3. **Batch durable data that changes all the time.**
   - Save when something meaningful happens: a session starts or ends, the
     car arrives or leaves.
   - Between those events, save at most every few minutes, and once more on
     SIGTERM.
   - Make a crash cheap: on restart, recompute the gap from a counter the car
     keeps, rather than saving every tick.
4. **Put caches, logs, traces and diagnostics in `$CSDK_RUN` (tmpfs), and
   bound them.** If a new version moves such files out of `$CSDK_STATE`, delete
   the old copies there once. Removing a file that no longer exists writes
   nothing.
5. **Don't write to flash for bookkeeping.** That means no `touch`/`utime` for
   LRU order, no "last seen" stamps, and no rewriting a file with the same
   content.
6. **Expect hooks to run again on every boot.** An `apply` hook with `rerun`
   runs at every start of the car and on every update. Build what it produces
   in `$CSDK_RUN`, compare it with `cmp -s` to what you keep, and replace only
   on a difference.
7. **Let idle mean idle.** Don't run fast timers while nothing is shown; let an
   event wake you instead, such as a page opening or a stream value. One idle
   Go service with a 50 ms ticker made about 800,000 write syscalls a day.
8. **Don't walk `/proc` in a loop.** Reading the name of all 1,275 processes
   every 3 s cost about 850 reads a second (73 million a day) and 0.6 % of a
   core. Cache the result per PID and read only new PIDs. Re-check all of them
   rarely, because a process can exec into something else.
9. **Read values at the rate they change.**
   - GET calls write nothing, but each one costs daemon CPU.
   - For values that change rarely, use `?watch=1` streams. A package gets up
     to 4, and changes arrive about 1.6 s late.
   - Poll fast only while a UI is actually showing the value.
10. **Log events, not ticks.** Service logs appear to be kept on flash: there
    is a sealed log directory per service under `client-state/logs/`. Treat
    `POST /v1/log` the same way.

## Where things live (measured)

| Variable | Path on the car | Medium | Use it for |
| --- | --- | --- | --- |
| `$CSDK_STATE` | `/var/lib/coilshift/state/<id>` | flash (`/var`, SLC) | only what must survive a reboot |
| `$CSDK_RUN` | `/run/coilshift/pkgs/<id>` | tmpfs (RAM) | caches, logs, sockets, scratch |
| `$CSDK_UI_DIR` | `/opt/games/run/tidk/ext/<id>` | tmpfs | UI templates and models |
| `$CSDK_SETTINGS` | `$CSDK_RUN/settings` | tmpfs | read only |

The daemon's client state is at `/var/lib/mcu-root-utils/ssp/client-state/`
on the TLC partition. `/run` had 3.6 GB free. tmpfs survives the car's sleep
(the MCU stayed up for days) but not a reboot.

## What the daemon writes on your behalf (measured)

- **Every `PUT /v1/status` rewrites `client-state/state.json` in full,** 414 KB
  on the test car (it grows with the number of packages). We sent three
  identical status PUTs in a row and got three rewrites. A package that
  reported "ok" every 11 s therefore caused about 7,900 rewrites a day, roughly
  3.3 GB. Going by its code, the same package cost the same when installed but
  switched off, because it reported "disabled" every 10 s.
- **GET calls caused no writes.** 236 calls to `GET /v1/dv/...` in 60 s left
  the rewrite count where it was without them: 9 a minute, from other
  packages.
- **Other calls that change daemon state were not measured:** binds, tiles,
  `web/app`, `ui/card`, `restarts`. Assume each one writes, and make it only
  when something changed.

## Measure before you release

Run this script on the car over SSH; it only reads:
`ssh … 'bash -s 300 <your package id>' < flashcheck.sh`. For 5 minutes it
prints, for every process (or only those whose command line matches the
filter): the bytes it caused to be written to storage per day, its write
calls per day, and its CPU in percent of one core. It also prints what `/var`
and the daemon's state file saw. If `/var` is not a device-mapper volume on
your MCU, the `/var` line reads 0 KB. The car has bash 3.2 and BusyBox: no
`declare -A`, no `join`, no `date +%N`.

```bash
#!/bin/bash
# flashcheck.sh [seconds] [filter] - read-only. For every process: bytes it
# caused to be written to storage, write calls and CPU over the window; then
# what the /var partition and the daemon's state file saw. Bash 3.2 + BusyBox.
win=${1:-300} filter=${2:-.}
snap() {
    for p in /proc/[0-9]*; do
        [ -r $p/io ] || continue
        io=$(awk '/^write_bytes:/{b=$2} /^syscw:/{w=$2} END{print b+0, w+0}' $p/io 2>/dev/null) || continue
        echo "${p#/proc/} $io $(awk '{print $14+$15}' $p/stat 2>/dev/null) $(tr '\0' ' ' < $p/cmdline 2>/dev/null | cut -c1-70)"
    done
}
dev=$(awk '$2 == "/var" {print $1}' /proc/mounts | head -1)
blk=""
for d in /sys/block/dm-* /sys/block/mmcblk*; do
    [ "$(cat $d/dm/name 2>/dev/null)" = "${dev##*/}" ] && blk=$d
done
state=/var/lib/mcu-root-utils/ssp/client-state/state.json
sectors() { [ -n "$blk" ] && awk '{print $7}' $blk/stat || echo 0; }
tmp=${TMPDIR:-/tmp}/flashcheck.$$
snap > $tmp.0; s0=$(sectors); m0=$(stat -c %y $state 2>/dev/null)
n=0 end=$(( $(date +%s) + win ))
while [ "$(date +%s)" -lt "$end" ]; do
    sleep 1
    m=$(stat -c %y $state 2>/dev/null)
    [ "$m" != "$m0" ] && n=$((n + 1)) && m0=$m
done
snap > $tmp.1; s1=$(sectors)
echo "window ${win}s; /var ($dev): $(( (s1 - s0) / 2 )) KB written;" \
    "daemon state.json ($(stat -c %s $state 2>/dev/null) B) rewritten $n times"
echo "     KB/day  writes/day   CPU%  process"
awk -v win="$win" -v filter="$filter" -v self=$$ '
    NR == FNR { wb[$1] = $2; sw[$1] = $3; cpu[$1] = $4; next }
    ($1 in wb) && $1 != self {
        name = $5; for (i = 6; i <= NF; i++) name = name " " $i
        if (name !~ filter) next
        d = 86400 / win
        b = ($2 - wb[$1]) * d / 1024; w = ($3 - sw[$1]) * d; c = ($4 - cpu[$1]) / win
        if (b > 0 || w > 0 || c >= 0.05) printf "%11.0f %11.0f %6.2f  %s (%s)\n", b, w, c, name, $1
    }' $tmp.0 $tmp.1 | sort -nr | head -30
rm -f $tmp.0 $tmp.1
```

How to read the output:

- **KB/day** comes from `write_bytes` in `/proc/<pid>/io`. That counts what a
  process sends to storage, but not the daemon's writes made on its behalf;
  for those, look at the state file line.
- **writes/day** counts write syscalls. Sockets and pipes count too, so idle
  timers and API calls show up here.
- **CPU%** is utime + stime from `/proc/<pid>/stat`, in percent of one core.
- To find out which of your calls make the daemon rewrite its state, sample
  your process's `syscw` and the state file's mtime every 20 ms. Use
  `/proc/uptime` for the timestamps, because BusyBox `date` has no `%N`.

Before a release, check all of these:

- [ ] Parked, the UI closed, 5 minutes: your processes write 0 KB, CPU is near
  zero, and the state file is not rewritten after your calls.
- [ ] Every `PUT /v1/status` sits behind a "did it change?" check.
- [ ] Every write to `$CSDK_STATE` sits behind a "did the bytes change?" check
  and has a known worst-case rate.
- [ ] Caches and logs are in `$CSDK_RUN` and bounded.
- [ ] No timer runs faster than 1 s while nothing is shown, and no loop walks
  `/proc` in full.
- [ ] Running `apply` twice in a row writes nothing the second time; compare
  inode and mtime to check.
- [ ] A test fails when an unchanged status or an unchanged file write comes
  back.

## What we found in our own packages (2026-12-01, parked, 5 minutes)

None of our services wrote a single byte to flash themselves. The costs were
indirect, or came while driving:

- **Home Assistant Bridge alpha.19** sent its status every cycle, so the
  daemon rewrote 414 KB about every 11 s (roughly 3.3 GB a day). While
  charging, it also saved its energy ledger every minute. Fixed in alpha.20
  (rules 1 to 3).
- **Quiet View alpha.34**
  - Its loop ran a 50 ms tick even with the app closed, and it walked
    `/proc` every 3 s. It used 0.85 % CPU with 75 million read calls a day.
  - While driving with the app open, it wrote a diagnostic log line every
    second and its map tiles to `$CSDK_STATE`.
  - Its `apply` hook rewrote the tile definition at every boot.
  - Fixed in alpha.35 (rules 4 to 8).
- **Claude Code alpha.26** walked `/proc` every 3 s in its web service: 0.63 %
  CPU and 73 million read calls a day. Fixed in alpha.27 (rule 8).

After the update we measured the same way: parked, apps closed, with the
binaries hash-checked against the release and the window started 2 minutes
after the restart.

| | Before | After |
| --- | --- | --- |
| Bridge cycles followed by a state file rewrite (within 0.3 s) | 7 of 7 | 0 of 27 |
| CPU, all four services | 1.71 % | 0.60 % |
| CPU, Quiet View | 0.85 % | 0.19 % |
| CPU, Claude Code web | 0.63 % | 0.17 % |
| Read calls a day, Quiet View and Claude Code web | 148 M | 8.9 M |
| Write calls a day, Quiet View with the app closed | 799 K | 61 K |
| Daemon `write_bytes` a day, whole car | 15.3 GB | 12.5 GB |
| Bytes the four services wrote to flash | 0 | 0 |

Two notes on method:

- **Count your effect by your own events, not by whole-car totals.** The other
  packages keep the daemon busy too. After the update its rewrite rate was 3.2
  a minute in one 75 s trace and 5.0 in a 5-minute trace. What showed our fix
  was whether a rewrite followed the bridge's own cycles.
- **Check what is left on flash after an upgrade.** On the car, the old turns
  log and map tiles were gone from `$CSDK_STATE` after the update. The energy
  ledger also kept its timestamp through the restart, where alpha.19 would have
  rewritten it.
