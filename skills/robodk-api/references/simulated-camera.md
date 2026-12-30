# The simulated camera (`Cam2D_Add`, `Cam2D_Snapshot`)

What a script needs to know to measure with RoboDK's simulated camera. Learned while building a cell whose robot
finds foam blocks with the camera and OpenCV (2026-12, RoboDK 6.2.6 on macOS). Add to it when you learn more.

## It is an ideal pinhole

- `FOV` is the **vertical** angle, in degrees. The horizontal angle follows from the shape of the picture.
- The focal length in pixels is `f = (height / 2) / tan(FOV / 2)`, the optical axis is the frame's +Z, X is right
  and Y is down in the picture. A point `(x, y, z)` in the camera's frame is seen at
  `u = cx + f x / z`, `v = cy + f y / z`, with `cx = (width - 1) / 2` and `cy = (height - 1) / 2`.
  Measured: blocks of a known size at known places came back within 0.1 mm from 1.1 m.
- There is no lens distortion, no noise, no exposure and no blur. A script that measures with it should say so:
  a real camera needs a calibration, this one does not.
- `FOCAL_LENGTH` (mm) and `PIXELSIZE` (micrometres) describe the lens and the sensor and are stored with the
  camera. Keep them consistent with `FOV`: `PIXELSIZE = 2000 * FOCAL_LENGTH * tan(FOV / 2) / height`.
  The picture follows `FOV`: cameras with a wrong `FOCAL_LENGTH` still showed exactly their `FOV`. In a settings
  string the later of `FOV` and `PIXELSIZE` wins and the other is computed again from it. `FOCAL_LENGTH` is also
  the nearest distance the camera sees, and it does not move the optical centre, which is the frame's origin.
- To copy a real camera, take the focal length and the pixel size from its sheet and compute `FOV` from them.
  The angle on the sheet is often a few degrees wider, because a real lens bends the picture (Luxonis OAK-D:
  the sheet says 69 x 55 degrees, a 4.81 mm lens over 4056 x 3040 pixels of 1.55 um gives 66 x 52).

## Settings

```python
camera = RDK.Cam2D_Add(frame, "FOCAL_LENGTH=4.81 PIXELSIZE=4.65 FOV=52.19 FAR_LENGTH=30000 SNAPSHOT=1352x1014 BG_COLOR=black")
camera.setName("Gripper Camera")
print(camera.setParam("Settings"))     # reads them back: FOV=52.190 PixelSize=4.65 Snapshot=1352x1014 ...
RDK.Cam2D_Close(camera)                # the camera stays in the station with its view closed
```

- `FAR_LENGTH` is how far the camera sees, in mm. Set it beyond the farthest thing the camera has to see.
- A camera item stays in the station after `Cam2D_Close`. `RDK.Cam2D_Add(frame, "", camera)` opens it again. The
  frame and the settings given there are **ignored** for a camera that exists. To change its settings, call
  `RDK.Cam2D_SetParams("SNAPSHOT=1000x625", camera)` while it is closed, then open it (it can answer 0 although
  it worked: read `camera.setParam("Settings")`).
- `SNAPSHOT=WxH` only does something when it differs from `SIZE=WxH`. With the same size the picture is taken from
  the window, which in a hidden instance is about 100 pixels wide.
- Open the camera and wait about half a second before the first picture; one taken by the call that opens the view
  can come back fully transparent.
- **A camera without a linked frame opens a dialog** that asks for one, and an unattended script waits for ever.
  The camera's parent in the tree is not its linked frame. Seen with cameras loaded from a file.
- **Do not put the camera inside the model of its own body.** The simulated camera sees every surface in front
  of it, the inside of a housing included: a camera at the origin of a camera model gave a picture of the lens
  barrel. Put the frame of the simulated camera just in front of the glass.
- **Hide field-of-view shapes.** The camera sees them like any object: a visible cone around its own view fills
  the whole picture.

## Depth

The documented way (see `Python/Examples/Macros/Open3D_RGBD_Camera.py` in the RoboDK-API repository):

```python
raw = RDK.Cam2D_Snapshot("", camera, "DEPTH")           # the same camera gives colour and depth
data = np.frombuffer(raw, dtype=">u4")
w, h = int(data[0]), int(data[1])
depth = np.flipud(data[2:].reshape(h, w)) / 4294967295.0 * far_length      # mm; far_length = nothing seen
```

Ask for a `SNAPSHOT` size that differs from `SIZE` (see the checks below).
`RDK.Cam2D_Snapshot("/path/depth.grey32", camera, "DEPTH")` writes the same data to a file. A depth picture saved as
PNG has the right layout but only 256 levels, near dark and far white.

**Depth on macOS needs RoboDK 6.3.0 or later.** In older versions (seen in 6.2.6) the picture is one constant value,
the call can answer 8 bytes (a header without pixels) or not return, and it can close RoboDK. Colour pictures of
the same camera are right. Not tested on Windows or Linux.

**The value is the distance along the camera's axis (+Z), not along each pixel's ray**, as a fraction of
`FAR_LENGTH`. Measured on macOS: flat faces at 500 and 600 mm read 500.00 and 600.00 all over.

**Check the picture before using it**, even with 6.3.0:

- `len(data) - 2 == w * h`, and `len(np.unique(depth)) > 1` for a scene that is not flat.
- The size in the header is the size asked for. Compare with a scene that has a different known distance in each
  quarter of the picture.
- **Give a `SNAPSHOT` size that differs from `SIZE`.** With `SIZE` alone, or `SNAPSHOT` equal to `SIZE`, a hidden
  instance on macOS gave 200x150 for 640x480, most of its upper half wrong. Not tested with a visible window. Two
  rows more is enough: `RDK.Cam2D_SetParams("SNAPSHOT=1280x722", camera)` for a camera of 1280x720.
- **Check what "nothing in view" reads.** On an ARM Mac it is the largest value, 4294967295 (`FAR_LENGTH`). Other
  processors are not tested and may give 0, which reads as the nearest distance: take a picture of an empty scene
  to find out. If it is 0, use `data[2:] == 0` as "nothing seen": a real surface cannot be nearer than
  `FOCAL_LENGTH`.
- Zero pixels after the header: the camera's window was not drawn (a `DOCKED` camera in a hidden instance).
- Run a first depth snapshot under a time limit.

**Simulating a product.** Give Cam2D the stream's pixels (`SNAPSHOT=WxH`) and its vertical field of view (`FOV`);
the horizontal view follows from the shape of the picture, so a maker's two angles rarely both fit (a real lens
bends). For a depth stream, add a second camera at the same place with the depth stream's pixels and view, and
apply the sensor's error to the exact depth yourself: least and greatest distance, for stereo an error in
disparity (depth error = distance squared / (focal length in pixels x baseline) x disparity error) and its
steps, for time of flight the noise of its sheet. A stream of 640x480 with a 75 mm baseline reads depth in steps
of 20 mm from 2.3 m, too coarse to tell a tilt of 5 degrees on a 0.6 m face.

## Pictures from a hidden instance

See [headless-testing.md](headless-testing.md) for what each platform needs. On macOS, in short: draw the 3D
view once before adding a camera, take pictures from one hidden instance at a time, and try again when a
picture comes back black (the screen was off).
