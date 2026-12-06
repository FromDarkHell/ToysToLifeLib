import platform
import sys
import time
import wave
from enum import IntEnum
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple, Union
import usb.core

sys.path.append(str(Path(__file__).resolve().parent.parent))
from util import Color, Colors
from g721 import G721Encoder

USB_IDS: Dict[str, Tuple[int, int]] = {
    "xbox_360": (0x1430, 0x1F17),
    "ps3": (0x1430, 0x0150),
}


class PortalSide(IntEnum):
    RIGHT = 0x00
    TRAP = 0x01
    LEFT = 0x02


class FigureStatus(IntEnum):
    NOT_PRESENT = 0b00
    PRESENT = 0b01
    REMOVED = 0b10
    ADDED = 0b11


class Portal:
    """Represents a Skylanders portal peripheral"""

    MAX_LENGTH = 0x20
    AUDIO_SAMPLE_RATE = 8000

    def __init__(
        self, platform: Union[Literal["xbox_360"], Literal["ps3"]], verbose: bool = True
    ):
        self.verbose = verbose
        self.used_kernel_driver = False

        self.VENDOR_ID, self.PRODUCT_ID = USB_IDS[platform]
        self.platform = platform

        # Initialise USB connection to the device
        self.dev = self._init_usb()

    def __del__(self):
        if self.used_kernel_driver:
            self.dev.attach_kernel_driver(0)  # type: ignore

    def _bytes_to_hex(self, bytes) -> str:
        return " ".join(format(x, "02X") for x in bytes)

    def _init_usb(self):
        """
        Connect to and initialise the portal
        """
        dev: usb.core.Device = usb.core.find(idVendor=self.VENDOR_ID, idProduct=self.PRODUCT_ID)  # type: ignore

        # Double check that the device was found
        if dev is None:
            raise ValueError("Device not found")

        if platform.system() == "Linux":
            if dev.is_kernel_driver_active(0):
                dev.detach_kernel_driver(0)
                self.used_kernel_driver = True

        if self.verbose:
            print(f"Found portal at port #{dev.port_number}")
            print(f"{dev}")

        return dev

    def _send_command(
        self, command: List[int], bExpectResponse: bool = True
    ) -> Optional[List[int]]:
        """
        Sends a command and, if `bExpectResponse`, returns the reply whose first byte
        matches the command byte, or None if it doesn't arrive in time.
        """
        assert len(command) <= Portal.MAX_LENGTH

        packet = command + [0x00] * (Portal.MAX_LENGTH - len(command))

        if self.platform == "xbox_360":
            # The Xbox 360 portal is vendor-specific rather than HID, and takes commands
            # on interrupt OUT 0x02 behind a 0x0B 0x14 header
            packet = [0x0B, 0x14, *packet]

        if self.verbose:
            print(f"Sending packet: {self._bytes_to_hex(packet)}")

        if self.platform == "xbox_360":
            self.dev.write(0x02, packet, timeout=1_000)
        else:
            # HID SET_REPORT: class | interface | host-to-device, output report 0
            self.dev.ctrl_transfer(0x21, 0x09, 0x0200, 0, packet, timeout=1_000)

        if not bExpectResponse:
            return None

        # An activated portal streams 'S' status reports on its own, so we skip
        # anything that isn't the reply to our command
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            response = self._read(timeout=100)
            if response and response[0] == command[0]:
                if self.verbose:
                    print(f"Received response: {self._bytes_to_hex(response)}")
                return response

        return None

    def _read(self, timeout: int) -> Optional[List[int]]:
        try:
            response = list(self.dev.read(0x81, Portal.MAX_LENGTH, timeout=timeout))
        except usb.core.USBTimeoutError:
            return None

        if self.platform == "xbox_360" and response[:2] == [0x0B, 0x14]:
            return response[2:]

        return response

    def connected(self) -> bool:
        dev: usb.core.Device = usb.core.find(idVendor=self.VENDOR_ID, idProduct=self.PRODUCT_ID)  # type: ignore
        if dev == None:
            return False

        return dev.address == self.dev.address

    def reset(self):
        self._send_command([ord("R")])

    def activate(self, bActive: bool = True):
        """Activates the portal, after which it streams 'S' status reports"""
        self._send_command([ord("A"), 0x01 if bActive else 0x00])

    def activate_speaker(self, bEnable: bool = True):
        """Trap Team only. Enables the portal speaker"""
        self._send_command([ord("M"), 0x01 if bEnable else 0x00])

    def clear_pads(self):
        self.switch_pad(None, Colors.BLACK)

    def switch_pad(self, side: Optional[PortalSide], color: Color):
        """
        Changes the color of one (or all) sides immediately
        side: None = Whole portal, otherwise a single side (Trap Team only)
        Use `set_trap_light` for the trap light, it takes a brightness instead
        """
        if side is None:
            self._send_command([ord("C"), *color], bExpectResponse=False)
        else:
            self._send_command([ord("L"), side, *color], bExpectResponse=False)

    def fade_pad(self, side: PortalSide, duration: int, color: Color):
        """
        Trap Team only. Fades a side to `color` over `duration` (u16, 0 is immediate)
        The trap light does not respond to this
        """
        self._send_command([ord("J"), side, *color, duration & 0xFF, duration >> 8])

    def set_trap_light(self, brightness: int):
        """
        Trap Team only. Sets the white trap light brightness, 0x00 is off
        Matches virtual_portal_l from Portal of Flipper
        """
        self._send_command(
            [ord("L"), PortalSide.TRAP, brightness], bExpectResponse=False
        )

    @staticmethod
    def parse_status(response: List[int]) -> List[FigureStatus]:
        # Bytes 1-4 are a little-endian u32 holding 2 bits of status per slot
        status_bits = int.from_bytes(bytes(response[1:5]), "little")
        return [FigureStatus((status_bits >> (i * 2)) & 0b11) for i in range(16)]

    def play_audio(self, wav_path: Path):
        """
        Trap Team only. Streams a 16-bit mono 8 kHz WAV file to the portal speaker
        """
        with wave.open(str(wav_path), "rb") as wav_file:
            if wav_file.getsampwidth() != 2 or wav_file.getnchannels() != 1:
                raise ValueError("Audio must be 16-bit mono PCM")

            sample_rate = wav_file.getframerate()
            samples = wav_file.readframes(wav_file.getnframes())

        if sample_rate != Portal.AUDIO_SAMPLE_RATE:
            print(
                f"Warning: audio is {sample_rate} Hz, the portal plays at {Portal.AUDIO_SAMPLE_RATE} Hz"
            )

        # Both platforms take audio on OUT 0x02 (max 64 bytes).
        header = b""
        if self.platform == "xbox_360":
            header = bytes([0x0B, 0x17])
            samples = G721Encoder().encode(samples)

        chunk_size = 0x40 - len(header)

        self.activate_speaker()

        print(f"Streaming {len(samples)} bytes of audio...")

        # The portal NAKs while its buffer is full, so writing back to back paces itself
        for offset in range(0, len(samples), chunk_size):
            chunk = samples[offset : offset + chunk_size]
            chunk += bytes(chunk_size - len(chunk))
            self.dev.write(0x02, header + chunk, timeout=1_000)

    def sniff(self, attempts: int = 50):
        collections = 0
        while collections < attempts:
            response = self._read(timeout=1_000)
            if not response:
                continue

            collections += 1
            print(f"[{time.time()}]: {bytes(response).hex()}")


if __name__ == "__main__":
    px = Portal("xbox_360")
    time.sleep(0.5)

    px.reset()

    # px.activate_speaker()
    # px._send_command([ord("R")])
    # px.clear_pads()
    # px.switch_pad(PortalSide.LEFT, Color(0x00, 0x00, 0xFF))
    # px.switch_pad(PortalSide.RIGHT, Color(0xFF, 0x00, 0x00))
    # px.switch_pad(None, Color(0x00, 0x00, 0xFF))
    # px.set_trap_light(0xFF)

    # px.fade_pad(PortalSide.LEFT, 0x0100, Colors.GREEN)
    # px.play_audio(Path("./car-short.wav"))

    # px.sniff()
