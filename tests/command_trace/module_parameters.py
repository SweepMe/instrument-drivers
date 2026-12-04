"""The GUI keys a SweepMe! module adds to the parameters of its driver, with the values of a freshly added module.

SweepMe! hands a driver every widget of its module, not only the keys the driver defines; old drivers read some of
them directly (e.g. parameter["SweepValue"]). SweepMode is left out: its options and default come from the driver.
The module type is the part of the driver name before the first '-'.
"""

from __future__ import annotations

from typing import Any

COMMON: dict[str, Any] = {"Label": "", "Comment": "", "Parameters": None}

SCOPE_CHANNELS: dict[str, Any] = {}
for _n in range(1, 5):
    SCOPE_CHANNELS |= {
        f"Channel{_n}": False,
        f"Channel{_n}_Name": f"Ch{_n}",
        f"Channel{_n}_Range": "As is",
        f"Channel{_n}_Offset": "",
        f"Channel{_n}_Impedance": "",
        f"Channel{_n}_Probe": "",
        f"Channel{_n}_ACDC": "",
        f"Channel{_n}_Coupling": "",
    }

MODULES: dict[str, dict[str, Any]] = {
    "Camera": {
        "SweepValue": "", "AcquisitionShowHide": False, "ImageShowHide": False, "RoiShowHide": False,
        "Trigger": "", "GainAuto": "", "ExposureAuto": "", "PixelFormat": "", "FileFormat": "", "Preset": "",
        "Gain": "", "ExposureTime": "", "Aperture": "", "ISO": "", "Gamma": "", "Compensation": "",
        "BalanceRatioRed": "", "BalanceRatioGreen": "", "BalanceRatioBlue": "", "ImageWidth": "",
        "ImageHeight": "", "ImageOffsetX": "", "ImageOffsetY": "", "KeepLast": False,
    },
    "Logger": {"Channel": ""},
    "NetworkAnalyzer": {
        "Calibration": "", "Terminals": "", "Sparameters": "", "TriggerDelay": "", "FrequencyStart": "",
        "FrequencyEnd": "", "FrequencyStepPoints": "", "SourcePower": "", "SourceAttenuation": "",
        "IFBandwidth": "", "Correction": "", "Trigger": "", "Average": 1,
        "FrequencyStepPointsType": "Linear (steps in Hz)", "Display": False, "ConversionTouchstone": False,
    },
    "Scope": {
        "SweepValue": "", "TriggerShowHide": False, "TriggerSource": "", "TriggerCoupling": "", "TriggerSlope": "",
        "Acquisition": "", "Average": "", "ADCResolution": "", "TriggerLevel": "0.0", "TriggerHysteresis": "0.0",
        "TriggerDelay": "0.0", "TriggerTimeout": "0.0", "TimeOffsetValue": "0.0", "SamplingRateType": "",
        "TimeRange": "", "SamplingRate": "", "TimeRangeValue": "", "VoltageRange": "Voltage range in V:",
        **SCOPE_CHANNELS,
    },
    "Signal": {
        "Channel": "", "SweepValue": "SweepEditor", "SweepEditor": None, "Waveform": "", "OperationMode": "",
        "PeriodFrequency": "Frequency in Hz", "PeriodFrequencyValue": "1000",
        "AmplitudeHiLevel": "Amplitude in V", "AmplitudeHiLevelValue": "1.0",
        "OffsetLoLevel": "Offset in V", "OffsetLoLevelValue": "0.0",
        "DelayPhase": "Phase in deg", "DelayPhaseValue": "0",
        "DutyCyclePulseWidth": "Duty cycle in %", "DutyCyclePulseWidthValue": "50",
        "NumberSteps": "", "RiseTime": "", "FallTime": "", "TimeConstant": "", "Impedance": "Not supported",
        "Trigger": "Not supported", "ArbitraryWaveformFile": ".", "ALC": False,
        "PowerLimitUnit": "Power limit in dBm", "PowerLimit": "", "BurstShowHide": False,
        "BurstSignalRepetitions": "", "BurstDelay": "", "BurstRepetitions": "",
    },
    "SMU": {
        "Channel": "", "SweepValue": "SweepEditor", "SweepEditor": None, "Configuration": "", "RouteOut": "",
        "Speed": "", "Range": "", "RangeVoltage": "", "4wire": False, "Compliance": "100e-6",
        "SkipCompliance": False, "Average": "", "PostProcessingResistance": False,
        "PostProcessingConductance": False, "PostProcessingPower": False, "ShowPulse": False, "CheckPulse": False,
        "PulseCount": "1", "PulseOffLevel": "0", "PulseOnTime": "200e-6", "PulseOffTime": "200e-3",
        "PulsePeriod": "1e-3", "PulseDelay": "0.0", "PulseRiseTime": "100e-9", "PulseFallTime": "100e-9",
        "PulseImpedance": "200e-3", "PulseMeasStart": 50, "PulseMeasTime": 30, "ListSweepCheck": False,
        "ListSweepType": "Sweep", "ListSweepStart": "", "ListSweepEnd": "", "ListSweepStepPointsValue": "",
        "ListSweepHoldtime": "", "ListSweepDelaytime": "", "ListSweepStepPointsType": "Step width",
        "ListSweepDual": False, "ListSweepCustomValues": "",
    },
    "Spectrometer": {
        "SweepValue": "SweepEditor", "SweepEditor": None, "Calibration": "", "OptionsShow": True,
        "IntegrationTime": "0.1", "Average": "", "Filter": "Not supported", "Shutter": "", "TriggerShow": False,
        "Trigger": "Not supported", "TriggerDelay": "0.0", "TriggerTimeout": "0.0",
        "IntegrationAutomaticShow": False, "IntegrationTimeAutomatic": False, "IntegrationTimeMax": "10.0",
        "SaturationMinimum": "50.0", "SaturationMaximum": "85.0", "ReferenceSpectrumShow": False,
        "ReferenceStart": False, "ReferenceFile": ".", "ReferenceCustom": "", "PostProcessingCIE1931": False,
        "PostProcessingPeakWavelength": True, "PostProcessingTotalIntensity": True,
    },
    "SpectrumAnalyzer": {
        "Frequency label 1": "Center frequency in Hz:", "Frequency value 1": "1E9",
        "Frequency label 2": "Frequency span in Hz:", "Frequency value 2": "20E6", "Reference level in dBm": "",
        "Resolution bandwidth": "Auto", "Video bandwidth": "Auto", "Trace mode": "None",
        "Trace mode integration type": "Hold time in s:", "Trace mode integration": "0", "Video averaging": False,
    },
    "Switch": {
        "Channel": "", "SweepValue": "SweepEditor", "SweepEditor": None, "SweepBox": None, "Configuration": "",
    },
    "Temperature": {
        "Channel": "", "SweepValue": "SweepEditor", "SweepEditor": None, "SweepBox": None, "TemperatureUnit": "K",
        "Sensor": "", "HeaterRange": "", "Rate": "", "OutputMax": "", "OutputMin": "", "IdleTemperature": "",
        "MeasureT": False, "ReachT": True, "Accuracy": "0.2", "HoldAccuracy": "120", "ZeroPowerAfterSweep": False,
    },
}

