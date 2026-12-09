# What RoboDK gives a library about the robot, and what it withholds

Every call receives `ptr_robot`, the table described in [abi.md](abi.md). The official sample
reads the whole robot model from it — DH rows, adaptors, senses, limits — and computes forward
kinematics from that. It is tempting to build every library the same way. It does not work for
most robots.

## What is filled

| Field | Library robot (from RoboDK's online library) | Mechanism built in RoboDK (Build Mechanism) or a `.robot` RoboDK unlocked |
|---|---|---|
| Name (row 90) | yes | yes |
| Number of axes, joint senses | yes | yes |
| Joint limits | yes | yes |
| Base and tool adaptors | yes | yes |
| **DH rows (10 + j)** | **no — zeros** | yes |

RoboDK keeps the kinematic parameters of its library robots private: the DH rows arrive as
zeros, so the sample's `SolveFK` returns `base · tool` for every joint set, and an IK built on
those rows finds nothing. The one known exception is the FANUC CRX family: the `*-Custom.robot`
models shipped with the CRX library expose their DH rows, which is how that library reads its
geometry from RoboDK. Do not plan on that for another robot.

## Detect it, do not assume

```cpp
bool hasDhTable(const void* robot) {
    const int n = ndof(robot);
    for (int j = 0; j < n; ++j)
        for (int k = 0; k < 4; ++k)
            if (dh(robot, j)[k] != 0.0) return true;
    return false;
}
```

Call it once per robot (cache by name) and choose: use the rows when present, otherwise the
embedded model, otherwise return -1 so RoboDK keeps its own solver and nothing silently breaks.
The template does this in `SolveFK`/`SolveFK_CAD`.

## Carry your own model, dispatch on the name

The name is the only identity RoboDK gives the library. Compare the full string (59 characters
at most) against the robots you support, and keep the table in one place:

```cpp
struct RobotModel { /* DH rows, offsets, limits, or a loaded URDF */ };

const RobotModel* modelFor(const void* robot) {
    static std::map<std::string, std::unique_ptr<RobotModel>> cache;   // guard with a mutex if RoboDK may call concurrently
    static const std::map<std::string, std::string> files = {
        {"Kassow Robots KR1018", "kr1018.urdf"},
        {"Kassow Robots KR1205", "kr1205.urdf"},
    };
    const std::string name = robotName(robot);
    auto it = cache.find(name);
    if (it != cache.end()) return it->second.get();
    auto file = files.find(name);
    if (file == files.end()) {
        CK_LOG("custom kinematics: no model for robot '" << name << "'");   // debug builds only
        return nullptr;                                                   // callers return -1
    }
    auto model = loadModel(libraryDirectory() / "models" / file->second);
    return (cache[name] = std::move(model)).get();
}
```

Points that bite:

- A robot renamed in the station stops matching and the library becomes transparent (-1
  everywhere). Say so in the README and log the unknown name in debug builds.
- Hash or compare the decoded string, not the raw doubles: an XOR of the 59 doubles is
  order-insensitive and collides.
- The senses and limits still come from `ptr_robot` even when the model is yours — and the
  model's zero position, tool adaptor and joint directions must match the `.robot` RoboDK uses,
  or your IK and RoboDK's FK disagree. Verify with `robot.SolveFK` through the API before
  trusting the model.

## Model files next to the library

Resolve the library's own location at runtime; never hardcode an install path.

```cpp
#include <filesystem>
#if defined(_WIN32)
#  define NOMINMAX
#  include <windows.h>
#else
#  include <dlfcn.h>
#endif

std::filesystem::path libraryDirectory() {
#if defined(_WIN32)
    HMODULE module = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&libraryDirectory), &module);
    wchar_t path[MAX_PATH + 1] = {};
    GetModuleFileNameW(module, path, MAX_PATH);
    return std::filesystem::path(path).parent_path();
#else
    Dl_info info{};
    dladdr(reinterpret_cast<void*>(&libraryDirectory), &info);     // the address must be inside this library
    return info.dli_fname ? std::filesystem::path(info.dli_fname).parent_path() : std::filesystem::path();
#endif
}
```

Deploy the model folder together with the library and say so in the README; the harness does
not copy anything, so the files must already be in place when you test.
