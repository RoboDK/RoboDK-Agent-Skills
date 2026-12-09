/*
 * RoboDK custom kinematics library — template.
 *
 * Derived from RoboDK's samplekinematics (MIT, Copyright (c) 2015-2026 RoboDK Global).
 *
 * What is here:
 *   - accessors for the ptr_robot table (name, nDOFs, senses, limits, base/tool adaptors, DH rows)
 *   - pose helpers (column-major 4x4: DHM, XYZWPR, multiply, invert)
 *   - SolveFK / SolveFK_CAD computing a DH chain from ptr_robot — valid only for a mechanism whose
 *     DH table RoboDK exposes; for a library robot replace the model with your own (see MODEL below)
 *   - SolveIK and Joints2Config returning -1 (RoboDK's own solver) until you implement them
 *
 * Units: joints in deg (revolute) or mm (prismatic); poses in mm; ptr_robot angles in rad.
 */

#define _USE_MATH_DEFINES
#include <cmath>

#include "customkinematics.h"

#include <algorithm>
#include <cstring>
#include <iostream>
#include <string>

// Build with CK_DEBUG defined to print a line on every call. Keep it off in a library you ship.
#ifdef CK_DEBUG
#define CK_LOG(message) do { std::cout << message << std::endl; } while (0)
#else
#define CK_LOG(message) do { } while (0)
#endif


// ---------------------------------------------------------------------------------------------
// ptr_robot: 20 doubles per row
//   row 1,  column 1    number of degrees of freedom
//   row 3,  column 4+   joint senses (+1 or -1)
//   row 9               base adaptor [x, y, z, w, p, r] (mm, rad): robot base -> first DH frame
//   row 10 + j          DHM of joint j: [alpha (rad), a (mm), theta (rad), d (mm), prismatic flag]
//                       NOT PROVIDED for the robots of the RoboDK library (zeros)
//   row 28              tool adaptor [x, y, z, w, p, r] (mm, rad): last DH frame -> flange
//   row 30 / 31         lower / upper joint limits (deg or mm)
//   row 90              robot name, one character per double, NUL-terminated, 59 characters at most
// ---------------------------------------------------------------------------------------------
namespace {

constexpr int kRobotTableStride = 20;
constexpr int kRobotDofRow = 1;
constexpr int kRobotDofCol = 1;
constexpr int kRobotJointSensesRow = 3;
constexpr int kRobotJointSensesCol = 4;
constexpr int kRobotBaseXyzwprRow = 9;
constexpr int kRobotDhmFirstJointRow = 10;
constexpr int kRobotToolXyzwprRow = 28;
constexpr int kRobotJointLimLowerRow = 30;
constexpr int kRobotJointLimUpperRow = 31;
constexpr int kRobotNameRow = 90;
constexpr int kRobotNameMaxChars = 59;

// joints_all is packed as 12 doubles per solution, whatever the number of joints
constexpr int kJointsPerSolution = 12;

const real_T *robotAt(const robot_T *ptr_robot, int row, int col = 0) {
    return static_cast<const real_T *>(ptr_robot) + row * kRobotTableStride + col;
}

int robotDofs(const robot_T *ptr_robot) {
    return static_cast<int>(robotAt(ptr_robot, kRobotDofRow, kRobotDofCol)[0]);
}

const real_T *robotSenses(const robot_T *ptr_robot) { return robotAt(ptr_robot, kRobotJointSensesRow, kRobotJointSensesCol); }
const real_T *robotBaseXyzwpr(const robot_T *ptr_robot) { return robotAt(ptr_robot, kRobotBaseXyzwprRow); }
const real_T *robotToolXyzwpr(const robot_T *ptr_robot) { return robotAt(ptr_robot, kRobotToolXyzwprRow); }
const real_T *robotLimLower(const robot_T *ptr_robot) { return robotAt(ptr_robot, kRobotJointLimLowerRow); }
const real_T *robotLimUpper(const robot_T *ptr_robot) { return robotAt(ptr_robot, kRobotJointLimUpperRow); }
const real_T *robotDhm(const robot_T *ptr_robot, int joint) { return robotAt(ptr_robot, kRobotDhmFirstJointRow + joint); }

std::string robotName(const robot_T *ptr_robot) {
    const real_T *data = robotAt(ptr_robot, kRobotNameRow);
    std::string name;
    for (int i = 0; i < kRobotNameMaxChars && data[i] != 0.0; ++i) {
        name.push_back(static_cast<char>(data[i]));
    }
    return name;
}

// True when RoboDK filled the DH rows (it does not for the robots of its library)
bool robotHasDhTable(const robot_T *ptr_robot) {
    const int n = robotDofs(ptr_robot);
    for (int j = 0; j < n; ++j) {
        const real_T *row = robotDhm(ptr_robot, j);
        for (int k = 0; k < 4; ++k) {
            if (row[k] != 0.0) return true;
        }
    }
    return false;
}

// ---------------------------------------------------------------------------------------------
// Pose helpers. A pose is 16 doubles, column-major: [nx,ny,nz,0, ox,oy,oz,0, ax,ay,az,0, x,y,z,1]
// ---------------------------------------------------------------------------------------------

// Modified DH: Rx(rx) * Tx(tx) * Rz(rz) * Tz(tz)   (rad, mm)
void dhmToPose(real_T rx, real_T tx, real_T rz, real_T tz, real_T pose[16]) {
    pose[0] = cos(rz);          pose[4] = -sin(rz);         pose[8] = 0.0;      pose[12] = tx;
    pose[1] = cos(rx) * sin(rz); pose[5] = cos(rx) * cos(rz); pose[9] = -sin(rx); pose[13] = -tz * sin(rx);
    pose[2] = sin(rx) * sin(rz); pose[6] = cos(rz) * sin(rx); pose[10] = cos(rx); pose[14] = tz * cos(rx);
    pose[3] = 0.0;              pose[7] = 0.0;              pose[11] = 0.0;     pose[15] = 1.0;
}

// RoboDK XYZWPR: translation, then Rx(w) * Ry(p) * Rz(r)   (mm, rad)
void xyzwprToPose(const real_T xyzwpr[6], real_T pose[16]) {
    const real_T w = xyzwpr[3], p = xyzwpr[4], r = xyzwpr[5];
    pose[0] = cos(p) * cos(r);
    pose[1] = cos(w) * sin(r) + cos(r) * sin(w) * sin(p);
    pose[2] = sin(w) * sin(r) - cos(w) * cos(r) * sin(p);
    pose[4] = -cos(p) * sin(r);
    pose[5] = cos(w) * cos(r) - sin(w) * sin(p) * sin(r);
    pose[6] = cos(r) * sin(w) + cos(w) * sin(p) * sin(r);
    pose[8] = sin(p);
    pose[9] = -cos(p) * sin(w);
    pose[10] = cos(w) * cos(p);
    pose[12] = xyzwpr[0];
    pose[13] = xyzwpr[1];
    pose[14] = xyzwpr[2];
    pose[3] = pose[7] = pose[11] = 0.0;
    pose[15] = 1.0;
}

// out = a * b. out must not alias a or b.
void poseMult(const real_T a[16], const real_T b[16], real_T out[16]) {
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 3; ++row) {
            out[col * 4 + row] = a[row] * b[col * 4] + a[4 + row] * b[col * 4 + 1] + a[8 + row] * b[col * 4 + 2] + a[12 + row] * b[col * 4 + 3];
        }
        out[col * 4 + 3] = (col == 3) ? 1.0 : 0.0;
    }
}

