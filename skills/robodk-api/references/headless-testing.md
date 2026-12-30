# Running RoboDK headless

Two distinct use cases share the same underlying flags: (A) quickly verifying a script against a
real RoboDK instance while developing, and (B) running RoboDK unattended on a server/CI/container
with no display. Both go through the same `-NOUI`/`-SKIPINI`/license mechanism — the difference
is just where you're launching from. Taking screenshots or simulated-camera images on a Linux
machine with no screen is a third case, (C): it needs RoboDK's window on a virtual display, and
none of the `-NOUI` setups can do it.

## Rule: never launch the executable/`.app` path yourself

No `open -a RoboDK.app`, no `subprocess`/`os.system` on `getPathRoboDK()`'s path, no polling for
port 20500 in a loop. Always let `Robolink(args=[...])` launch RoboDK — including when debugging
something that looks launch-related (a licensing error, a slow start, ...). If RoboDK is
installed, plain `Robolink()` already auto-launches it from `getPathRoboDK()`.

## (A) Quick script verification — the `ROBODK_AI` environment variable

```python
from robodk import robolink

with robolink.Robolink() as RDK:
    # ... exercise the script against RDK ...
    pass
```

Set `ROBODK_AI=noui` in the process environment before running this script — bash:
`ROBODK_AI=noui python script.py`; PowerShell: `$env:ROBODK_AI = "noui"; python script.py`.
`Robolink.__init__` reads `ROBODK_AI` and fills in `["-NOUI", "-NEWINSTANCE", "-SKIPCOM_ALL",
"-SKIPINI", "-Settings=LicenseLoad", "-EXIT_LAST_COM", "-API_NODELAY"]` automatically — only args not already
present in an explicit `args=[...]` are added, so passing `args=[...]` yourself still takes
precedence for anything you need to override.

**Prefer `ROBODK_AI` over hardcoding these args in the script.** The script body above is
identical whether it's being run headlessly for verification or normally by the end user — unset
`ROBODK_AI` and it's a plain windowed `Robolink()` that attaches to whatever is already open.
Don't branch script logic on headlessness, and don't write `args=["-NEWINSTANCE", "-NOUI", ...]`
by hand anymore; set the environment variable instead.

What that profile means, flag by flag:

