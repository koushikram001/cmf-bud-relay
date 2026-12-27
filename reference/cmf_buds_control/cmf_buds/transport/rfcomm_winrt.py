"""Bluetooth RFCOMM (SPP) transport over Windows WinRT.

This mirrors what Chrome's Web Serial does inside ear-web: it talks to the
paired buds' SPP service (uuid aeac4a03-dff5-498f-843a-34487cf133eb) through
Windows.Devices.Bluetooth.Rfcomm. The buds must be paired in Windows.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass

from ..device import MODEL_NAMES, SPP_SERVICE_UUID

log = logging.getLogger(__name__)

try:  # pragma: no cover - import guard depends on environment
    from winrt.windows.devices.bluetooth import BluetoothConnectionStatus, BluetoothDevice
    from winrt.windows.devices.bluetooth.rfcomm import RfcommDeviceService, RfcommServiceId
    from winrt.windows.devices.enumeration import DeviceInformation
    from winrt.windows.networking.sockets import StreamSocket
    from winrt.windows.storage.streams import DataReader, DataWriter, InputStreamOptions

    WINRT_AVAILABLE = True
except Exception as exc:  # pragma: no cover
    WINRT_AVAILABLE = False
    _WINRT_IMPORT_ERROR = exc


def _to_bytes(buffer) -> bytes:  # pragma: no cover - thin interop shim
    try:
        return bytes(memoryview(buffer))
    except Exception:
        pass
    try:
        return bytes(buffer)
    except Exception:
        pass
    try:
        return bytes(bytearray(buffer))
    except Exception:
        return bytes(buffer.to_array())


@dataclass(frozen=True)
class PairedBuds:
    name: str
    address: int
    id: str
    is_connected: bool


def _matches_cmf(name: str) -> bool:
    n = name.lower().replace(" ", "")
    return n.startswith("cmf") or "nothing" in n


def score_device(name: str) -> int:
    n = name.lower()
    if n == "cmf buds 2a":
        return 0
    if "cmf buds 2a" in n:
        return 1
    if n in tuple(x.lower() for x in MODEL_NAMES):
        return 2
    if "cmf buds" in n:
        return 3
    if "cmf" in n or "nothing" in n:
        return 4
    return 99


class WinrtRfcommTransport:
    """SPP/RFCOMM byte transport backed by a WinRT StreamSocket."""

    def __init__(self, address: int) -> None:
        if not WINRT_AVAILABLE:
            raise RuntimeError(
                "WinRT projections not available; install the winrt-* packages "
                f"(import error: {_WINRT_IMPORT_ERROR})"
            )
        self._address = address
        self._socket: StreamSocket | None = None
        self._reader: DataReader | None = None
        self._writer: DataWriter | None = None
        self._device: BluetoothDevice | None = None
        # asyncio holds only a weak reference to tasks, so the read-loop task
        # must be kept alive here or it can be GC'd mid-await (which cancels
        # its pending WinRT read and tears the link down seconds after connect)
        self._read_task: asyncio.Task | None = None
        self.on_data = None  # callback(bytes)
        self.on_closed = None  # callback()

    @property
    def address(self) -> int:
        return self._address

    async def open(self) -> None:
        device = await BluetoothDevice.from_bluetooth_address_async(self._address)
        if device is None:
            raise ConnectionError("paired device not found (is it paired in Windows?)")
        self._device = device
        service = await self._get_spp_service(device)
        socket = StreamSocket()
        await socket.connect_async(
            service.connection_host_name, service.connection_service_name
        )
        self._socket = socket

        self._writer = DataWriter(socket.output_stream)
        reader = DataReader(socket.input_stream)
        reader.input_stream_options = InputStreamOptions.PARTIAL
        self._reader = reader
        self._read_task = asyncio.get_running_loop().create_task(self._read_loop())

    @staticmethod
    async def _get_spp_service(device):
        """Locate the buds' SPP service via an AQS query (this SDK has no
        FromServiceIdAsync projection)."""
        service_id = RfcommServiceId.from_uuid(SPP_SERVICE_UUID)
        selector = RfcommDeviceService.get_device_selector_for_bluetooth_device_and_service_id(
            device, service_id
        )
        infos = await DeviceInformation.find_all_async_aqs_filter(selector)
        for info in infos:
            service = await RfcommDeviceService.from_id_async(info.id)
            if service is not None:
                return service
        raise ConnectionError(
            "SPP service not found - take the buds out of the case and retry"
        )

    async def _read_loop(self) -> None:
        reader = self._reader
        try:
            while self._socket is not None:
                loaded = await reader.load_async(512)
                if loaded == 0:
                    break
                buf = bytearray(loaded)
                reader.read_bytes(buf)
                data = bytes(buf)
                if not data:
                    continue
                if self.on_data:
                    self.on_data(data)
        except Exception as exc:
            # ERROR_OPERATION_ABORTED is how WinRT reports a remote hang-up on
            # an RFCOMM socket (see Microsoft's BluetoothRfcommChat sample)
            log.debug("rfcomm read loop ended: %r", exc)
        finally:
            await self.close()
            if self.on_closed:
                self.on_closed()

    async def write(self, data: bytes) -> None:
        writer = self._writer
        if writer is None:
            raise ConnectionError("transport is closed")
        writer.write_bytes(data)
        await writer.store_async()

    async def close(self) -> None:
        self._writer = None
        self._reader = None
        socket, self._socket = self._socket, None
        if socket is not None:
            try:
                socket.close()
            except Exception:
                pass


async def list_paired_devices() -> list[PairedBuds]:
    """Enumerate paired Bluetooth devices, best CMF/Nothing candidates first."""
    if not WINRT_AVAILABLE:
        raise RuntimeError(f"WinRT projections not available ({_WINRT_IMPORT_ERROR})")
    selector = BluetoothDevice.get_device_selector_from_pairing_state(True)
    infos = await DeviceInformation.find_all_async_aqs_filter(selector)
    found: list[PairedBuds] = []
    for info in infos:
        name = info.name or ""
        if not _matches_cmf(name):
            continue
        try:
            device = await BluetoothDevice.from_id_async(info.id)
            if device is None:
                continue
            address = device.bluetooth_address
            connected = device.connection_status == BluetoothConnectionStatus.CONNECTED
        except Exception:
            continue
        found.append(PairedBuds(name=name, address=address, id=info.id, is_connected=connected))
    found.sort(key=lambda d: score_device(d.name))
    return found


async def resolve_target(address: int | None, name_hint: str | None) -> PairedBuds:
    """Pick a paired buds device, preferring an explicit address, then a name hint."""
    devices = await list_paired_devices()
    if not devices:
        raise ConnectionError(
            "no paired CMF/Nothing devices found - pair the buds in Windows settings first"
        )
    if address is not None:
        for device in devices:
            if device.address == address:
                return device
        # address known but not surfaced by enumeration; synthesise
        return PairedBuds(name=name_hint or "CMF device", address=address, id="", is_connected=False)
    if name_hint:
        hint = name_hint.lower()
        exact = [d for d in devices if d.name.lower() == hint]
        if exact:
            return exact[0]
    return devices[0]