// out = a * b, safe when out aliases a or b
void poseMultInPlace(const real_T a[16], const real_T b[16], real_T out[16]) {
    real_T tmp[16];
    poseMult(a, b, tmp);
    std::memcpy(out, tmp, sizeof(tmp));
}

// Inverse of a homogeneous matrix. out must not alias in.
void poseInv(const real_T in[16], real_T out[16]) {
    out[0] = in[0]; out[4] = in[1]; out[8] = in[2];
    out[1] = in[4]; out[5] = in[5]; out[9] = in[6];
    out[2] = in[8]; out[6] = in[9]; out[10] = in[10];
    out[12] = -(in[0] * in[12] + in[1] * in[13] + in[2] * in[14]);
    out[13] = -(in[4] * in[12] + in[5] * in[13] + in[6] * in[14]);
    out[14] = -(in[8] * in[12] + in[9] * in[13] + in[10] * in[14]);
    out[3] = out[7] = out[11] = 0.0;
    out[15] = 1.0;
}

// ---------------------------------------------------------------------------------------------
// MODEL
//
// For a mechanism whose DH table RoboDK exposes, the chain below reads everything from ptr_robot.
// For a robot of the RoboDK library, RoboDK does not fill the DH rows: put your own model here,
// selected by robotName(ptr_robot), and read only the senses, limits and adaptors from ptr_robot
// (or ignore those too and treat the table as a name tag). The FK must then match the FK RoboDK
// computes from its .robot model, or targets will move when RoboDK round-trips IK -> FK.
// ---------------------------------------------------------------------------------------------

