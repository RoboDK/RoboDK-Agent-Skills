#include "plugintemplate.h"
#include "robodktools.h"
#include "irobodk.h"
#include "iitem.h"

#include <QAction>
#include <QElapsedTimer>
#include <QMainWindow>
#include <QMenu>
#include <QMenuBar>
#include <QStatusBar>
#include <QStyle>
#include <QToolBar>

//------------------------------- RoboDK plug-in interface -------------------------------

QString PluginTemplate::PluginName() {
    // Must be unique among all loaded plug-ins. It is also the name the RoboDK API uses to reach
    // this plug-in: RDK.PluginCommand("Plugin Template", "Ping").
    return "Plugin Template";
}

QString PluginTemplate::PluginLoad(QMainWindow *mw, QMenuBar *menubar, QStatusBar *statusbar, RoboDK *rdk, const QString &settings) {
    Q_UNUSED(settings) // reserved for future use
    MainWindow = mw;
    StatusBar = statusbar;
    RDK = rdk;

    // One QAction per operation. The same action can sit in a menu, a toolbar and a context menu.
    QIcon icon = mw ? mw->style()->standardIcon(QStyle::SP_MessageBoxInformation) : QIcon();
    action_hello = new QAction(icon, tr("Say hello"));
    // Queued: the slot runs after RoboDK has finished handling the click that triggered it.
    connect(action_hello, &QAction::triggered, this, &PluginTemplate::callback_hello, Qt::QueuedConnection);

    if (menubar != nullptr) {
        menu1 = menubar->addMenu(tr("Plugin Template"));
        menu1->addAction(action_hello);
    }

    // The return value is reserved for future use.
    return "";
}

void PluginTemplate::PluginUnload() {
    // Remove everything PluginLoad and PluginLoadToolbar added, or it stays in RoboDK's window
    // pointing at code that is no longer loaded.
    if (menu1 != nullptr) {
        menu1->deleteLater();
        menu1 = nullptr;
    }
    if (toolbar1 != nullptr) {
        toolbar1->deleteLater();
        toolbar1 = nullptr;
    }
    if (action_hello != nullptr) {
        action_hello->deleteLater();
        action_hello = nullptr;
    }
}

void PluginTemplate::PluginLoadToolbar(QMainWindow *mw, int icon_size) {
    // Called right after PluginLoad, and again whenever RoboDK rebuilds its toolbars (a change
    // of toolbar layout or view mode), so create the toolbar here and nowhere else.
    if (mw == nullptr || action_hello == nullptr) {
        return;
    }
    toolbar1 = mw->addToolBar(tr("Plugin Template"));
    toolbar1->setIconSize(QSize(icon_size, icon_size));
    // An object name lets RoboDK remember where the user moved the toolbar.
    toolbar1->setObjectName(PluginName() + "-Toolbar1");
    toolbar1->addAction(action_hello);
}

bool PluginTemplate::PluginItemClick(Item item, QMenu *menu, TypeClick click_type) {
    // Called every time RoboDK builds a context menu for a tree item: add entries for the item
    // types this plug-in cares about.
    if (item != nullptr && menu != nullptr && click_type == ClickRight && item->Type() == IItem::ITEM_TYPE_ROBOT) {
        menu->addAction(action_hello);
    }
    return false;
}

QString PluginTemplate::PluginCommand(const QString &command, const QString &value) {
    // Reached from any RoboDK API client: RDK.PluginCommand(PluginName(), command, value).
    // This is how a Python script or App hands work to the plug-in, and how to test it unattended.
    if (command.compare("Ping", Qt::CaseInsensitive) == 0) {
        return PluginName() + " | " + RDK->Version();
    }
    if (command.compare("Benchmark", Qt::CaseInsensitive) == 0) {
        return benchmark(value);
    }
    return "";
}

void PluginTemplate::PluginEvent(TypeEvent event_type) {
    // Runs on RoboDK's own thread, some of these many times per second: keep it fast.
    switch (event_type) {
    case EventRender:
        // The 3D view is being drawn. Call RDK->DrawGeometry here to add custom graphics.
        break;
    case EventMoved:
        // A robot, frame, object or tool moved.
        break;
    case EventChanged:
        // Items were added or removed, or the active station changed. Any Item pointer kept
        // from before may now be invalid: check it with RDK->Valid(item) or drop it.
        break;
    case EventAbout2CloseStation:
        // The station is closing. Every Item pointer becomes invalid right after this.
        break;
    default:
        break;
    }
}

//------------------------------- This plug-in's own code -------------------------------

Item PluginTemplate::firstRobot() {
    QList<Item> robots = RDK->getItemList(IItem::ITEM_TYPE_ROBOT);
    return robots.isEmpty() ? nullptr : robots.first();
}

void PluginTemplate::callback_hello() {
    // Items are pointers here, not objects: nullptr means "no such item".
    Item robot = firstRobot();
    QString text = (robot != nullptr)
            ? tr("Hello from %1. First robot: %2").arg(PluginName(), robot->Name())
            : tr("Hello from %1. There is no robot in this station.").arg(PluginName());

    // popup = false writes to the status bar instead of opening a dialog that blocks RoboDK.
    RDK->ShowMessage(text, false);
}

QString PluginTemplate::benchmark(const QString &robot_name) {
    Item robot = robot_name.isEmpty() ? firstRobot() : RDK->getItem(robot_name, IItem::ITEM_TYPE_ROBOT);
    if (robot == nullptr) {
        return "Error: robot not found";
    }

    const int n = 10000;
    const tJoints joints = robot->Joints();
    Mat pose;
    tJoints solution;
    QElapsedTimer timer;

    timer.start();
    for (int i = 0; i < n; i++) {
        pose = robot->SolveFK(joints);
    }
    const double fk_us = 1e-3 * timer.nsecsElapsed() / n;

    timer.restart();
    for (int i = 0; i < n; i++) {
        solution = robot->SolveIK(pose);
    }
    const double ik_us = 1e-3 * timer.nsecsElapsed() / n;

    // Nothing moved, so no RDK->Render() is needed. After changing a pose or joints, call it:
    // the screen is not refreshed automatically inside a plug-in.
    return QString("fk_us=%1;ik_us=%2;n=%3;robot=%4").arg(fk_us, 0, 'f', 3).arg(ik_us, 0, 'f', 3).arg(n).arg(robot->Name());
}
