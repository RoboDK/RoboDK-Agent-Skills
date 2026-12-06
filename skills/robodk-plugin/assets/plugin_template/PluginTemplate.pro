# RoboDK Plug-in project (qmake).
#
# Build:   qmake PluginTemplate.pro && make        (macOS/Linux)
#          qmake PluginTemplate.pro -spec win32-msvc && nmake release   (Windows, MSVC prompt)
#
# The library is written to build/release (or build/debug) next to this file, NOT into RoboDK's
# install folder. Load it by path while developing:
#          RoboDK -PLUGINLOAD=<full path to the library>
#
# Qt version and compiler must match the ones RoboDK itself was built with, or the library
# will not load. See the robodk-plugin skill's references/build-and-test.md.

#----------------- TEMPLATE --------- (Qt plug-in library; do not change)
TEMPLATE        = lib
CONFIG         += plugin
#------------------------------------

# Qt modules this plug-in uses. Add more as needed (e.g. network for QTcpSocket).
QT += widgets

# Name of the generated library: PluginTemplate.dll / libPluginTemplate.so / libPluginTemplate.dylib
TARGET          = PluginTemplate

# The RoboDK interface sources trigger these warnings; they are harmless.
*-clang* {
    QMAKE_CXXFLAGS_WARN_ON += -Wno-deprecated-declarations
    QMAKE_CXXFLAGS_WARN_ON += -Wno-deprecated-copy-with-user-provided-copy
}
*-g++* {
    QMAKE_CXXFLAGS_WARN_ON += -Wno-comment
    QMAKE_CXXFLAGS_WARN_ON += -Wno-deprecated-copy
}

# Keep release and debug libraries apart: a debug library does not load into a release RoboDK.
CONFIG(debug, debug|release) {
    DESTDIR = $$PWD/build/debug
} else {
    DESTDIR = $$PWD/build/release
}
OBJECTS_DIR = $$DESTDIR/obj
MOC_DIR     = $$DESTDIR/moc
RCC_DIR     = $$DESTDIR/rcc
UI_DIR      = $$DESTDIR/ui

HEADERS += \
    plugintemplate.h

SOURCES += \
    plugintemplate.cpp

# Header and source files required by every RoboDK plug-in (do not change).
include($$PWD/robodk_interface/robodk_interface.pri)
