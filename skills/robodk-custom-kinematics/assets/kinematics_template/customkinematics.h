/*
 * RoboDK custom kinematics library — template.
 *
 * Derived from RoboDK's samplekinematics (MIT, Copyright (c) 2015-2026 RoboDK Global,
 * https://github.com/RoboDK/Plug-In-Interface/tree/master/robotextensions/samplekinematics).
 *
 * RoboDK loads this library from its robotextensions folder and resolves the four functions
 * below by name. Every function may return -1 to let RoboDK use its own calculation, so
 * implement only what your robot needs.
 *
 * Requires RoboDK 6.0.6 or later (earlier versions used different signatures).
 */

#ifndef CUSTOMKINEMATICS_H
#define CUSTOMKINEMATICS_H

#if defined(_WIN32)
#define CK_EXPORT __declspec(dllexport)
#else
#define CK_EXPORT __attribute__((visibility("default")))
#endif

typedef double real_T;

// Opaque, read-only table of doubles (20 per row) describing the robot item. RoboDK provides the
// robot name, number of axes, joint senses, joint limits and base/tool adaptors. The DH table is
// NOT provided for the robots of the RoboDK library: carry your own model and select it by name.
// Layout and accessors: customkinematics.cpp.
typedef void robot_T;

extern "C" {

/*!
 * Forward kinematics: joints (deg or mm) -> pose of the flange with respect to the robot base.
 * pose is a 16-double column-major matrix [nx,ny,nz,0, ox,oy,oz,0, ax,ay,az,0, x,y,z,1] (mm).
 * \return 1 valid, 0 no solution (joints out of limits), -1 use RoboDK's default forward kinematics
 */
CK_EXPORT int SolveFK(const real_T *joints, real_T pose[16], const robot_T *ptr_robot);

/*!
 * Forward kinematics with the pose of every link, used to place the 3D model.
 * joint_poses holds max_poses poses of 16 doubles: index 0 is the base, index i+1 the pose after joint i.
 * RoboDK provides max_poses >= nDOFs + 1; never write past it.
 * \return 1 valid, 0 no solution, -1 use RoboDK's default
 */
CK_EXPORT int SolveFK_CAD(const real_T *joints, real_T pose[16], real_T *joint_poses, int max_poses, const robot_T *ptr_robot);

/*!
 * Inverse kinematics: pose of the flange with respect to the robot base -> joints (deg or mm).
 * joints receives the chosen solution; joints_all receives every candidate as 12 doubles per solution
 * (the chosen one included), at most max_solutions of them. joints_approx holds the current joints,
 * to choose the closest solution.
 * \return the number of solutions written to joints_all, 0 target out of reach, -1 use RoboDK's default iterative solver
 */
CK_EXPORT int SolveIK(const real_T pose[16], real_T *joints, real_T *joints_all, int max_solutions, const real_T *joints_approx, const robot_T *ptr_robot);

/*!
 * Configuration flags of a set of joints: config = [rear (1) / front (0), lower arm (1) / upper arm (0), flip (1) / non-flip (0)].
 * \return 1 use the provided flags, -1 let RoboDK compute them
 */
CK_EXPORT int Joints2Config(const real_T *joints, real_T config[3], const robot_T *ptr_robot);

}

#endif // CUSTOMKINEMATICS_H
