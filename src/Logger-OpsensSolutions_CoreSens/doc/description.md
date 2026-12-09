# Opsens Solutions CoreSens

Logger driver for the Opsens Solutions CoreSens signal conditioner. It reads the time series of already configured
sensor channels over Ethernet (UDP) and can post-process them to minimum, maximum, mean and slope.

## Requirements

- The CoreSens is reachable over Ethernet from the computer running SweepMe!. In DHCP server mode the CoreSens has
  the address 10.0.10.2.
- The sensors are created and set up with the web application of the CoreSens. This driver does not configure
  sensors; it only reads the data of channels that are already configured.
- The firewall must allow UDP on the ports 50910 (commands) and 50911 (data, multicast group 239.0.0.1) of the local
  network adapter.

## Usage

- Enter the IP address of the CoreSens in the field "Port" and select the IP address of the local network adapter
  that is connected to the CoreSens in "IP local".
- The driver supports two acquisition modes:
  - Infinite acquisition: enter an acquisition time of zero (or anything containing "inf"). The system continuously
    sends data at the given rate as long as the Logger module is in an active branch of the sequencer. Each
    measurement point returns the data received since the previous point.
  - Finite acquisition: enter the acquisition time in seconds. At each measurement point the acquisition of
    acquisition time times rate samples is started, the driver waits until it is complete and returns the entire data.
- Several Logger modules using this driver share one UDP connection, e.g. to read different slots in different
  branches.

## Parameters

- Port: IP address of the CoreSens.
- IP local: IP address of the computer running SweepMe! on the network of the CoreSens.
- Acquisition time in s: 0 for an infinite acquisition, else the duration of a finite acquisition.
- System Slot #Channel: comma-separated list of the channels to read, e.g. "0103#2" for system 01, slot 03,
  channel 2. The system is the number of the chassis (01 to 50), the slot the measurement card in a system (01 to 13),
  the channel #1 or #2, as each slot has two channels.
- Variable names: comma-separated list with one name per channel, used in the variable names instead of the
  System Slot #Channel string.
- Unit: the unit of the values.
- Rate in Hz: the measurement rate of all channels, an integer (decimals are cut off).
- Save time series: whether the time series are saved. If only the post-processed values such as Min or Max are of
  interest, switching it off avoids the 1D data file with the full time series. The data can still be post-processed
  by other modules like Calc or CustomFunction.
- Filter: applied to all selected channels. "None" switches the filter off, "As is" leaves it unchanged, "Moving
  average" uses the integer between 2 and 2000 from the field "Moving average", "Adaptive filter (GSX modules only)"
  works only for GSX temperature modules and uses the field "Adaptive filter", which must hold 4 comma-separated
  numbers: TcLow, TcHigh, Threshold and Proportional Bandwidth.
- Min, Max, Mean, Slope: post-processing of the time series of the current measurement point.

## Measurement Output

Per channel, named after the variable name or the System Slot #Channel string:

- Time: time stamps in seconds since 01.01.1970.
- Values: the measured values in the selected unit.
- Min, Max, Mean (selected unit) and Slope (unit per second), if selected. They are NaN if no data arrived.

## Known limitations

- Sensors cannot be configured with this driver; use the web application of the CoreSens.
- Before the selected channels are enabled, all channels of the CoreSens are disabled.
- Error responses of the CoreSens are written to the debug log, but do not stop the measurement.
- In the finite mode, the acquisition runs within the point; the driver waits at most the acquisition time plus 5 s
  for it to complete.
