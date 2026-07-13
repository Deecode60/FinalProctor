"""
Audio voice activity detection for exam proctoring.

Uses Google's webrtcvad engine to distinguish human speech from background
noise (fans, keyboards, ambient sounds). Only sustained speech (>=2 seconds)
triggers an event — brief sounds like coughs and chair scrapes are ignored.

Runs in a daemon thread so audio processing never blocks the video loop.
Communicates with the main thread via queue.Queue().

Evidence: when speech is detected, a rolling pre-event audio buffer plus
3 seconds of post-event audio are saved as a WAV file. No visual snapshot
is saved — the audio clip IS the evidence.

Install requirements:
    pip install pyaudio webrtcvad
"""
import collections
import queue
import threading
import time

try:
    import pyaudio
    import webrtcvad
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False


class AudioDetector:
    SAMPLE_RATE    = 16000   # Hz — webrtcvad supports 8000 / 16000 / 32000
    FRAME_MS       = 30      # ms per frame — webrtcvad supports 10 / 20 / 30
    VAD_MODE       = 2       # 0 (lenient) → 3 (strict) — mode 2 catches normal speech
    TRIGGER_SECS   = 1.5     # sustained speech required before flagging
    PRE_SECS       = 4.0     # seconds of audio buffered before the flag fires
    POST_SECS      = 3.0     # seconds recorded after the flag fires
    COOLDOWN       = 8.0     # minimum seconds between consecutive audio flags

    def __init__(self, event_queue: queue.Queue):
        self._q       = event_queue
        self._running = False
        self._thread  = None

    @property
    def available(self) -> bool:
        return AUDIO_AVAILABLE

    def start(self) -> bool:
        if not AUDIO_AVAILABLE:
            print("[Audio] pyaudio or webrtcvad not installed — audio detection disabled")
            return False
        self._running = True
        self._thread  = threading.Thread(target=self._run, daemon=True, name="audio-vad")
        self._thread.start()
        print(f"[Audio] VAD started  mode={self.VAD_MODE}  trigger={self.TRIGGER_SECS}s")
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3.0)

    # ── Internal VAD loop (runs in background thread) ─────────────────────────
    def _run(self):
        vad = webrtcvad.Vad(self.VAD_MODE)
        pa  = pyaudio.PyAudio()

        frame_samples  = int(self.SAMPLE_RATE * self.FRAME_MS / 1000)
        pre_maxframes  = int(self.PRE_SECS  * 1000 / self.FRAME_MS)
        trigger_frames = int(self.TRIGGER_SECS * 1000 / self.FRAME_MS)
        post_maxframes = int(self.POST_SECS * 1000 / self.FRAME_MS)

        pre_buffer   = collections.deque(maxlen=pre_maxframes)
        speech_count = 0
        triggered    = False
        post_collect : list = []
        post_remain  = 0
        pre_snapshot : list = []
        last_trigger = -self.COOLDOWN   # allow first trigger immediately

        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=self.SAMPLE_RATE,
                input=True,
                frames_per_buffer=frame_samples,
            )
        except Exception as e:
            print(f"[Audio] cannot open microphone: {e}")
            pa.terminate()
            return

        try:
            while self._running:
                try:
                    raw = stream.read(frame_samples, exception_on_overflow=False)
                except Exception:
                    continue

                pre_buffer.append(raw)

                try:
                    is_speech = vad.is_speech(raw, self.SAMPLE_RATE)
                except Exception:
                    is_speech = False

                # ── Collect post-event audio ───────────────────────────────
                if post_remain > 0:
                    post_collect.append(raw)
                    post_remain -= 1
                    if post_remain == 0:
                        # Send all frames to main thread for WAV saving
                        self._q.put({
                            "type":         "audio_ready",
                            "trigger_time": last_trigger,
                            "frames":       pre_snapshot + post_collect,
                            "sample_rate":  self.SAMPLE_RATE,
                        })
                        post_collect = []
                        triggered    = False
                    continue

                # ── Accumulate speech evidence ─────────────────────────────
                if is_speech:
                    speech_count += 1
                else:
                    speech_count = max(0, speech_count - 2)  # gradual decay on silence

                if speech_count >= trigger_frames and not triggered:
                    now = time.time()
                    if now - last_trigger >= self.COOLDOWN:
                        triggered    = True
                        last_trigger = now
                        pre_snapshot = list(pre_buffer)
                        post_remain  = post_maxframes
                        # Notify main thread immediately — WAV arrives later via audio_ready
                        self._q.put({"type": "voice_detected", "trigger_time": now})

        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()
