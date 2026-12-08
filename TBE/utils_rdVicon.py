"""Read raw COP signals from a Vicon DataStream client."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vicon_dssdk import ViconDataStream


@dataclass
class ViconFrameSignals:
    """Raw per-frame readings from Vicon."""

    cop_r: float = 0.0
    cop_l: float = 0.0
    frame_number: int = 0


# (device_name, output_name, component_name) of the COP Cy outputs, per client.
# Looked up once instead of on every frame.
_COP_OUTPUTS: dict = {}


def connect_vicon(host: str) -> ViconDataStream.Client:
    """Connect to Vicon and enable device data."""
    from vicon_dssdk import ViconDataStream

    client = ViconDataStream.Client()
    client.Connect(host)
    client.SetBufferSize(1)
    client.EnableDeviceData()
    # Set once here. It used to be set again after every frame, which sends a
    # command to the Vicon server each time and slows the loop.
    client.SetStreamMode(ViconDataStream.Client.StreamMode.EServerPush)
    return client


def wait_for_frame(client: ViconDataStream.Client, timeout: int = 50) -> int:
    """Block until the next Vicon frame is available."""
    from vicon_dssdk import ViconDataStream

    has_frame = False
    remaining = timeout
    while not has_frame:
        try:
            if client.GetFrame():
                has_frame = True
            remaining -= 1
            if remaining < 0:
                print("Failed to get frame")
                sys.exit(1)
        except ViconDataStream.DataStreamException:
            client.GetFrame()

    return client.GetFrameNumber()


def _find_cop_outputs(client: ViconDataStream.Client) -> list:
    """List the Cy outputs of the devices named Right and Left."""
    outputs = []
    for device_name, _device_type in client.GetDeviceNames():
        if device_name not in ("Right", "Left"):
            continue
        for output_name, component_name, _unit in client.GetDeviceOutputDetails(device_name):
            if component_name == "Cy":
                outputs.append((device_name, output_name, component_name))
    return outputs


def read_cop_from_vicon(client: ViconDataStream.Client) -> tuple[float, float]:
    """Read raw COP Y from Vicon devices named Right and Left."""
    outputs = _COP_OUTPUTS.get(id(client))
    if not outputs:
        outputs = _find_cop_outputs(client)
        if outputs:
            _COP_OUTPUTS[id(client)] = outputs
    cop_right, cop_left = 0.0, 0.0
    for device_name, output_name, component_name in outputs:
        values, _occluded = client.GetDeviceOutputValues(
            device_name, output_name, component_name
        )
        if device_name == "Right":
            cop_right = float(values[0])
        else:
            cop_left = float(values[0])
    return cop_right, cop_left


def read_frame_signals(
    client: ViconDataStream.Client,
    timeout: int = 50,
) -> ViconFrameSignals:
    """Wait for the next frame and read raw COP values."""
    frame_number = wait_for_frame(client, timeout=timeout)
    cop_r, cop_l = read_cop_from_vicon(client)
    return ViconFrameSignals(cop_r=cop_r, cop_l=cop_l, frame_number=frame_number)
