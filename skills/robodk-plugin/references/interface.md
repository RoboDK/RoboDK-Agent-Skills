# The Plug-in interface

Everything here comes from the headers in `assets/robodk_interface/`. Read the header itself for
an exact signature — `iapprobodk.h` (the Plug-in), `irobodk.h` (the API), `iitem.h` (items),
`robodktypes.h` (`Mat`, `tJoints`), `robodktools.h` (helpers).

The same documentation is public. RoboDK generates its Plug-in reference from these headers, so
each one has a page to read or to send a user to:
[overview](https://robodk.com/doc/en/PlugIns/index.html),
[`IAppRoboDK`](https://robodk.com/doc/en/PlugIns/class_i_app_robo_d_k.html),
[`IRoboDK`](https://robodk.com/doc/en/PlugIns/class_i_robo_d_k.html),
[`IItem`](https://robodk.com/doc/en/PlugIns/class_i_item.html),
[all classes](https://robodk.com/doc/en/PlugIns/annotated.html). The pages carry no version; if
one disagrees with the header you compile against, the header is right.

## Contents

- [The class RoboDK loads](#the-class-robodk-loads)
- [The seven hooks](#the-seven-hooks)
- [Events](#events)
- [The API inside a Plug-in](#the-api-inside-a-plug-in)
- [Adding user interface](#adding-user-interface)
- [Keeping state](#keeping-state)
- [Being called from Python](#being-called-from-python)

## The class RoboDK loads

A Plug-in is one `QObject` that also implements `IAppRoboDK`. Three macros make the library
recognisable to RoboDK; the interface ID string must be exactly this:

```cpp
class WeldSeamFinder : public QObject, IAppRoboDK
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "RoboDK.IAppRoboDK")
    Q_INTERFACES(IAppRoboDK)
    ...
};
```

The project is a Qt plug-in library (`TEMPLATE = lib`, `CONFIG += plugin`) that includes
`robodk_interface/robodk_interface.pri`.

## The seven hooks

Only `PluginName()` must be implemented; the others have empty defaults.

| Hook | RoboDK calls it | Use it to |
|---|---|---|
| `QString PluginName()` | When loading, and to route commands | Return a name unique among loaded Plug-ins. It is the address API clients use, so changing it breaks callers |
| `QString PluginLoad(QMainWindow *mw, QMenuBar *menubar, QStatusBar *statusbar, RoboDK *rdk, const QString &settings)` | Once, when the Plug-in is loaded | Store the pointers, create actions, add menus. The return value and `settings` are reserved — return `""` |
| `void PluginLoadToolbar(QMainWindow *mw, int icon_size)` | Right after `PluginLoad`, and again whenever RoboDK rebuilds its toolbars (toolbar layout or view mode changed) | Create the toolbar. Because it runs more than once, create toolbars only here |
| `bool PluginItemClick(Item item, QMenu *menu, TypeClick click_type)` | Each time a context menu is built for a tree item | Add actions for the item types you handle. `click_type` is `ClickLeft`, `ClickCtrlLeft`, `ClickRight` or `ClickDouble` |
| `bool PluginItemClickMulti(QList<Item> &item_list, QMenu *menu, TypeClick click_type)` | The same, for a multiple selection | Add actions that apply to several items |
| `QString PluginCommand(const QString &command, const QString &value)` | When an API client calls `PluginCommand(PluginName(), command, value)`, or RoboDK is started with `-PluginCommand=command=value` | Do the work and return a non-empty string. An empty string is what a caller also gets when the Plug-in is not found, so never return one on success |
| `void PluginEvent(TypeEvent event_type)` | On every RoboDK event — see below | React to rendering, movement, station changes |
| `void PluginUnload()` | Once, when the Plug-in is unloaded | Delete every menu, toolbar, action and dock you created |

The meaning of the `bool` returned by the two click hooks is not documented upstream, and the
shipped Plug-ins return both values after adding entries. The template returns `false`, as
`PluginExample` does.

## Events

`PluginEvent` runs on RoboDK's thread, `EventRender` on every redraw. Do the minimum there and
defer anything slow.

| `TypeEvent` | Meaning |
|---|---|
| `EventRender` | The scene is being drawn, with RoboDK's OpenGL context active. The **only** moment `RDK->DrawGeometry(...)` and `DrawTexture(...)` may be called |
| `EventMoved` | A robot, frame, object or tool moved. A render usually follows |
| `EventChanged` | Items were added or deleted, or the active station changed. Cached `Item` pointers may be invalid |
| `EventChangedStation` | A different station gained focus. Load station-specific settings now |
| `EventAbout2Save` | The station is about to be written to disk. Save station-specific settings now |
| `EventAbout2ChangeStation` | The current station is about to lose focus |
| `EventAbout2CloseStation` | The station is closing; every `Item` pointer becomes invalid right after |
| `EventTrajectoryStep` | A simulation step finished for one or more robots. `RDK->Command("TrajectoryTime").toDouble()` gives the simulated time |

A second family, the **API events** (`TypeApiEvent`: selection changed in the tree or in 3D, item
moved, robot moved, key pressed, item renamed, visibility changed, program slider moved, licence
changed, ...), is off until asked for, and arrives through the same hook with a mask bit set:

```cpp
// once, in PluginLoad:
RDK->Command("PluginApiEvents", "All");

// in PluginEvent:
if (event_type >= EventApiMask) {
    int api_event = event_type & (EventApiMask - 1);
    if (api_event == EVENT_SELECTIONTREE_CHANGED) { ... }
}
```

API events need RoboDK 5.7.3 or newer; some individual events need later versions — the header
notes which next to each one.

## The API inside a Plug-in

`RoboDK` is a typedef of `IRoboDK`, and `Item` a typedef of `IItem*`. Method names follow the
API you may know from Python (`getItem`, `AddFrame`, `Pose`, `setPose`, `Joints`, `setJoints`,
`SolveFK`, `SolveIK`, `MoveJ`, `Collisions`, `Command`, `setParam`, ...), with these differences:

| | Python API | In a Plug-in |
|---|---|---|
| An item | An object; `item.Valid()` | A pointer. Invalid is `nullptr`; `ItemValid(item)` and `RDK->Valid(item)` check it |
| Method call | `item.Name()` | `item->Name()` — and a null pointer crashes RoboDK instead of raising |
| Deleting an item | `item.Delete()` | `item->Delete()`. Never `delete item` |
| Find an item | `RDK.Item(name, type)` | `RDK->getItem(name, type)`; `RDK->getItemList(type)` returns `QList<Item>` |
| Item type constants | `robolink.ITEM_TYPE_ROBOT` | `IItem::ITEM_TYPE_ROBOT` |
| Screen refresh | Automatic | **Manual: `RDK->Render()`** after changing poses or joints. `Render(IRoboDK::RenderScreen)` redraws without recomputing positions |
| Pose | `robomath.Mat` | `Mat` (a 4×4 matrix class from `robodktypes.h`) |
| Joints | A list or `Mat` | `tJoints`; `joints.Length()` is the number of axes |
| Optional pose arguments | `tool=None, reference=None` | Pointers: `SolveIK(pose, nullptr, &tool, &reference)` |
| Strings | `str` | `QString`; wrap user-visible text in `tr(...)` so it can be translated |
| Cost of a call | One socket round trip | A virtual function call |

The rule from `robodk-api` about `SolveIK` holds here unchanged: without a tool and a reference
it expects the flange pose relative to the robot base.

Messages: `RDK->ShowMessage(text, false)` writes to the status bar. With the default
`popup = true` it opens a modal dialog, which blocks RoboDK until someone clicks.

## Adding user interface

One `QAction` per operation; the same action can be added to a menu, a toolbar and a context
menu. Connect it to a slot with a queued connection, so the slot runs after RoboDK has finished
handling the click:

```cpp
action = new QAction(icon, tr("Find seams"));
connect(action, &QAction::triggered, this, &WeldSeamFinder::callback_find, Qt::QueuedConnection);
menu = menubar->addMenu(tr("Weld Seam Finder"));
menu->addAction(action);
```

- **Toolbars**: set an object name (`toolbar->setObjectName(PluginName() + "-Toolbar1")`) so
  RoboDK remembers where the user moved it.
- **Icons**: add a `.qrc` resource file to the project (`RESOURCES += resources.qrc`), load with
  `QIcon(":/resources/find.svg")`, and call `Q_INIT_RESOURCE(resources)` in `PluginLoad` and
  `Q_CLEANUP_RESOURCE(resources)` in `PluginUnload`. The template uses a built-in Qt icon to stay
  free of resource files.
- **Docked windows**: `AddDockWidget(MainWindow, widget, tr("Title"))` from `robodktools.h` wraps
  any `QWidget` in a dock that is deleted when closed. Connect the widget's `destroyed()` signal
  to a slot that resets your pointers, and close the dock in `PluginUnload`.
- **Drawing in the 3D view**: `RDK->DrawGeometry(type, vertices, count, color)` with vertices in
  millimetres in station coordinates, only from `PluginEvent(EventRender)`. The `PluginOpenGL`
  and `PluginOpenGL-Shaders` projects in the upstream repository are the worked examples.

Whatever `PluginLoad` and `PluginLoadToolbar` create, `PluginUnload` removes (`deleteLater()` and
reset the pointer). Check each pointer for `nullptr` first rather than assuming every hook ran.

## Keeping state

A Plug-in stays loaded for the whole RoboDK session, so member variables persist — unlike a
Python Add-in, where every click is a new process. What needs care is state that belongs to a
**station** rather than to the session:

- `RDK->setParam(name, value)` / `getParam(name)` store strings in the open station;
  `setData` / `getData` store a `QByteArray`.
- Save on `EventAbout2Save`, load on `EventChangedStation`, and drop cached `Item` pointers on
  `EventAbout2CloseStation`.

## Being called from Python

`PluginCommand` is the bridge that makes the hybrid design work — a Python Add-in for the user
interface, a Plug-in for the part that has to be fast:

```python
# Python side (any RoboDK API client)
answer = RDK.PluginCommand("Weld Seam Finder", "FindSeams", "Part 1")
```

```cpp
// Plug-in side
QString WeldSeamFinder::PluginCommand(const QString &command, const QString &value) {
    if (command.compare("FindSeams", Qt::CaseInsensitive) == 0) {
        Item part = RDK->getItem(value, IItem::ITEM_TYPE_OBJECT);
        if (part == nullptr) {
            return "Error: object not found";
        }
        return QString::number(findSeams(part));
    }
    return "";
}
```

Both sides are strings. Pass item names (or several values joined with a separator —
`string_2_doubles` and `doubles_2_string` in `robodktools.h` convert number lists), return a
result the caller can parse, and return `"Error: ..."` rather than an empty string when
something is wrong. The Python call blocks until the Plug-in returns, with no timeout to speak
of, so a command must not wait for user input.