// Pose of link `joint` with respect to the previous link for a joint value in deg/mm, from the DH rows
void jointPose(const robot_T *ptr_robot, int joint, real_T joint_value, real_T pose[16]) {
    const real_T *dhm = robotDhm(ptr_robot, joint);
    real_T rz = dhm[2];
    real_T tz = dhm[3];
    if (dhm[4] == 0.0) {
        rz += joint_value * M_PI / 180.0;   // revolute
    } else {
        tz += joint_value;                  // prismatic
    }
    dhmToPose(dhm[0], dhm[1], rz, tz, pose);
}

} // namespace


int SolveFK(const real_T *joints, real_T pose[16], const robot_T *ptr_robot) {
    CK_LOG("SolveFK for " << robotName(ptr_robot));

    if (!robotHasDhTable(ptr_robot)) {
        // Library robot: RoboDK did not provide the model. Replace this with your own model or leave
        // the forward kinematics to RoboDK.
        return -1;
    }

    const int n = robotDofs(ptr_robot);
    const real_T *senses = robotSenses(ptr_robot);
    const real_T *lower = robotLimLower(ptr_robot);
    const real_T *upper = robotLimUpper(ptr_robot);

    real_T accumulated[16];
    xyzwprToPose(robotBaseXyzwpr(ptr_robot), accumulated);

    for (int j = 0; j < n; ++j) {
        const real_T q = joints[j] * senses[j];
        if (q < lower[j] || q > upper[j]) {
            return 0; // no solution: joint out of limits
        }
        real_T link[16];
        jointPose(ptr_robot, j, q, link);
        poseMultInPlace(accumulated, link, accumulated);
    }

    real_T tool[16];
    xyzwprToPose(robotToolXyzwpr(ptr_robot), tool);
    poseMult(accumulated, tool, pose);
    return 1;
}

int SolveFK_CAD(const real_T *joints, real_T pose[16], real_T *joint_poses, int max_poses, const robot_T *ptr_robot) {
    CK_LOG("SolveFK_CAD");

    if (!robotHasDhTable(ptr_robot)) {
        return -1;
    }

    const int n = robotDofs(ptr_robot);
    if (max_poses < n + 1) {
        // Not enough room for the base and every joint: never write past the buffer
        return -1;
    }
    const real_T *senses = robotSenses(ptr_robot);

    real_T *previous = joint_poses;                 // index 0: the base
    xyzwprToPose(robotBaseXyzwpr(ptr_robot), previous);

    for (int j = 0; j < n; ++j) {
        real_T link[16];
        jointPose(ptr_robot, j, joints[j] * senses[j], link);
        real_T *current = joint_poses + 16 * (j + 1);
        poseMult(previous, link, current);          // distinct buffers, no aliasing
        previous = current;
    }

    real_T tool[16];
    xyzwprToPose(robotToolXyzwpr(ptr_robot), tool);
    poseMult(previous, tool, pose);
    return 1;
}

int SolveIK(const real_T pose[16], real_T *joints, real_T *joints_all, int max_solutions, const real_T *joints_approx, const robot_T *ptr_robot) {
    CK_LOG("SolveIK for " << robotName(ptr_robot));

    // TODO: implement the inverse kinematics of your robot.
    //
    //   const int n = robotDofs(ptr_robot);
    //   if (n > kJointsPerSolution) return -1;
    //   ... compute every candidate solution for `pose` (deg/mm), check the joint limits,
    //       wrap each joint to the turn closest to joints_approx ...
    //   const int written = std::min(found, max_solutions);
    //   for (int s = 0; s < written; ++s) copy candidate s to joints_all + kJointsPerSolution * s
    //   copy the candidate closest to joints_approx to joints (it must also be in joints_all)
    //   return written;          // 0 when the pose is out of reach
    //
    // Until then, RoboDK's own iterative solver is used:
    (void)pose; (void)joints; (void)joints_all; (void)max_solutions; (void)joints_approx; (void)ptr_robot;
    return -1;
}

int Joints2Config(const real_T *joints, real_T config[3], const robot_T *ptr_robot) {
    CK_LOG("Joints2Config");

    // TODO: compute [rear, lower arm, flip] from the joints and your model, for example
    //   config[0] = wrist centre behind the J1 axis ? 1.0 : 0.0;
    //   config[1] = elbow below the shoulder-wrist line ? 1.0 : 0.0;
    //   config[2] = joints[4] < 0.0 ? 1.0 : 0.0;
    //   return 1;
    (void)joints; (void)config; (void)ptr_robot;
    return -1;
}
