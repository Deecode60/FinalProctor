import React, { useEffect, useRef, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { MonitoringSession } from './MonitoringSession';

/**
 * The invisible monitoring tab opened alongside Moodle during an exam.
 * The student never interacts with this page — it just needs to stay open.
 *
 * States:
 *  loading      → Requesting camera/mic permissions
 *  calibrating  → 10 s baseline calibration before proctoring starts
 *  proctoring   → Active (detection running)
 *  disconnected → WebSocket closed (warn student to refresh)
 *  error        → Permission denied or device not found
 */
export default function MonitoringPage() {
  const { sessionId }          = useParams();
  const [searchParams]         = useSearchParams();
  const token                  = searchParams.get('token');

  const [uiState, setUiState]       = useState('loading');
  const [calibrationLeft, setCalib] = useState(10);
  const [flags, setFlags]           = useState([]);
  const sessionRef                  = useRef(null);
  const videoRef                    = useRef(null);

  // When the student closes the monitoring tab, tell the backend to end the session.
  useEffect(() => {
    if (!sessionId || !token) return;
    const handleUnload = () => {
      try {
        navigator.sendBeacon(
          '/api/sessions/end-by-token/',
          new Blob([JSON.stringify({ token })], { type: 'application/json' }),
        );
      } catch (_) {}
    };
    window.addEventListener('beforeunload', handleUnload);
    return () => window.removeEventListener('beforeunload', handleUnload);
  }, [sessionId, token]);

  useEffect(() => {
    if (!sessionId || !token) {
      setUiState('error');
      return;
    }

    const ms = new MonitoringSession({
      sessionId,
      token,
      onFlag: (flag) => {
        setFlags(prev => [{ ...flag, id: Date.now() }, ...prev].slice(0, 10));
      },
      onCalibration: (remaining) => {
        setCalib(remaining);
        setUiState('calibrating');
      },
      onStatus: (status) => {
        if (status === 'proctoring')   setUiState('proctoring');
        if (status === 'disconnected') setUiState('disconnected');
        if (status === 'error')        setUiState('error');
      },
      onDisconnect: () => setUiState('disconnected'),
    });

    sessionRef.current = ms;

    ms.start()
      .then(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = ms._stream;
        }
      })
      .catch(() => setUiState('error'));

    return () => ms.stop();
  }, [sessionId, token]);

  return (
    <div style={styles.container}>
      {uiState === 'loading' && (
        <StatusCard icon="⏳" title="Setting up proctoring" message="Please allow camera and microphone access when prompted." />
      )}

      {uiState === 'calibrating' && (
        <StatusCard
          icon="📷"
          title="Calibrating..."
          message={`Please look directly at the camera. Proctoring starts in ${calibrationLeft}s.`}
          accent="#2563eb"
        />
      )}

      {uiState === 'proctoring' && (
        <StatusCard
          icon="✅"
          title="Proctoring Active"
          message="You may switch back to your exam. Keep this tab open."
          accent="#16a34a"
        />
      )}

      {uiState === 'disconnected' && (
        <StatusCard
          icon="⚠️"
          title="Connection Lost"
          message="Please refresh this tab to restore proctoring."
          accent="#dc2626"
        />
      )}

      {uiState === 'error' && (
        <StatusCard
          icon="❌"
          title="Setup Failed"
          message="Camera or microphone access was denied. Please allow permissions and reload."
          accent="#dc2626"
        />
      )}

      {/* Hidden video preview for debugging — remove in production */}
      {process.env.NODE_ENV === 'development' && (
        <video
          ref={videoRef}
          autoPlay
          muted
          playsInline
          style={{ width: 160, height: 120, position: 'fixed', bottom: 8, right: 8, opacity: 0.5, borderRadius: 4 }}
        />
      )}
    </div>
  );
}

function StatusCard({ icon, title, message, accent = '#1e40af' }) {
  return (
    <div style={{ ...styles.card, borderTopColor: accent }}>
      <div style={styles.icon}>{icon}</div>
      <h2 style={{ ...styles.title, color: accent }}>{title}</h2>
      <p style={styles.message}>{message}</p>
    </div>
  );
}

const styles = {
  container: {
    minHeight: '100vh',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#f8fafc',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
  },
  card: {
    background: '#fff',
    borderRadius: 12,
    borderTop: '4px solid #1e40af',
    padding: '40px 48px',
    textAlign: 'center',
    maxWidth: 480,
    boxShadow: '0 4px 24px rgba(0,0,0,0.08)',
  },
  icon: {
    fontSize: 48,
    marginBottom: 16,
  },
  title: {
    fontSize: 22,
    fontWeight: 700,
    margin: '0 0 12px',
  },
  message: {
    fontSize: 15,
    color: '#475569',
    lineHeight: 1.6,
    margin: 0,
  },
};
