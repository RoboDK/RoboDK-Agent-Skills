# RoboDK custom kinematics library — qmake project (no Qt needed).
#
#   qmake customkinematics.pro && make            # macOS / Linux
#   qmake customkinematics.pro -spec win32-msvc && nmake release   # Windows, from a VS developer prompt
#
# The library lands in ./build. Copy it into RoboDK's robotextensions folder with RoboDK closed,
# restart RoboDK, then link it to the robot: robot.setParam("KinematicsLibrary", "customkinematics")
# from the API (RoboDK 6.2.5+), or double-click the robot > Parameters > Robot Kinematics >
# Options > Select Library. Or deploy straight there (RoboDK closed):
#   qmake customkinematics.pro "DESTDIR=C:/RoboDK/bin/robotextensions"

CONFIG -= qt
QT -= core gui

TEMPLATE = lib
CONFIG += c++17 plugin        # plugin: no versioned lib<name>.so.1.0.0 symlinks on Linux/macOS
TARGET = customkinematics     # the file name RoboDK shows; do not set VERSION (Windows would append it)

isEmpty(DESTDIR) {
    DESTDIR = $$PWD/build
}
macx: CONFIG -= app_bundle

# Print a line on every call (stdout). Keep it off in a library you ship.
# DEFINES += CK_DEBUG

win32-msvc: QMAKE_CXXFLAGS_WARN_ON = -W4
unix: QMAKE_CXXFLAGS += -Wall -Wextra -fvisibility=hidden

SOURCES += customkinematics.cpp
HEADERS += customkinematics.h
