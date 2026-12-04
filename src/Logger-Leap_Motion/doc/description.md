# Logger Leap Motion

This driver tracks your hands with a Leap Motion sensor, which watches them with two cameras in the near infrared. It
returns the main point (palm position) and the grab strength of your left and/or right hand.

---

### Requirements:

- A Leap Motion sensor and the Leap Motion software (service) installed and running.
- The libraries `LeapCSharp.NET4.5.dll` and `LeapC.dll` of the Leap Motion SDK, e.g. 'Leap Motion Orion 3.2.1'
  (https://developer.leapmotion.com/releases/leap-motion-orion-321). The driver loads them from its `libs` folder or
  from the public SweepMe! folder 'ExternalLibraries'.
- SweepMe! 1.6.1 and newer run 64-bit Python and need the 64-bit `LeapC.dll` of the SDK (folder `x64`). The
  `LeapC.dll` in the `libs` folder of this driver is the 32-bit version: replace it with the 64-bit one, or put the
  64-bit one into 'ExternalLibraries'. `LeapCSharp.NET4.5.dll` works with both.
- pythonnet (`clr`), which ships with SweepMe!.

---

### Usage:

- Plug & play: after loading your sequence nothing needs to be configured. The driver uses the sensor the Leap service
  reports as active; "Find ports" shows it.
- At every measurement point the driver takes the latest tracking frame of the Leap service.

---

### Parameters:

- **Right hand**: return the values of the right hand.
- **Left hand**: return the values of the left hand.

---

### Measurement Output:

Per selected hand (right hand first):

- **Right/Left hand x**, **y**, **z** in mm: the palm position with respect to the central point on the top surface
  of the sensor.
- **Right/Left hand grab strength**: from 0 (open hand) to 1 (fist).
- All four values are NaN when the hand is not detected.

---

### Known limitations:

- If your hand is not detected, splay out your fingers to help the sensor recognize it.
- If you turn your hand around by 180°, a left hand can become a right hand and vice versa.
- Right after the libraries are loaded, the connection to the Leap service may not be established yet, so "Find
  ports" can return no sensor although one is connected.

---

### Communication commands:

- `get_identification()`: the description of the active sensor.
- `is_sensor_connected()`: whether the Leap service is connected and reports a sensor.
- `get_hands()`: palm position x, y, z in mm and grab strength of the right and then the left hand.
