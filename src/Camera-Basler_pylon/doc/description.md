# Camera (Basler pylon)

**Module**: Camera

## Description

Takes pictures with Basler cameras (USB3 Vision and GigE) through the Basler pylon SDK, using the pypylon package
that comes with the driver. Each image is saved as a file and the driver returns its path, so the Camera module and
image widgets can show it. Exposure time or gain can be swept.

## Requirements

- Windows 64 bit, SweepMe! 1.6.1 or newer. pypylon 26.10 with the pylon runtime is included in the driver; a separate
  installation of the pylon Camera Software Suite is not needed, but its pylon Viewer helps to test the camera.
- A Basler camera that is not opened by another program (e.g. pylon Viewer).

## Usage

1. Add the Camera module and select this driver.
2. Press *Find ports*: the port list holds the model names of the connected cameras. Select one as port.
3. Set exposure time, gain, gamma, region of interest and the file format.
4. Optional: choose a **SweepMode** to sweep exposure time or gain with the sweep values of the module.

Several driver instances with the same camera share one connection.

## Parameters

- **SweepMode**: `None`, `Exposure time in s` or `Gain`.
- **Trigger**: `Software` (images are grabbed on request).
- **FileFormat**: `jpeg`, `png`, `bmp`, `tiff` or `raw`.
- **ExposureTime**: exposure time in s, limited to 34 µs to 2 s.
- **Gain**: gain, limited to 0 to 24. Automatic gain and exposure are switched off.
- **Gamma**: gamma factor, limited to 0 to 3.99998.
- **ImageWidth**, **ImageHeight**, **ImageOffsetX**, **ImageOffsetY**: region of interest in pixels, limited to
  1920 x 1080. If width plus offset exceeds the limit, the offset is reduced.
- **BalanceRatioRed**, **BalanceRatioGreen**, **BalanceRatioBlue**: white-balance ratios; color cameras only,
  skipped on mono cameras.
- **PixelFormat** and **Preset**: shown for compatibility, not sent to the camera.

## Returns

- **path**: path of the image of the point, in the temporary folder of the run (`BASLER_<number>.<format>`).
- **Exposure time** in s, with SweepMode `Exposure time in s`: the exposure time read back from the camera.
- **Gain**, with SweepMode `Gain`: the gain read back from the camera.

## Notes

- A message box tells when a value was limited to the range of the camera.
- The run stops with an error if the camera is not found, cannot be opened or a grab fails.
- Cameras are identified by model name, so two cameras of the same model cannot be told apart.
- The limits above are fixed in the driver (taken from a 1920 x 1080 camera) and not read from the camera.
- For a test without a camera, the pylon camera emulator can be enabled with the environment variable
  `PYLON_CAMEMU=1` before SweepMe! starts; it appears as port `Emulation`.

## Communication commands

- `get_identification()`: vendor, model and serial number of the camera.
- `set_gain(gain)`, `get_gain()`: gain.
- `set_exposure(exposure_time)`, `get_exposure()`: exposure time in s.
- `set_gamma(gamma)`: gamma factor.
- `set_roi(width, height, offset_x, offset_y)`: region of interest in pixels.
- `set_balance_ratio(red, green, blue)`: white-balance ratios.
- `take_image(path, file_format)`: grab one image and save it at `path`.
