"""SMU-aSpectSystems_idSMUx is not traced: it talks to the SMU through the vendored aspectdeviceengine library."""

from case import Case

CASE = Case(not_covered="vendored aspectdeviceengine library; compared with a fake engine instead")
