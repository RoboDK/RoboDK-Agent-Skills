# RoboDK custom kinematics library — CMake project (no Qt needed).
#
#   cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
#   cmake --build build --config Release
#
# The library lands in build/ (build/Release with multi-config generators). Copy it into RoboDK's
# robotextensions folder with RoboDK closed, restart RoboDK, then link it to the robot.
cmake_minimum_required(VERSION 3.16)
project(customkinematics LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)

add_library(customkinematics SHARED customkinematics.cpp customkinematics.h)
set_target_properties(customkinematics PROPERTIES PREFIX "")   # customkinematics.so, not libcustomkinematics.so

option(CK_DEBUG "Print a line on every call (stdout). Keep it off in a library you ship." OFF)
if(CK_DEBUG)
    target_compile_definitions(customkinematics PRIVATE CK_DEBUG)
endif()

if(MSVC)
    target_compile_options(customkinematics PRIVATE /W4)
else()
    target_compile_options(customkinematics PRIVATE -Wall -Wextra)
endif()

# Optional: copy into RoboDK after each build (RoboDK must be closed).
#   cmake -S . -B build -DROBODK_ROBOTEXTENSIONS="C:/RoboDK/bin/robotextensions"
set(ROBODK_ROBOTEXTENSIONS "" CACHE PATH "RoboDK robotextensions folder to copy the library into")
if(ROBODK_ROBOTEXTENSIONS)
    add_custom_command(TARGET customkinematics POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:customkinematics> "${ROBODK_ROBOTEXTENSIONS}/")
endif()