MODULES |= {
    "LCRmeter": {
        "Channel": "", "SweepValue": "SweepEditor", "StepValue": "", "SweepEditor": None, "ValueTypeBias": "",
        "ValueBias": "", "Frequency": "1000", "ValueTypeRMS": "", "ValueRMS": "0.02", "OperatingMode": "",
        "Integration": "", "Average": "", "Range": "", "Trigger": "", "TriggerDelay": "", "ALC": "",
        "ExternalBias": False, "ListSweepCheck": False, "ListSweepType": "", "ListSweepStart": "", "ListSweepEnd": "",
        "ListSweepStepPointsType": "", "ListSweepStepPointsValue": "", "ListSweepDual": False,
        "ListSweepCustomValues": "", "ListSweepHoldtime": "", "ListSweepDelaytime": "", "ModulusZ": True,
        "PhaseDeg": True, "PhaseRad": False, "AngularFrequency": False, "Cp": True, "Rp": False, "Gp": False,
        "Lp": False, "Cs": False, "Rs": False, "Gs": False, "Ls": False,
    },
    "LockIn": {
        "Channel": "", "SweepValue": "SweepEditor", "SweepEditor": None, "Source": "", "OscillatorFrequency": "",
        "OscillatorAmplitude": "", "Input": "", "Coupling": "", "Ground": "", "BiasVoltage": "", "Gain": "",
        "Sensitivity": "", "TimeConstant": "", "WaitTimeConstants": "", "Reserve": "", "Slope": "",
        "LowPassFilter": "", "HighPassFilter": "", "Filter1": "", "Filter2": "", "Channel1": "", "Channel2": "",
    },
    "WaferProber": {
        "SweepValueDie": "Die table", "SweepValueSubsite": "Subsite table", "SweepValueWafer": "Wafer table",
        "ProbePlanDie": None, "ProbePlanSubsite": None, "ProbePlanWafer": None, "ProbePlanFile": "",
        "WaferMapShow": False, "WaferMapNotch": "Down", "WaferMapDiameter": "Unknown", "WaferMapPitchX": 0.0,
        "WaferMapPitchY": 0.0, "WaferMapFlipX": False, "WaferMapFlipY": False,
        "WaferMapDieConvention": "SEMI M20 (col,row, origin center)",
    },
    "Robot": {"Channel": "", "GoHomeStart": False, "GoHomeEnd": False, "Axes": None},
    "Monochromator": {
        "SweepValue": "SweepEditor", "Wavelength": "", "EndPosition": "", "Input": "", "Output": "", "Grating": "",
        "Filter": "", "Lamp": "", "BiasLight": "", "SlitInput": "", "SlitOutput": "", "MotorPosition": "",
        "Configuration": "", "SweepEditor": None, "SweepBox": None,
    },
    "DataImport": {"DataFile": "Sweep file", "ImportFile": "."},
}

NO_PARAMETERS_KEY = {"NetworkAnalyzer", "Temperature", "DataImport"}


def module_parameters(driver: str) -> dict[str, Any]:
    """Return the module keys SweepMe! hands to a driver of this module type, with their default values."""
    module = driver.split("-", 1)[0]
    parameters = dict(COMMON) | MODULES.get(module, {})
    if module in NO_PARAMETERS_KEY:
        parameters.pop("Parameters")
    return parameters
