# Logger (PC Microphone)

**Module**: Logger

## Description

Records a short snippet from a microphone or another audio input of the PC at every measurement point and returns
its volume. Useful to log the noise level of a lab or to detect an acoustic event during a measurement.

## Requirements

- Windows PC with an audio input device (built-in microphone, headset, USB microphone, line in).
- The driver ships the Python package sounddevice with the PortAudio library; nothing has to be installed.

## Usage

1. Add the Logger module and select this driver.
2. Select the microphone in the **Port** field. Each entry reads `<index> - <name>`; the same microphone usually
   appears several times, once per Windows audio interface (MME, DirectSound, WASAPI, WDM-KS). The MME entries,
   among them `Microsoft Soundmapper - Input` for the default microphone, work in most cases.
3. Set the number of **Channels** and the **Duration** of the snippet.

At every point the driver opens the input stream, records the snippet, closes the stream again and returns the
volume. The recorded snippet is saved as a wave file in SweepMe!'s temporary folder.

## Parameters

- **Channels**: number of input channels to record, at least 1; usually 1 (mono) or 2 (stereo). The device must
  support this number of channels.
- **Duration**: length of the recorded snippet in s, at least 0.0232 s (one block of 1024 frames at 44100 Hz).

## Measurement Output

- **Volume** (no unit): root mean square of the int16 samples of the last block of the snippet, all channels
  together; 0 is silence, 32768 the full scale. The value is plotted but not saved to the data file.
- A wave file `mic<index>_<point>.wav` (16 bit, 44100 Hz) per point in SweepMe!'s temporary folder, where `<index>`
  is the device index and `<point>` counts the points of the run from 1.

## Communication commands

- `start_stream(channel_count)`: open and start an int16 input stream at 44100 Hz on the selected device.
- `get_samples()`: read the next block of 1024 frames, an int16 array with one column per channel.
- `get_volume()`: read the next block and return its root mean square.
- `stop_stream()`: stop and close the stream.
- `get_identification()`: the name of the device selected in the Port field.

## Known limitations

- The volume is calculated from the last block of 1024 frames (about 23 ms) only, not from the whole snippet.
- The duration is rounded down to whole blocks of 1024 frames: 0.5 s records 21 blocks, i.e. 0.488 s.
- The first block after the stream was opened can be nearly silent on some audio interfaces (seen with MME), so a
  duration shorter than two blocks (0.0464 s) may return a volume close to 0.
- The volume is a raw value in sample counts, not calibrated to a sound pressure level, and depends on the input
  gain set in Windows.
- The volume is not saved to the data file (only plotted).
- Sample rate (44100 Hz) and sample format (16 bit) are fixed; a device that does not support them stops the run
  with an error from PortAudio.
- The stream is opened and closed at every point, which takes up to about a second per point depending on the
  audio interface.
- The device index of a microphone can change when audio devices are plugged in or removed; select the microphone
  again in the Port field then.
- The wave files of a run overwrite those of the previous run with the same device index.
