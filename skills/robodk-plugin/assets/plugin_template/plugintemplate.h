#ifndef PLUGINTEMPLATE_H
#define PLUGINTEMPLATE_H

#include <QObject>
#include <QtPlugin>
#include "iapprobodk.h"
#include "robodktypes.h"

class QMainWindow;
class QMenuBar;
class QStatusBar;
class QToolBar;
class QMenu;
class QAction;

/// A minimal RoboDK plug-in: one action in a menu, a toolbar and the robot context menu, plus
/// two commands (Ping, Benchmark) that can be called through the RoboDK API.
///
/// A plug-in is a QObject that implements IAppRoboDK. The three macros below are what make
/// RoboDK recognise the library: do not change the IID.
class PluginTemplate : public QObject, IAppRoboDK
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "RoboDK.IAppRoboDK")
    Q_INTERFACES(IAppRoboDK)

public:
    //------------------------------- RoboDK plug-in interface -------------------------------
    QString PluginName() override;
    QString PluginLoad(QMainWindow *mw, QMenuBar *menubar, QStatusBar *statusbar, RoboDK *rdk, const QString &settings = "") override;
    void PluginUnload() override;
    void PluginLoadToolbar(QMainWindow *mw, int icon_size) override;
    bool PluginItemClick(Item item, QMenu *menu, TypeClick click_type) override;
    QString PluginCommand(const QString &command, const QString &value) override;
    void PluginEvent(TypeEvent event_type) override;
    //-----------------------------------------------------------------------------------------

public slots:
    /// Called when the "Say hello" action is triggered (menu, toolbar or robot context menu).
    void callback_hello();

private:
    /// Time forward and inverse kinematics on a robot, in-process.
    /// \param robot_name Name of the robot, or empty to use the first robot in the station.
    /// \return "fk_us=<microseconds per call>;ik_us=<...>;n=<calls>;robot=<name>" or "Error: ...".
    QString benchmark(const QString &robot_name);

    /// The first robot in the station, or nullptr if there is none.
    Item firstRobot();

    // Pointers handed over by RoboDK in PluginLoad. RoboDK owns them: never delete them.
    QMainWindow *MainWindow = nullptr;
    QStatusBar *StatusBar = nullptr;
    RoboDK *RDK = nullptr;

    // What this plug-in adds to the user interface. The plug-in owns these and removes them
    // in PluginUnload.
    QMenu *menu1 = nullptr;
    QToolBar *toolbar1 = nullptr;
    QAction *action_hello = nullptr;
};

#endif // PLUGINTEMPLATE_H
