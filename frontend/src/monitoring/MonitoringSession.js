/**
 * MonitoringSession
 *
 * Manages the entire lifecycle of a proctoring session from the student's
 * browser tab:
 *  - WebSocket connection to /ws/monitor/<sessionId>/
 *  - Webcam video capture + frame sending
 *  - Microphone audio capture + chunk sending
 *  - Browser event detection (tab switch, focus loss, fullscreen exit)
 *  - 10-second rolling video buffer (MediaRecorder) for flag snippets
 *  - 10-second calibration phase before proctoring starts
 *
 * Usage:
 *   const session = new MonitoringSession({ sessionId, token, onFlag, onCalibration, onDisconnect });
 *   await session.start();
 *   session.stop();
 */

const WS_BASE = import.meta.env.VITE_WS_URL || `ws://${window.location.host}`;
const VIDEO_FRAME_INTERVAL_MS = 3000;   // send one frame every 3 seconds (CPU inference takes ~3-5s)
const AUDIO_CHUNK_INTERVAL_MS  = 3000;  // send 3 s of audio at a time
const SNAPSHOT_INTERVAL_MS     = 45000; // periodic snapshot every 45 s
const CALIBRATION_SECS         = 10;
const ROLLING_BUFFER_SECS      = 10;    // seconds of video kept in rolling buffer

const VIDEO_CONSTRAINTS = {
  video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
  audio: { sampleRate: 16000, channelCount: 1, echoCancellation: false },
};

export class MonitoringSession {
  constructor({ sessionId, token, onFlag, onCalibration, onStatus, onDisconnect }) {
    this.sessionId     = sessionId;
    this.token         = token;
    this.onFlag        = onFlag        || (() => {});
    this.onCalibration = onCalibration || (() => {});
    this.onStatus      = onStatus      || (() => {});
    this.onDisconnect  = onDisconnect  || (() => {});

    this._ws              = null;
    this._stream          = null;
    this._videoEl         = null;
    this._canvas          = document.createElement('canvas');
    this._ctx             = this._canvas.getContext('2d');
    this._frameTimer      = null;
    this._audioCtx        = null;
    this._audioProcessor  = null;
    this._snapshotTimer   = null;
    this._calibrateTimer  = null;
    this._isCalibrating   = false;
    this._isActive        = false;
    this._rollingChunks   = [];   // { blob, ts }[]
    this._recorder        = null;
    this._pendingFlagSnip = false;
    this._audioBuffer     = [];   // Float32Array chunks accumulated between flushes
  }

  // ── Public API ──────────────────────────────────────────────────────────────

  async start() {
    this._stream = await navigator.mediaDevices.getUserMedia(VIDEO_CONSTRAINTS);
    this._attachVideoElement();
    this._connectWebSocket();
    this._startRollingBuffer();
    this._startBrowserEventListeners();
    this._runCalibration();
  }

  stop() {
    this._isActive = false;
    this._teardown();
  }

  // ── WebSocket ───────────────────────────────────────────────────────────────

