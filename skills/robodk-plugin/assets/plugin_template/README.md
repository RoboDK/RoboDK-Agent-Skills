# Plugin Template

One sentence saying what this Plug-in adds to RoboDK.

## What it does

- Adds a **Plugin Template** menu and toolbar with one action, **Say hello**, which is also
  offered in the context menu of robots.
- Answers two commands through the RoboDK API:
  `RDK.PluginCommand("Plugin Template", "Ping")` and
  `RDK.PluginCommand("Plugin Template", "Benchmark", "<robot name, or empty>")`.

## Build

Use the Qt version and compiler your RoboDK was built with.

```bash
qmake PluginTemplate.pro && make                              # macOS / Linux
qmake PluginTemplate.pro -spec win32-msvc && nmake release    # Windows, from an MSVC prompt
```

The library is written to `build/release/`.

## Load

- **Tools ➔ Plug-Ins** in RoboDK, then load the library, or
- start RoboDK with `-PLUGINLOAD=<full path to the library>`.

## Files

| File | What it is |
|---|---|
| `PluginTemplate.pro` | qmake project |
| `plugintemplate.h` / `.cpp` | The plug-in: an `IAppRoboDK` implementation |
| `robodk_interface/` | RoboDK's plug-in interface sources, required by every plug-in |
| `manifest.xml` | Add-in package metadata, used when packing an `.rdkp` |
