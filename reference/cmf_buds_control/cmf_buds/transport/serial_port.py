"""Bluetooth SPP transport over a Windows COM port (pyserial).

Windows exposes an SPP service as a "Standard Serial over Bluetooth link" COM
port once the service is enabled for the paired device. Ear-web itself talks
SPP over a serial endpoint, and this path avoids the WinRT StreamSocket quirk
where a write aborts a long-pending read on the same socket.

The port is discovered from the device's MAC address in the registry
(``HKLM\\SYSTEM\\CurrentControlSet\\Enum\\BTHENUM\\{SPP-UUID}_*\\<instance>
\\Device Parameters\\PortName``), so no manual configuration is needed as long
as the SPP service is enabled for the buds.
"""

from __future__ import annotations

import asyncio
import logging
import winreg

import serial

log = logging.getLogger(__name__)

# {00001101-0000-1000-8000-00805f9b34fb} = Serial Port Profile
_SPP_UUID = "00001101-0000-1000-8000-00805f9b34fb"
_BTHENUM = r"SYSTEM\CurrentControlSet\Enum\BTHENUM"


def find_spp_port(address: int) -> str | None:
    """Return the COM port Windows assigned to the device's SPP service."""
    mac = f"{address:012X}"

    def _scan(root) -> str | None:
        try:
            keys = winreg.EnumKey
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    service_key = winreg.OpenKey(root, keys(root, i))
                except OSError:
                    continue
                # instance names look like
                # 8&1b2d826b&2&2CBEEE94DDCC_C00000000
                try:
                    instances = winreg.QueryInfoKey(service_key)[0]
                    for j in range(instances):
                        instance = winreg.OpenKey(service_key, winreg.EnumKey(service_key, j))
                        name = winreg.QueryInfoKey(instance)[2]
                        if mac in name.upper():
                            try:
                                params = winreg.OpenKey(instance, "Device Parameters")
                                port, _ = winreg.QueryValueEx(params, "PortName")
                                return str(port)
                            except OSError:
                                pass
                except OSError:
                    pass
        except OSError:
            pass
        return None

    try:
        base = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _BTHENUM)
    except OSError:
        return None
    try:
        # service subkeys: {00001101-...}_LOCALMFG&005d, ...
        count = winreg.QueryInfoKey(base)[0]
        for i in range(count):
            sub = winreg.EnumKey(base, i)
            if not sub.lower().startswith(_SPP_UUID):
                continue
            try:
                key = winreg.OpenKey(base, sub)
            except OSError:
                continue
            port = _scan(key)
            if port:
                return port
    finally:
        winreg.CloseKey(base)
    return None


class SerialTransport:
    def __init__(self, port: str, baud: int = 9600) -> None:
        self._port_name = port
        self._baud = baud
        self._serial: serial.Serial | None = None
        # asyncio keeps only a weak reference to tasks; hold the read loop
        self._read_task: asyncio.Task | None = None
        self.on_data = None  # callback(bytes)
        self.on_closed = None  # callback()

    @property
    def address(self) -> str:
        return self._port_name

    async def open(self) -> None:
        loop = asyncio.get_running_loop()
        self._serial = await loop.run_in_executor(
            None, lambda: serial.Serial(self._port_name, self._baud, timeout=0.05)
        )
        self._read_task = asyncio.get_running_loop().create_task(self._read_loop())

    async def _read_loop(self) -> None:
        serial_device = self._serial
        loop = asyncio.get_running_loop()
        try:
            while self._serial is not None and self._serial.is_open:
                data = await loop.run_in_executor(None, serial_device.read, 512)
                if data and self.on_data:
                    self.on_data(data)
        except Exception as exc:
            log.debug("serial read loop ended: %r", exc)
        finally:
            await self.close()
            if self.on_closed:
                self.on_closed()

    async def write(self, data: bytes) -> None:
        serial_device = self._serial
        if serial_device is None or not serial_device.is_open:
            raise ConnectionError("transport is closed")
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, serial_device.write, data)

    async def close(self) -> None:
        serial_device, self._serial = self._serial, None
        if serial_device is not None and serial_device.is_open:
            try:
                serial_device.close()
            except Exception:
                pass
