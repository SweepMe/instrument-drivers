# Camera (PC Webcam)

**Module**: Camera

## Description

Takes pictures with a webcam or any other camera that Windows offers to OpenCV, and saves them as JPG or PNG files.
The driver returns the path of each picture, so the Camera module and image widgets can show it.

## Requirements

- Windows with a camera that is not in use by another program.
- No extra libraries: OpenCV and NumPy ship with SweepMe!.
- The communication commands need pysweepme 1.6.1.5 or newer, shipped with SweepMe! 1.6.1.9.

## Usage

1. Add the Camera module and select this driver.
2. Press *Find ports*. On Windows the list names each camera after its index, e.g.
   `0: Integrated Camera, USB 04F2:B6EA rev 6218, serial 0001`, without opening it. Further cameras that only
   DirectShow opens follow as plain indices. Elsewhere the list holds the indices of the cameras that can be opened,
   starting at 0. Only the index in front is used to open the camera, so a port of earlier versions (`0`) still works.
   An empty port uses index 0.
3. Choose the **FileFormat** `jpg` or `png`.

Several cameras can be used at the same time with one Camera module each.

## Parameters

- **FileFormat**: `jpg` or `png`.

## Returns

- **image path**: path of the picture of the point, in the temporary folder of the run
  (`temp_Webcam<index>_<number>.<format>`).

## Notes

- At the start of the run a first picture `temp_Webcam<index>_before_start.<format>` is taken and discarded, as the
  first frames of many webcams are dark or not yet focused.
- The run stops with an error if the camera cannot be opened or delivers no image.
- Resolution, exposure and gain are not set: OpenCV's defaults apply.
- Which camera has which index decides Windows; unplugging a camera can shift the indices of the others. On Windows
  the driver opens the cameras through Media Foundation, whose order `get_identification` reads. A camera that Media
  Foundation cannot open at that index is opened through DirectShow, as in earlier versions (e.g. some virtual or
  industrial cameras); DirectShow may number the cameras differently, and `get_identification` does not identify it.
- On Windows, *Find ports* also lists a camera that another program uses; it cannot be opened then.

## Communication commands

- `take_picture(path)`: take a picture and save it at `path`; the extension (`.jpg`, `.jpeg` or `.png`) decides the
  file format.
- `get_image()`: take a picture and return its pixels as an array of height x width x 3 color values (RGB) from 0 to
  255.
- `get_identification()`: return the camera's name, USB vendor and product id, revision and serial number as Windows
  lists them, e.g. `Integrated Camera, USB 04F2:B6EA rev 6218, serial 0001`. It takes no picture. Many webcams report
  no serial number (then it says `no serial number`), and integrated cameras often report a placeholder such as
  `0001`. Windows only, and not for a camera opened through DirectShow.

Further functions for scripts (pysweepme):

- `get_picture_bytes(file_format)`: take a picture and return the bytes of a JPEG or PNG file, e.g. to show the camera
  live in a program. It is no communication command, because commands answer no bytes.
- `makePicture(pic_path)`: the name of earlier versions; it calls `take_picture`.