- `-NOUI` — run without an OpenGL window.
- `-NEWINSTANCE` — force a fresh instance (won't attach to one already open). Also what gates
  `Robolink.__exit__` into calling `CloseRoboDK()` on `with`-block exit, so this profile
  self-cleans; `Robolink.__init__` moves it to the front of the argument list itself if it isn't
  already there, so you never need to order it manually.
- `-SKIPCOM_ALL` — do not report the start and the end of the session to RoboDK's server.
  **Every RoboDK started by an agent, a test or CI gets it**: automated runs start and close
  RoboDK many times, and each one was reported. Its place among the arguments does not matter.
  Closing is also faster and safer with it. Measured on macOS,
  RoboDK 6.2.6 (2026-12-30), a hidden RoboDK started and closed at once, 5 times each way:

  | | Start | Close | Crashed on close |
  |---|---|---|---|
  | with `-SKIPCOM_ALL` | 0.4 to 0.6 s | 0.03 to 0.07 s | 0 of 5 |
  | without | 0.5 s | 0.9 s (0.2 s when it crashed) | 2 of 5 |

  API calls take the same time either way. RoboDK's console confirms the option with
  `-SKIPCOM_ALL:"Done"`; a RoboDK that does not know it prints `"Invalid"` and starts as usual.
- `-SKIPINI` — skip the user's saved settings for a faster/cleaner startup.
- `-Settings=LicenseLoad` — load the already-activated license despite `-SKIPINI` skipping the
  rest of the user's settings.
- `-EXIT_LAST_COM` — close RoboDK automatically once the last API client disconnects. It does
  cover a script that dies: a hard-killed script left no RoboDK behind on Windows (RoboDK 6.0.0)
  or on macOS (RoboDK 6.2.2, gone within a second). **What it cannot cover is a script that never
  ends.** Written without the `with` form, a script that raises an exception does not exit — the
  thread relaying RoboDK's console output keeps it alive — so its connection stays open and
  RoboDK keeps running beside it. That is the "orphaned instance" earlier versions of this file
  blamed on the flag. `with robolink.Robolink() as RDK:` closes RoboDK even when the body raises,
  which is why it is the form to use. Before assuming a prior run's instance is gone, check for
  leftover processes (e.g. `ps aux | grep '[R]oboDK.*-NOUI'` on macOS/Linux) and close any that
  turn up.
- `-API_NODELAY` — set `TCP_NODELAY` on the API socket at connect time (`robolink.py` reads this
  flag into `self.NODELAY` before opening the socket). Disables Nagle's algorithm, trading a
  little extra resource use for lower per-call latency; the gain is most noticeable when the API
  client is on a different machine from RoboDK, but there's no real downside for a local
  connection either.

### Need a screenshot? Use `ROBODK_AI=snapshot` instead

`-NOUI` disables real rendering at startup, not just window visibility — a screenshot taken
against a `ROBODK_AI=noui` instance comes out blank, and a post-connect `setWindowState()` call
does not recover rendering on an already-running `-NOUI` instance either. Set `ROBODK_AI=snapshot`
instead: same profile as above, but `-HIDDEN` in place of `-NOUI`, plus `-NOSPLASH` so the startup
splash screen doesn't flash visibly before the hidden state takes effect. The script itself still
doesn't change — only the environment variable value does.

**`-HIDDEN` rendering is platform-dependent.** On macOS it keeps real rendering with the window
merely not shown (verified). **On Windows it does not** —
verified on Windows 11 + RoboDK 6.0.0.26413, `Command('Snapshot', path)` against a `-HIDDEN`
instance produces a 120-byte blank PNG at both 0.5 s and 3 s after `Render(True)` (not a timing
issue), while the same station rendered from a visible window produces a real 118 KB image. On
Windows, take screenshots from a visible instance instead:
`args=["-NEWINSTANCE", "-SKIPCOM_ALL"]`, `setWindowState(WINDOWSTATE_MAXIMIZED)`, `Render(True)`,
`Command('FitAll')`, then snapshot. **On Linux** `-HIDDEN` needs an X display and renders a
3D view of only 84x84 until the window is shown through the API — see (C) below.

Two more observations on macOS (RoboDK 6.2.2, instance launched with `-NEWINSTANCE -SKIPINI` plus
the flag under test), both about size rather than whether anything renders:

- With `-HIDDEN` the 3D view was 200x200, and `Command('SetSize3D', '1280x720')` returned `OK`
  and changed nothing. **It does work after the window has been shown once** (RoboDK 6.2.6,
  2026-12): `RDK.setWindowState(robolink.WINDOWSTATE_MINIMIZED)`, wait a second,
  `RDK.Command('SetSize3D', '1440x810')`, `RDK.setWindowState(robolink.WINDOWSTATE_HIDDEN)`.
  `Command('Snapshot', path)` then gives that size, doubled on a Retina display. A whole video
  was filmed this way at 1920x1080. With `-NOUI`, `Command('Snapshot', path)` did return a real render there —
  unlike on Linux — at a fixed 640x480 points (1280x960 pixels on a Retina display), again with
  `SetSize3D` ignored. Don't build on the `-NOUI` case; it is not what the other platforms do.
- A simulated camera created with `SNAPSHOT=WxH` gave a real image of exactly that size in both
  modes (640x480 and 1920x1080, one snapshot per camera, taken a second after creating it), so it
  is the way to get a chosen size from a hidden instance on macOS. Creating the camera put one
  small window (about 100 pixels wide) on screen even though the main window stayed hidden.

Traps of a hidden instance on macOS, each of which cost time (RoboDK 6.2.6, 2026-12):

- **A black camera picture means the screen is off.** RoboDK draws nothing while the display
  sleeps (a locked screen is fine). Keep the computer awake (`caffeinate -dis`) and take the
  picture again when it comes back black.
- **Draw the 3D view once before adding a simulated camera** (`Command('Snapshot', file)` will
  do). The recorder of that video needed this before its camera gave pictures.
- **One hidden instance takes pictures at a time.** With two of them taking pictures at once,
  one got black pictures.
- **After a RoboDK that did not close well**, macOS asks at the next start whether to open its
  windows again, and a hidden RoboDK waits for that answer for ever. Start it with
  `Robolink(args=["-ApplePersistenceIgnoreState", "YES"])` and it does not ask.
- **The depth picture of a simulated camera was one constant value**, hidden or shown, before RoboDK
  6.3.0. From 6.3.0 on the distances are right, but check the size of the picture; see
  `simulated-camera.md`.

Whatever the platform, **verify the snapshot has real content** — decode it and confirm more
than one pixel colour. A blank snapshot is a valid PNG and raises nothing. File size alone can
mislead: a file written by `Command('Snapshot', ...)` is compressed, so a blank one is tiny, but
the PNG bytes returned by `Cam2D_Snapshot('', cam)` are not, and a blank 640x480 image is 1.2 MB.

If you ever need the explicit args instead of the environment variable (e.g. overriding just one
flag while keeping the rest), the two profiles are:
`args=["-NEWINSTANCE", "-SKIPCOM_ALL", "-NOUI", "-SKIPINI", "-Settings=LicenseLoad", "-EXIT_LAST_COM", "-API_NODELAY"]`
(noui) and the same with `-NOUI` swapped for `-HIDDEN`, `-NOSPLASH` (snapshot).

**Keep headless testing simulation-only.** None of the flags above touch this: an unattended
headless instance is exactly the wrong place to have `Connect()` reach a physical robot or to
exercise `RUNMODE_RUN_ROBOT` — there's no GUI, no operator watching, and no easy way to e-stop.
Test scripts run this way should stay in `RUNMODE_SIMULATE` (the default) and never call
`Connect()` against a real robot controller.

**Linux doesn't need `--platform minimal` added manually** — the current Python binding
auto-prepends it whenever `-NOUI` is passed without an existing `--platform` argument (see
`robolink.py`'s `Robolink.__init__`).

**Linux-specific caveat: `LD_LIBRARY_PATH` can still be needed even here.** `getPathRoboDK()`
resolves to the raw binary (`~/RoboDK/bin/RoboDK`), not a wrapper script — `Robolink`'s own
auto-launch invokes that binary directly via `subprocess.Popen`, with no environment setup of its
own. `RoboDK-Start.sh` (see (B) below) exists specifically to set `LD_LIBRARY_PATH` and Qt plugin
paths before invoking that same binary — a `Robolink(args=[...])` auto-launch skips that
entirely. If RoboDK fails to start (or crashes silently) under `Robolink(args=[...])` on Linux
with no obvious error, set `LD_LIBRARY_PATH` to `RoboDK/bin/lib` in the environment *before*
running your Python script, the same as you would for a manual launch.

**The `ROBODK_AI` environment variable is how you verify your own scripts — it isn't something to
show the user or write into the script.** Since the script body stays plain `with
robolink.Robolink() as RDK:` either way, there's no code-level distinction to hide anymore; just
don't set `ROBODK_AI` (or mention it) when presenting the script to the user — run it that way
only for your own verification, along with `close_std_out` and printing `RDK.License()` to
confirm the script actually works against a live instance. Only surface headless/licensing
mechanics at all if the user specifically asks about testing or licensing.

## Watching RoboDK's own console output

`close_std_out` defaults to `False` in `Robolink(...)` — RoboDK's console output (startup,
licensing, errors) streams through by default. Read it when something looks wrong instead of
assuming silence or filtering it away; pass `close_std_out=True` only if you deliberately want it
hidden.

`close_std_out` also accepts a **callable** instead of a bool:

```python
RDK = robolink.Robolink(close_std_out=print)  # or your own logging function
```

Each line of RoboDK's console output is routed through the callback instead of inherited stdout
— useful for capturing or filtering it programmatically.

Two things to know before using either option:

- **A callable also starts RoboDK with `-DEBUG`.** RoboDK then logs every API call and writes a
  `RoboDK.debug.txt` file into the working directory. It is a way to capture output while
  diagnosing, not the normal way to run.
- **On macOS and Linux they need `robodk` 6.1.1 or newer.** With an older package,
  `close_std_out=True`, a callable, and `args=["-DEBUG"]` all fail to launch RoboDK there
  (`RoboDK Application not properly started`, then `BrokenPipeError`), and the script can hang
  afterwards. The copy bundled with this skill is new enough; a pip-installed one may not be —
  `robodk.__version__` tells (the attribute itself is new in 6.1.1).

When this process launched RoboDK with `-NEWINSTANCE`, `RDK.PORT` is the port it listens on; see
"Which port" in `SKILL.md` before trying to reach that instance from a second process.

## (B) Server/CI/container headless run (Linux)

RoboDK can run on Linux/Ubuntu x86_64 without a screen or GPU — a server, CI, or container (an
official [Docker image](https://hub.docker.com/r/robodk/robodk) also exists). This is
independent of which language connects to it: once the headless instance is listening on port
20500, `Robolink()` / `RoboDK RDK;` / etc. connect exactly as they would to a windowed instance.
Full current recipe (package list, license flags):
**[`Python/README.md#headless-run`](https://github.com/RoboDK/RoboDK-API/tree/master/Python#headless-run)**.

Key points:

- Install with `./Install-RoboDK install --platform minimal ...` — the `minimal` platform skips
  GPU/X11 deps, but still needs a handful of `libxcb-*` / `libxkbcommon-x11-0` / `libgl1` /
  `libegl1` packages installed first (`apt-get install`).
- Start with `RoboDK --platform minimal -SKIPCOM_ALL -NOUI -SKIPINI ...` — same flags as above,
  invoked directly on the binary rather than through `Robolink(args=[...])`.
- License: `-LCMD=Network:<code>` / `-LCMD=Standalone:<code>` on the command line, a
  `startup.rdklic` file next to the binary (`RoboDK/bin/startup.rdklic`, picked up automatically
  even with `-SKIPINI`), or `-Settings=LicenseLoad` to load an already-activated license despite
  `-SKIPINI`.
- If shared libraries aren't found at startup, set `LD_LIBRARY_PATH` to `RoboDK/bin/lib` — this
  applies to a `Robolink(args=[...])` auto-launch too, not just a manual shell launch; see the
  caveat under (A) above.

For updating an existing Linux install (not just a first-time setup) and the command-line
license-activation gotchas (a logged `OK` doesn't mean the license is actually active), see
**`references/linux-update-and-license.md`**.

## (C) Screenshots and simulated cameras on headless Linux

Everything in this section was verified in a container: Ubuntu 22.04, RoboDK 6.0.6 (its bundled
Qt is 6.10), Mesa software rendering, no GPU. The container ran under amd64 emulation on an
Apple Silicon host, which is slow; the results that look timing-related (the blank `SNAPSHOT=`
camera images) may differ on a native x86-64 machine, so check the images either way.

**What works: RoboDK with its normal window on a virtual X display.** The window has to exist and
be shown for the 3D view to be laid out and drawn. A virtual display gives RoboDK somewhere to
show it without a screen.

1. **Packages**, on top of the ones RoboDK needs to start: `xvfb`, `libxcb-cursor0` (the `xcb`
   platform plugin of Qt 6 does not load without it) and Mesa's software renderer
   (`libgl1-mesa-dri`; on Ubuntu it comes with `libqt5gui5`).
2. **Start the virtual display** and wait for its socket:

   ```bash
   rm -f /tmp/.X99-lock /tmp/.X11-unix/X99     # a stale lock stops Xvfb after a container restart
   Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 &
   export DISPLAY=:99
   for _ in $(seq 1 100); do [ -S /tmp/.X11-unix/X99 ] && break; sleep 0.1; done
   ```

3. **Start RoboDK without `-NOUI`**, for example `RoboDK --platform xcb -SKIPINI -PORT=<n>` with
   `LD_LIBRARY_PATH` set to `RoboDK/bin/lib`. That is the launch that was tested; add
   `-SKIPCOM_ALL` to it, as for every automated start (see (A)). Adding
   `-HIDDEN -NOSPLASH` (what `ROBODK_AI=snapshot` adds) also starts, but then the 3D view is
   84x84 and `SetSize3D` is ignored until you call
   `RDK.setWindowState(robolink.WINDOWSTATE_SHOW)`. On a virtual display there is nobody to hide
   the window from, so leave `-HIDDEN` out or show the window first thing.
4. **Take the screenshot at the size you want:**

   ```python
   import time
   from robodk import robolink

   RDK = robolink.Robolink(robodk_ip="127.0.0.1", port=20500)  # not "localhost", see below
   RDK.Command("SetSize3D", "1280x720")     # exact; not limited by the Xvfb screen size
   time.sleep(1)                             # let the window resize
   RDK.Render(True)
   RDK.Command("Snapshot", "/tmp/view.png")  # a path on the machine where RoboDK runs
   ```

   `SetSize3D` gave the exact size from 320x240 to 3840x2160 on a 1920x1080 virtual screen.
   `setWindowState(WINDOWSTATE_MAXIMIZED)` and `WINDOWSTATE_FULLSCREEN` do nothing useful: Xvfb
   has no window manager. `Command("SnapshotWhite", file)` works the same way with a white
   background.
5. **Simulated cameras: create them docked.**

   ```python
   cam = RDK.Cam2D_Add(item, "FOCAL_LENGTH=6 FOV=60 FAR_LENGTH=3000 SIZE=640x480 DOCKED")
   png = RDK.Cam2D_Snapshot("", cam)          # PNG bytes through the API
   RDK.Cam2D_Snapshot("/tmp/camera.png", cam) # or a file on the RoboDK machine
   RDK.Cam2D_Close(cam)
   ```

   | Size option | Result on a virtual display |
   |---|---|
   | `SIZE=WxH DOCKED` | Real image of exactly that size, every time: camera on a tool or on a reference frame, through the API or to a file, 320x240 to 3840x2160 |
   | `SIZE=WxH` | A 100x75 image of noise. The separate camera window is never shown. No error |
   | `SNAPSHOT=WxH` | The right size, but fully transparent most of the time: on a tool it only rendered when about a second had passed since the previous snapshot, on a reference frame never. No error |

   A docked camera shares the main window: with a 640x480 camera open, a 1280x720 3D view
   became 634x720, and it came back after `Cam2D_Close`. Take 3D-view screenshots before
   `Cam2D_Add` or after `Cam2D_Close`.
6. **Check every image is not blank** before using it — none of the failures above raises. With
   Pillow: `all(lo == hi for lo, hi in Image.open(path).getextrema())` is `True` for a blank
   image (for an RGBA image this also catches the fully transparent one).

**Files are written where RoboDK runs.** For a RoboDK in a container, `Command("Snapshot", path)`
and `Cam2D_Snapshot(path, cam)` write inside the container: copy the file out (`docker cp`, a
mounted volume) or use the bytes returned by `Cam2D_Snapshot("", cam)`.

**Use `robodk_ip="127.0.0.1"`, not the default `localhost`, for a containerised or port-forwarded
RoboDK.** With `localhost`, `Robolink()` starts a local RoboDK when nothing answers on the port,
which hides a container that failed to start. Any other host string makes the connection fail
instead.

### What does not work, and how each one fails

| Setup | `Command("Snapshot", file)` | Simulated camera |
|---|---|---|
| `--platform minimal -NOUI` (the usual headless launch) | Returns `Unable to save file ...`: nothing is rendered | — |
| `--platform offscreen -NOUI`, with an X server for OpenGL | Real image, but 640x480 and `SetSize3D` ignored until `setWindowState(WINDOWSTATE_SHOW)` | `SIZE=WxH` gives the 100x75 noise image; `Cam2D_Add` before a first `Snapshot` segfaults RoboDK |
| `--platform offscreen` without `-NOUI` | RoboDK segfaults at startup (exit code 139) | — |
| `--platform offscreen -HIDDEN` or `-NOSHOW` | Starts | Segfaults on `Cam2D_Add` |
| `--platform vnc:size=1920x1080` without `-NOUI` | RoboDK segfaults at startup | — |

The `offscreen` crash leaves little behind. RoboDK's console shows `QOpenGLWidget is not
supported on this platform.` early on, and the last line before the process dies is
`Initializing OpenGL Functions...` — no error message of its own. If a headless RoboDK exits
with code 139 right after that line, the Qt platform is the cause, not the station or the script.

The size of Qt's offscreen screen can be set (`--platform offscreen:configfile=/path/screens.json`,
a JSON file with a `screens` list of `{"name", "x", "y", "width", "height", "logicalDpi",
"logicalBaseDpi", "dpr"}` entries; the default screen is 800x800), and it does change what a
maximized `-NOUI` window measures. It does not stop the crashes, so it is not a way out.

macOS has no equivalent of this recipe: its RoboDK ships only the `cocoa` Qt platform, so there
is no virtual display to put the window on. See the `-HIDDEN` notes under (A).
