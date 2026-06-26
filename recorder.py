import os
import queue
import tempfile
import threading
from datetime import datetime

import numpy as np
import sounddevice as sd
import soundfile as sf


SAMPLE_RATE = 16000
CHANNELS = 1


def _get_wasapi_loopback_device() -> int:
    """Find WASAPI loopback device index for system audio capture."""
    devices = sd.query_devices()
    for i, dev in enumerate(devices):
        name = dev["name"].lower()
        hostapi_info = sd.query_hostapis(dev["hostapi"])
        is_wasapi = "wasapi" in hostapi_info["name"].lower()
        is_loopback = "loopback" in name or dev["max_input_channels"] > 0 and is_wasapi
        if is_wasapi and dev["max_input_channels"] > 0 and "loopback" in name:
            return i
    # Fallback: find any WASAPI input with max channels > 0
    for i, dev in enumerate(devices):
        hostapi_info = sd.query_hostapis(dev["hostapi"])
        if "wasapi" in hostapi_info["name"].lower() and dev["max_input_channels"] > 0:
            return i
    return sd.default.device[0]


def list_input_devices() -> list[dict]:
    devices = sd.query_devices()
    result = []
    for i, dev in enumerate(devices):
        if dev["max_input_channels"] > 0:
            result.append({"index": i, "name": dev["name"]})
    return result


class Recorder:
    def __init__(self, mode: str = "mic"):
        """
        mode: 'mic' for microphone, 'system' for WASAPI loopback
        """
        self.mode = mode
        self._q: queue.Queue = queue.Queue()
        self._recording = False
        self._thread: threading.Thread | None = None
        self._frames: list[np.ndarray] = []

    def _callback(self, indata, frames, time, status):
        if self._recording:
            self._q.put(indata.copy())

    def start(self):
        self._recording = True
        self._frames = []

        device_index = (
            _get_wasapi_loopback_device() if self.mode == "system" else sd.default.device[0]
        )

        extra_kwargs = {}
        if self.mode == "system":
            extra_kwargs["extra_settings"] = sd.WasapiSettings(exclusive=False, loopback=True)

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            device=device_index,
            callback=self._callback,
            **extra_kwargs,
        )
        self._stream.start()

        def _drain():
            while self._recording or not self._q.empty():
                try:
                    self._frames.append(self._q.get(timeout=0.1))
                except queue.Empty:
                    continue

        self._thread = threading.Thread(target=_drain, daemon=True)
        self._thread.start()
        print(f"녹음 시작... ({'시스템 오디오' if self.mode == 'system' else '마이크'})")

    def stop(self) -> str:
        self._recording = False
        self._stream.stop()
        self._stream.close()
        if self._thread:
            self._thread.join()

        if not self._frames:
            raise RuntimeError("녹음된 데이터가 없습니다.")

        audio = np.concatenate(self._frames, axis=0)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(tempfile.gettempdir(), f"recording_{timestamp}.wav")
        sf.write(output_path, audio, SAMPLE_RATE)
        print(f"녹음 완료: {output_path}")
        return output_path
