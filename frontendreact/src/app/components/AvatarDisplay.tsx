import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Mic, MicOff, Volume2, VolumeX } from 'lucide-react';
// D-ID source image — same photo used for the talking avatar
const avaDoctorImage = 'https://i.postimg.cc/xTtnwW0n/Capture-d-ecran-2026-05-03-132249.png';

interface AvatarDisplayProps {
  isRecording: boolean;
  isLoading?: boolean;
  isSpeaking?: boolean;
  isMuted: boolean;
  onToggleMute: () => void;
  onToggleRecording: () => void;
  onVideoEnded?: () => void;
  onVideoPlay?: () => void;
  sessionTime: number;
  langFlag?: string;
  langLabel?: string;
  didVideoUrl?: string | null;
  role?: string;
}

export default function AvatarDisplay({
  isRecording,
  isLoading,
  isSpeaking,
  isMuted,
  onToggleMute,
  onToggleRecording,
  onVideoEnded,
  onVideoPlay,
  sessionTime,
  langFlag = '🌐',
  langLabel = 'Auto',
  role = 'Pharmacist',
  didVideoUrl = null,
}: AvatarDisplayProps) {
  const [waveHeights, setWaveHeights] = useState<number[]>(Array.from({ length: 20 }, () => 10));

  useEffect(() => {
    if (!isRecording && !isLoading && !isSpeaking) return;
    const interval = setInterval(() => {
      setWaveHeights(Array.from({ length: 20 }, () => 8 + Math.random() * 38));
    }, 100);
    return () => clearInterval(interval);
  }, [isRecording, isLoading, isSpeaking]);

  const minutes = Math.floor(sessionTime / 60);
  const seconds = String(sessionTime % 60).padStart(2, '0');

  return (
    <div style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', background: '#0f2e3a' }}>
      <motion.div 
        animate={isSpeaking ? { 
          boxShadow: [
            '0 0 20px rgba(32,170,153,0.3)',
            '0 0 60px rgba(32,170,153,0.7)',
            '0 0 20px rgba(32,170,153,0.3)'
          ],
          scale: [1, 1.02, 1]
        } : { 
          boxShadow: '0 10px 40px rgba(0,0,0,0.4)',
          scale: 1 
        }}
        transition={isSpeaking ? { 
          duration: 2, 
          repeat: Infinity, 
          ease: "easeInOut" 
        } : { duration: 0.3 }}
        style={{ 
          width: '90%', 
          maxWidth: 600, 
          aspectRatio: '16/9', 
          position: 'relative', 
          borderRadius: 24, 
          overflow: 'hidden', 
          background: '#000', 
          border: isSpeaking ? '3px solid #20AA99' : '1px solid rgba(255,255,255,0.1)',
        }}
      >
        {didVideoUrl ? (
          <video
            key={didVideoUrl}
            src={didVideoUrl}
            autoPlay
            playsInline
            muted={isMuted}
            onPlay={onVideoPlay}
            onEnded={onVideoEnded}
            style={{ width: '100%', height: '100%', objectFit: 'cover', zIndex: 2 }}
          />
        ) : (
          <motion.img 
            animate={isSpeaking ? { scale: 1.1, filter: 'brightness(1.1) contrast(1.1)' } : { scale: 1, filter: 'none' }}
            transition={{ duration: 0.5 }}
            src={avaDoctorImage} 
            alt="AVA" 
            style={{ 
              width: '100%', 
              height: '100%', 
              objectFit: 'cover', 
              zIndex: 1, 
              opacity: isLoading ? 0.6 : 1,
            }} 
          />
        )}

        {/* Visual Pulse Overlay */}
        {isSpeaking && (
          <div style={{ 
            position: 'absolute', 
            inset: 0, 
            background: 'radial-gradient(circle, rgba(32,170,153,0.15) 0%, transparent 70%)',
            animation: 'speakingPulse 1.5s infinite',
            zIndex: 5
          }} />
        )}
        
        {/* Waveform */}
        <div style={{ position: 'absolute', bottom: 12, left: 0, right: 0, display: 'flex', justifyContent: 'center', gap: 4, zIndex: 10 }}>
          {waveHeights.map((h, i) => (
            <div key={i} style={{ 
              width: 4, 
              height: (isRecording || isLoading || isSpeaking) ? h : 10, 
              background: isRecording ? '#ef4444' : '#20AA99', 
              borderRadius: 2, 
              transition: 'height 0.1s ease',
              opacity: isSpeaking ? 1 : 0.6
            }} />
          ))}
        </div>

        {/* Status Overlay */}
        {isLoading && (
          <div style={{ position: 'absolute', inset: 0, background: 'rgba(0,0,0,0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 20, backdropFilter: 'blur(4px)' }}>
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12 }}>
              <div style={{ width: 40, height: 40, border: '4px solid #20AA99', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 1s linear infinite' }} />
              <span style={{ color: '#fff', fontSize: 12, fontWeight: 900, textTransform: 'uppercase', letterSpacing: '0.2em' }}>AVA is preparing...</span>
            </div>
          </div>
        )}
      </motion.div>

      <style>{`
        @keyframes speakingPulse {
          0% { opacity: 0.3; transform: scale(0.95); }
          50% { opacity: 0.6; transform: scale(1.05); }
          100% { opacity: 0.3; transform: scale(0.95); }
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>

      <div style={{ marginTop: 20, display: 'flex', gap: 15, alignItems: 'center' }}>
        <button 
          onClick={onToggleRecording} 
          disabled={isLoading}
          style={{ 
            padding: '16px 32px', 
            borderRadius: 40, 
            border: 'none', 
            background: isLoading ? '#94a3b8' : (isRecording ? '#ef4444' : '#20AA99'), 
            color: '#fff', 
            fontWeight: 800, 
            cursor: isLoading ? 'not-allowed' : 'pointer',
            opacity: isLoading ? 0.7 : 1,
            transition: 'all 0.3s ease'
          }}
        >
          {isLoading ? 'AVA is thinking...' : (isRecording ? 'Stop' : 'Speak to AVA')}
        </button>
        <button onClick={onToggleMute} style={{ width: 50, height: 50, borderRadius: '50%', border: '1px solid #fff', background: 'transparent', color: '#fff', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          {isMuted ? <VolumeX size={20} /> : <Volume2 size={20} />}
        </button>
        <div style={{ padding: '8px 18px', background: 'rgba(0,0,0,0.3)', borderRadius: 30, color: '#94a3b8', fontSize: 11 }}>
          {minutes}:{seconds} | {langFlag} {langLabel}
        </div>
      </div>
    </div>
  );
}