  _connectWebSocket() {
    const url = `${WS_BASE}/ws/monitor/${this.sessionId}/?token=${this.token}`;
    this._ws = new WebSocket(url);

    this._ws.onopen = () => {
      this.onStatus('connected');
      this._startPing();
    };

    this._ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        this._handleServerMessage(msg);
      } catch (_) {}
    };

    this._ws.onclose = (evt) => {
      this.onStatus('disconnected');
      this.onDisconnect(evt.code);
    };

    this._ws.onerror = () => {
      this.onStatus('error');
    };
  }

  _handleServerMessage(msg) {
    switch (msg.type) {
      case 'flag':
        this.onFlag(msg);
        this._captureSnippetOnFlag();
        break;
      case 'calibrating':
        this.onCalibration(msg.remaining);
        break;
      case 'pong':
        break;
      default:
        break;
    }
  }

  _send(payload) {
    if (this._ws && this._ws.readyState === WebSocket.OPEN) {
      this._ws.send(JSON.stringify(payload));
    }
  }

  _startPing() {
    this._pingInterval = setInterval(() => {
      this._send({ type: 'ping' });
    }, 30000);
  }

  // ── Calibration ─────────────────────────────────────────────────────────────

  _runCalibration() {
    this._isCalibrating = true;
    let remaining = CALIBRATION_SECS;
    this.onCalibration(remaining);

    this._calibrateTimer = setInterval(() => {
      remaining -= 1;
      this.onCalibration(remaining);
      if (remaining <= 0) {
        clearInterval(this._calibrateTimer);
        this._isCalibrating = false;
        this._isActive = true;
        this._startVideoFrameSender();
        this._startAudioChunkSender();
        this._startSnapshotTimer();
        this.onStatus('proctoring');
      }
    }, 1000);
  }

  // ── Video ───────────────────────────────────────────────────────────────────

  _attachVideoElement() {
    this._videoEl = document.createElement('video');
    this._videoEl.srcObject = this._stream;
    this._videoEl.muted = true;
    this._videoEl.playsInline = true;
    this._videoEl.play();
  }

  _startVideoFrameSender() {
    this._frameTimer = setInterval(() => {
      if (!this._isActive) return;
      this._sendVideoFrame();
    }, VIDEO_FRAME_INTERVAL_MS);
  }

  _sendVideoFrame() {
    const video = this._videoEl;
    if (!video || video.readyState < 2) return;

    this._canvas.width  = video.videoWidth  || 640;
    this._canvas.height = video.videoHeight || 480;
    this._ctx.drawImage(video, 0, 0, this._canvas.width, this._canvas.height);

    this._canvas.toBlob((blob) => {
      if (!blob) return;
      const reader = new FileReader();
      reader.onloadend = () => {
        const b64 = reader.result.split(',')[1];
        this._send({ type: 'video_frame', data: b64 });
      };
      reader.readAsDataURL(blob);
    }, 'image/jpeg', 0.7);
  }

  _startSnapshotTimer() {
    this._snapshotTimer = setInterval(() => {
      if (!this._isActive) return;
      this._sendPeriodicSnapshot();
    }, SNAPSHOT_INTERVAL_MS);
  }

  _sendPeriodicSnapshot() {
    const video = this._videoEl;
    if (!video || video.readyState < 2) return;

    this._canvas.width  = video.videoWidth  || 640;
    this._canvas.height = video.videoHeight || 480;
    this._ctx.drawImage(video, 0, 0, this._canvas.width, this._canvas.height);

    this._canvas.toBlob((blob) => {
      if (!blob) return;
      const reader = new FileReader();
      reader.onloadend = () => {
        const b64 = reader.result.split(',')[1];
        this._send({ type: 'periodic_snapshot', data: b64 });
      };
      reader.readAsDataURL(blob);
    }, 'image/jpeg', 0.85);
  }

  // ── Audio ───────────────────────────────────────────────────────────────────

  _startAudioChunkSender() {
    try {
      this._audioCtx = new AudioContext({ sampleRate: 16000 });
      const source = this._audioCtx.createMediaStreamSource(this._stream);

      this._audioProcessor = this._audioCtx.createScriptProcessor(4096, 1, 1);
      this._audioProcessor.onaudioprocess = (e) => {
        if (!this._isActive) return;
        const float32 = e.inputBuffer.getChannelData(0);
        this._audioBuffer.push(new Float32Array(float32));
      };

      source.connect(this._audioProcessor);
      this._audioProcessor.connect(this._audioCtx.destination);

      this._audioFlushTimer = setInterval(() => {
        if (!this._isActive || this._audioBuffer.length === 0) return;
        this._flushAudioBuffer();
      }, AUDIO_CHUNK_INTERVAL_MS);
    } catch (err) {
      console.warn('Audio capture unavailable:', err);
    }
  }

  _flushAudioBuffer() {
    const chunks = this._audioBuffer.splice(0);
    const totalLen = chunks.reduce((s, c) => s + c.length, 0);
    const merged = new Float32Array(totalLen);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.length;
    }

    // Convert float32 → int16 PCM
    const pcm = new Int16Array(merged.length);
    for (let i = 0; i < merged.length; i++) {
      pcm[i] = Math.max(-32768, Math.min(32767, Math.round(merged[i] * 32767)));
    }

    const b64 = _arrayBufferToBase64(pcm.buffer);
    this._send({ type: 'audio_chunk', data: b64 });
  }

  // ── Rolling buffer (10 s video snippet on flag) ───────────────────────────

  _startRollingBuffer() {
    if (!window.MediaRecorder) return;

    const mimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9')
      ? 'video/webm;codecs=vp9'
      : 'video/webm';

    this._recorder = new MediaRecorder(this._stream, { mimeType, videoBitsPerSecond: 500_000 });

    this._recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) {
        this._rollingChunks.push({ blob: e.data, ts: Date.now() });
        // Keep only the last ROLLING_BUFFER_SECS worth
        const cutoff = Date.now() - ROLLING_BUFFER_SECS * 1000;
        while (this._rollingChunks.length > 0 && this._rollingChunks[0].ts < cutoff) {
          this._rollingChunks.shift();
        }
      }
    };

    this._recorder.start(1000); // timeslice: collect chunks every 1 s
  }

  _captureSnippetOnFlag() {
    if (this._pendingFlagSnip || !this._recorder) return;
    this._pendingFlagSnip = true;

    // Collect 5 more seconds after the flag
    setTimeout(() => {
      const currentChunks = [...this._rollingChunks.map(c => c.blob)];
      const snippetBlob = new Blob(currentChunks, { type: this._recorder.mimeType });
      const reader = new FileReader();
      reader.onloadend = () => {
        const b64 = reader.result.split(',')[1];
        this._send({ type: 'flag_snippet', data: b64 });
        this._pendingFlagSnip = false;
      };
      reader.readAsDataURL(snippetBlob);
    }, 5000);
  }

  // ── Browser event listeners ──────────────────────────────────────────────

  _startBrowserEventListeners() {
    this._onVisibilityChange = () => {
      if (document.hidden && this._isActive) {
        this._send({ type: 'browser_event', event: 'tab_hidden' });
      }
    };

    this._onBlur = () => {
      if (this._isActive) {
        this._send({ type: 'browser_event', event: 'focus_lost' });
      }
    };

    this._onFullscreenChange = () => {
      if (!document.fullscreenElement && this._isActive) {
        this._send({ type: 'browser_event', event: 'fullscreen_exit' });
      }
    };

    this._onCopy = () => {
      if (this._isActive) this._send({ type: 'browser_event', event: 'copy_attempt' });
    };

    this._onPaste = () => {
      if (this._isActive) this._send({ type: 'browser_event', event: 'paste_attempt' });
    };

    this._onContextMenu = (e) => {
      if (this._isActive) {
        e.preventDefault();
        this._send({ type: 'browser_event', event: 'right_click' });
      }
    };

    this._onKeydown = (e) => {
      if (!this._isActive) return;
      const suspicious = (
        (e.ctrlKey && ['c', 'v', 'u', 's', 'p', 'f12'].includes(e.key.toLowerCase())) ||
        e.key === 'F12' ||
        (e.ctrlKey && e.shiftKey && ['i', 'j', 'c'].includes(e.key.toLowerCase())) ||
        (e.metaKey && ['c', 'v'].includes(e.key.toLowerCase()))
      );
      if (suspicious) {
        e.preventDefault();
        this._send({ type: 'browser_event', event: 'keyboard_shortcut' });
      }
    };

    document.addEventListener('visibilitychange',  this._onVisibilityChange);
    window.addEventListener('blur',                this._onBlur);
    document.addEventListener('fullscreenchange',  this._onFullscreenChange);
    document.addEventListener('copy',              this._onCopy);
    document.addEventListener('paste',             this._onPaste);
    document.addEventListener('contextmenu',       this._onContextMenu);
    document.addEventListener('keydown',           this._onKeydown);
  }

  _removeBrowserEventListeners() {
    document.removeEventListener('visibilitychange',  this._onVisibilityChange);
    window.removeEventListener('blur',                this._onBlur);
    document.removeEventListener('fullscreenchange',  this._onFullscreenChange);
    document.removeEventListener('copy',              this._onCopy);
    document.removeEventListener('paste',             this._onPaste);
    document.removeEventListener('contextmenu',       this._onContextMenu);
    document.removeEventListener('keydown',           this._onKeydown);
  }

  // ── Teardown ─────────────────────────────────────────────────────────────

  _teardown() {
    clearInterval(this._frameTimer);
    clearInterval(this._snapshotTimer);
    clearInterval(this._calibrateTimer);
    clearInterval(this._audioFlushTimer);
    clearInterval(this._pingInterval);

    this._removeBrowserEventListeners();

    if (this._recorder && this._recorder.state !== 'inactive') {
      this._recorder.stop();
    }
    if (this._audioProcessor) {
      this._audioProcessor.disconnect();
    }
    if (this._audioCtx) {
      this._audioCtx.close();
    }
    if (this._stream) {
      this._stream.getTracks().forEach(t => t.stop());
    }
    if (this._ws && this._ws.readyState <= WebSocket.OPEN) {
      this._ws.close(1000, 'session_ended');
    }
  }
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function _arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return window.btoa(binary);
}
