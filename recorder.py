import os
import queue
import tempfile
import threading
from datetime import datetime

import numpy as np
import pyaudiowpatch as pyaudio
import sounddevice as sd
import soundfile as sf

SAMPLE_RATE = 16000
CHANNELS = 1


class Recorder:
    def __init__(self, mode: str = "mic"):
        self.mode = mode
        self._q: queue.Queue = queue.Queue()
        self._recording = False
        self._drain_thread: threading.Thread | None = None
        self._frames: list[np.ndarray] = []
        self._sample_rate = SAMPLE_RATE
        self.current_level: float = 0.0

    def start(self):
        self._recording = True
        self._frames = []

        if self.mode == "system":
            self._start_system()
        else:
            self._start_mic()

        def _drain():
            while self._recording or not self._q.empty():
                try:
                    self._frames.append(self._q.get(timeout=0.1))
                except queue.Empty:
                    continue

        self._drain_thread = threading.Thread(target=_drain, daemon=True)
        self._drain_thread.start()
        print(f"녹음 시작... ({'시스템 오디오' if self.mode == 'system' else '마이크'})")

    def _start_mic(self):
        def _callback(indata, frames, time, status):
            if self._recording:
                self._q.put(indata.copy())
                self.current_level = float(np.sqrt(np.mean(indata ** 2)))

        device_info = sd.query_devices(sd.default.device[0])
        self._sample_rate = int(device_info["default_samplerate"])

        self._sd_stream = sd.InputStream(
            samplerate=self._sample_rate,
            channels=CHANNELS,
            dtype="float32",
            callback=_callback,
        )
        self._sd_stream.start()

    def _start_system(self):
        p = pyaudio.PyAudio()
        self._pa = p

        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        except OSError:
            p.terminate()
            raise RuntimeError("WASAPI를 찾을 수 없습니다. Windows 10/11에서만 지원됩니다.")

        default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])

        device = None
        for loopback in p.get_loopback_device_info_generator():
            if default_speakers["name"] in loopback["name"]:
                device = loopback
                break

        if not device:
            p.terminate()
            raise RuntimeError(
                "WASAPI 루프백 디바이스를 찾을 수 없습니다.\n"
                "Windows 소리 설정 → 재생 탭에서 기본 재생 장치를 확인해주세요."
            )

        self._sample_rate = int(device["defaultSampleRate"])
        channels = device["maxInputChannels"]

        def _pa_callback(in_data, frame_count, time_info, status):
            if self._recording:
                chunk = np.frombuffer(in_data, dtype=np.float32).reshape(-1, channels)
                self._q.put(chunk)
                self.current_level = float(np.sqrt(np.mean(chunk ** 2)))
            return (None, pyaudio.paContinue)

        self._pa_stream = p.open(
            format=pyaudio.paFloat32,
            channels=channels,
            rate=self._sample_rate,
            input=True,
            input_device_index=device["index"],
            stream_callback=_pa_callback,
            frames_per_buffer=1024,
        )
        self._pa_stream.start_stream()

    def stop(self) -> str:
        self._recording = False

        if self.mode == "system":
            self._pa_stream.stop_stream()
            self._pa_stream.close()
            self._pa.terminate()
        else:
            self._sd_stream.stop()
            self._sd_stream.close()

        if self._drain_thread:
            self._drain_thread.join()

        if not self._frames:
            raise RuntimeError("녹음된 데이터가 없습니다.")

        audio = np.concatenate(self._frames, axis=0)

        if audio.ndim > 1:
            audio = audio.mean(axis=1)

        if float(np.sqrt(np.mean(audio ** 2))) < 0.001:
            raise RuntimeError(
                "녹음된 오디오가 무음입니다.\n"
                "시스템 오디오 모드라면 녹음 중에 소리가 재생되고 있어야 합니다.\n"
                "마이크 모드라면 마이크가 연결되어 있는지 확인해주세요."
            )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(tempfile.gettempdir(), f"recording_{timestamp}.wav")
        sf.write(output_path, audio, self._sample_rate)
        print(f"녹음 완료: {output_path}")
        return output_path
