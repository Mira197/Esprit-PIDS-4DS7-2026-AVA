import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router';
import {
  Mic,
  MicOff,
  MessageSquare,
  Activity,
  ShieldCheck,
  Zap,
  Brain,
  ChevronRight,
  User,
  Bot,
  Loader2,
  Sparkles,
  Download,
  X
} from 'lucide-react';
import { apiService } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import AvatarDisplay from '../../components/AvatarDisplay';
import { toast } from 'sonner';



const CustomAudioPlayer = ({ audioBase64, msgId, autoPlay, onToggleSpeaking }: { audioBase64: string, msgId: number, autoPlay: boolean, onToggleSpeaking: (val: boolean) => void }) => {
  const { ttsSpeed, setTtsSpeed } = useLanguage();
  const [isPlaying, setIsPlaying] = useState(autoPlay);
  const [progress, setProgress] = useState(0);
  const audioRef = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    if (audioRef.current && autoPlay) {
      audioRef.current.playbackRate = ttsSpeed;
      audioRef.current.play().catch(() => setIsPlaying(false));
      onToggleSpeaking(true);
    }
  }, [autoPlay]);

  useEffect(() => {
    if (audioRef.current && isFinite(ttsSpeed)) {
      audioRef.current.playbackRate = ttsSpeed;
    }
  }, [ttsSpeed]);

  const onPlay = () => {
    setIsPlaying(true);
    onToggleSpeaking(true);
  };
  const onPauseOrEnd = () => {
    setIsPlaying(false);
    onToggleSpeaking(false);
  };

  const togglePlay = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  const handleTimeUpdate = () => {
    if (audioRef.current) {
      setProgress((audioRef.current.currentTime / audioRef.current.duration) * 100);
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (audioRef.current) {
      const seekTime = (Number(e.target.value) / 100) * audioRef.current.duration;
      audioRef.current.currentTime = seekTime;
      setProgress(Number(e.target.value));
    }
  };

  const changeSpeed = () => {
    const nextSpeed = ttsSpeed === 1 ? 1.25 : ttsSpeed === 1.25 ? 1.5 : ttsSpeed === 1.5 ? 1.75 : ttsSpeed === 1.75 ? 2 : 1;
    setTtsSpeed(nextSpeed);
  };

  return (
    <div className="mt-4 bg-white border border-[#20AA99]/20 rounded-2xl p-3 flex flex-col gap-2 shadow-[0_4px_12px_rgba(32,170,153,0.05)]">
      <audio
        ref={audioRef}
        src={`data:audio/mpeg;base64,${audioBase64}`}
        onTimeUpdate={handleTimeUpdate}
        onPlay={onPlay}
        onPause={onPauseOrEnd}
        onEnded={onPauseOrEnd}
        className="hidden"
      />

      <div className="flex items-center gap-4">
        <button
          onClick={togglePlay}
          className="w-9 h-9 rounded-full bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white flex items-center justify-center shadow-md hover:shadow-lg transition-all shrink-0"
        >
          {isPlaying ? (
            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16" /><rect x="14" y="4" width="4" height="16" /></svg>
          ) : (
            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" className="ml-0.5"><polygon points="5 3 19 12 5 21 5 3" /></svg>
          )}
        </button>

        <div className="flex-1 flex flex-col gap-1 relative min-w-[120px]">
          <div className="flex items-end gap-[3px] h-5 mb-1 overflow-hidden opacity-40 px-1">
            {[...Array(16)].map((_, i) => (
              <div
                key={i}
                className={`flex-1 bg-gradient-to-t from-[#20AA99] to-[#2F748E] rounded-t-sm transition-all duration-100`}
                style={{
                  height: isPlaying ? `${Math.random() * 80 + 20}%` : '20%',
                  opacity: i < (progress / 100) * 16 ? 1 : 0.2
                }}
              />
            ))}
          </div>
          <input
            type="range"
            min="0"
            max="100"
            value={progress || 0}
            onChange={handleSeek}
            className="absolute bottom-0 w-full h-1 bg-transparent appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:bg-[#20AA99] [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:shadow-md"
            style={{ zIndex: 10 }}
          />
          <div className="absolute bottom-1 w-full h-0.5 bg-slate-100 rounded-full pointer-events-none" />
          <div className="absolute bottom-1 h-0.5 bg-[#20AA99] rounded-full pointer-events-none transition-all" style={{ width: `${progress}%` }} />
        </div>

        <div className="flex items-center gap-2 shrink-0 border-l border-slate-100 pl-3">
          <button
            onClick={changeSpeed}
            className="px-2 py-1 bg-[#F4FBFF] hover:bg-[#E8F6FA] border border-[#20AA99]/10 rounded-md text-[10px] font-black text-[#2F748E] min-w-[36px] text-center transition-colors"
          >
            {ttsSpeed}x
          </button>
        </div>
      </div>
    </div>
  );
};

export function LiveSimulation() {
  const navigate = useNavigate();
  const { language, t, searchHistory, addToSearchHistory, ttsSpeed } = useLanguage();
  const [messages, setMessages] = useState<any[]>([
    { id: 1, sender: 'bot', text: t('sim.greeting'), timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }
  ]);
  const [isRecording, setIsRecording] = useState(false);
  const [inputText, setInputText] = useState('');
  const [voiceMode, setVoiceMode] = useState('normal');
  const [role, setRole] = useState('Pharmacist');
  const [filters, setFilters] = useState({
    budget: 500,
    form: 'All',
    target: 'All',
    rating: 'All',
    language: language.toLowerCase()
  });

  const [results, setResults] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isResultsDrawerOpen, setIsResultsDrawerOpen] = useState(false);
  const [isHistoryDrawerOpen, setIsHistoryDrawerOpen] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [sessionTime, setSessionTime] = useState(0);
  const [didVideoUrl, setDidVideoUrl] = useState<string | null>(null);
  const [isAvatarLoading, setIsAvatarLoading] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);

  useEffect(() => {
    (window as any).__setDIDVideo = (url: string | null) => setDidVideoUrl(url);
    const timer = setInterval(() => setSessionTime(t => t + 1), 1000);
    return () => {
      clearInterval(timer);
      (window as any).__setDIDVideo = undefined;
    };
  }, []);

  useEffect(() => {
    setFilters(prev => ({ ...prev, language: language.toLowerCase() }));
  }, [language]);

  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    if (messagesContainerRef.current) {
      messagesContainerRef.current.scrollTop = messagesContainerRef.current.scrollHeight;
    }
  }, [messages]);

  const handleStartRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) audioChunksRef.current.push(event.data);
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        await processVoiceAudio(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (err) {
      console.error("Microphone access denied:", err);
      toast.error("Microphone access is required.");
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const toggleRecording = () => isRecording ? handleStopRecording() : handleStartRecording();

  const processVoiceAudio = async (audioBlob: Blob) => {
    setIsLoading(true);
    setDidVideoUrl(null);
    try {
      const history = messages.map(m => ({
        role: m.sender === 'user' ? 'user' : 'assistant',
        content: m.text
      }));

      const response = await apiService.processVoice(audioBlob, voiceMode, role, history, filters, results);

      if (response.products) {
        setResults(response.products || []);
        addToSearchHistory(response.user_text || 'Voice Search', response.products.length);
      }

      const botMsgId = Date.now() + 1;
      const newMessages = [];
      if (response.user_text) {
        newMessages.push({
          id: Date.now(),
          sender: 'user',
          text: response.user_text,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        });
      }
      if (response.ava_text) {
        newMessages.push({
          id: botMsgId,
          sender: 'bot',
          text: response.ava_text,
          audio_base64: response.audio_base64,
          isAvatarMessage: false,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        });
      }
      if (newMessages.length > 0) setMessages(prev => [...prev, ...newMessages]);

      if (response.ava_text && response.audio_base64) {
        const detectedLang = response.detected_lang || filters.language || 'fr';
        setIsAvatarLoading(true);

        fetch('http://localhost:8000/api/did/talk', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: response.ava_text.substring(0, 400), lang: detectedLang })
        })
          .then(async r => (r.ok ? r.json() : null))
          .then(data => {
            setIsAvatarLoading(false);
            if (data?.video_url) {
              const proxied = `http://localhost:8000/api/did/video-proxy?url=${encodeURIComponent(data.video_url)}`;
              setDidVideoUrl(proxied);
              setIsSpeaking(true);
              setMessages(prev => prev.map(m =>
                m.id === botMsgId ? { ...m, isAvatarMessage: true } : m
              ));
            }
          })
          .catch(() => setIsAvatarLoading(false));
      }

      if (response.detected_params) {
        const { mode: dMode, role: dRole, budget: dBudget } = response.detected_params;
        if (dMode && ['normal', 'urgent', 'flash'].includes(dMode)) setVoiceMode(dMode);
        if (dRole) setRole(dRole.charAt(0).toUpperCase() + dRole.slice(1));
        if (dBudget) setFilters(prev => ({ ...prev, budget: dBudget }));
      }

    } catch (error) {
      console.error("Voice processing error:", error);
      setIsSpeaking(false);
      setIsAvatarLoading(false);
      setMessages(prev => [...prev, { id: Date.now(), sender: 'bot', text: "An error occurred. Please try again." }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownloadPrescription = async (product: any) => {
    if (!product) return;
    // Search-centric history: product tracking removed
    try {
      const blob = await apiService.exportPrescription(product, language.toLowerCase());
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `ordonnance_${product.name.replace(/\s+/g, '_')}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Prescription download failed", err);
    }
  };

  const handleManualSend = async (text: string) => {
    if (!text.trim()) return;
    
    const userMsgId = Date.now();
    setMessages(prev => [...prev, {
        id: userMsgId,
        sender: 'user',
        text: text,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }]);
    setInputText('');
    setIsLoading(true);
    setDidVideoUrl(null);

    try {
      const currentHistory = [
        ...messages.map(m => ({
          role: m.sender === 'user' ? 'user' : 'assistant',
          content: m.text
        })),
        { role: 'user', content: text }
      ];

      const response = await apiService.processText(text, voiceMode, role, currentHistory, filters, results);

      if (response.products) {
        setResults(response.products || []);
        addToSearchHistory(text, response.products.length);
      }

      const botMsgId = Date.now() + 1;
      if (response.ava_text) {
        setMessages(prev => [...prev, {
          id: botMsgId,
          sender: 'bot',
          text: response.ava_text,
          audio_base64: response.audio_base64,
          isAvatarMessage: false,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }]);

        if (response.audio_base64) {
          const detectedLang = response.detected_lang || filters.language || 'fr';
          setIsAvatarLoading(true);

          fetch('http://localhost:8000/api/did/talk', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: response.ava_text.substring(0, 400), lang: detectedLang })
          })
            .then(async r => (r.ok ? r.json() : null))
            .then(data => {
              setIsAvatarLoading(false);
              if (data?.video_url) {
                const proxied = `http://localhost:8000/api/did/video-proxy?url=${encodeURIComponent(data.video_url)}`;
                setDidVideoUrl(proxied);
                setIsSpeaking(true);
                setMessages(prev => prev.map(m =>
                  m.id === botMsgId ? { ...m, isAvatarMessage: true } : m
                ));
              }
            })
            .catch(() => setIsAvatarLoading(false));
        }
      }

      if (response.detected_params) {
        const { mode: dMode, role: dRole, budget: dBudget } = response.detected_params;
        if (dMode && ['normal', 'urgent', 'flash'].includes(dMode)) setVoiceMode(dMode);
        if (dRole) setRole(dRole.charAt(0).toUpperCase() + dRole.slice(1));
        if (dBudget) setFilters(prev => ({ ...prev, budget: dBudget }));
      }

    } catch (error) {
      console.error("Text processing error:", error);
      setMessages(prev => [...prev, { id: Date.now(), sender: 'bot', text: "An error occurred while processing your request." }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="h-screen max-h-screen flex flex-col gap-4 p-4 overflow-hidden relative" aria-label="Voice Simulation Interface">
      <div className="fixed inset-0 pointer-events-none -z-10">
        <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-[#20AA99]/5 rounded-full blur-[120px]" />
        <div className="absolute bottom-[10%] right-[-5%] w-[30%] h-[30%] bg-[#2F748E]/5 rounded-full blur-[100px]" />
      </div>

      <section className="bg-white/80 backdrop-blur-2xl rounded-[2rem] p-5 border border-white/40 shadow-sm shrink-0">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-lg shadow-[#20AA99]/20">
              <Mic className="text-white" size={24} />
            </div>
            <div>
              <h1 className="text-2xl font-black text-[#2F748E] tracking-tight leading-none uppercase">Voice <span className="text-[#20AA99]">Simulation</span></h1>
              <p className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-[0.2em] mt-1">Medical Intelligence Engine</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {[
              { icon: User, label: 'Role', value: t(`sim.${role.toLowerCase()}`), color: 'text-[#2F748E]' },
              { icon: Zap, label: 'Mode', value: t(`mode.${voiceMode}`), color: 'text-[#20AA99]' },
              { icon: Activity, label: 'Budget', value: `${filters.budget} TND`, color: 'text-[#8ABFA3]' },
            ].map((chip, i) => (
              <div key={i} className="hidden sm:flex items-center gap-3 px-4 py-2 bg-white/60 backdrop-blur-md border border-[#20AA99]/10 rounded-xl shadow-sm transition-all hover:border-[#20AA99]/30">
                <chip.icon size={14} className={chip.color} />
                <div className="flex flex-col">
                  <span className="text-[7px] font-black text-[#2F748E]/40 uppercase tracking-widest leading-none mb-0.5">{chip.label}</span>
                  <span className="text-[10px] font-black text-[#2F748E] uppercase tracking-tighter">{chip.value}</span>
                </div>
              </div>
            ))}
            <button
              onClick={() => setIsHistoryDrawerOpen(true)}
              className="px-4 py-3 bg-white/60 backdrop-blur-md border border-[#20AA99]/20 rounded-xl flex items-center gap-2 hover:bg-white transition-all shadow-sm group"
            >
              <Activity size={14} className="text-[#20AA99] group-hover:rotate-12 transition-transform" />
              <span className="text-[10px] font-black text-[#2F748E] uppercase tracking-widest">History</span>
            </button>
            <button
              onClick={() => navigate('/simulation-config')}
              className="px-6 py-3 bg-gradient-to-r from-[#2F748E] to-[#20AA99] text-white font-black rounded-xl text-[10px] tracking-widest uppercase hover:scale-105 active:scale-95 transition-all shadow-lg shadow-[#20AA99]/20 ml-2"
            >
              {t('sim.exit')}
            </button>
          </div>
        </div>
      </section>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-0">
        <div className="lg:col-span-5 flex flex-col min-h-0">
          <div className="bg-white/80 backdrop-blur-2xl border border-white/40 rounded-[2.5rem] shadow-sm overflow-hidden flex-1 flex flex-col relative group">
            <div className="p-6 flex items-center justify-between shrink-0 relative z-10">
              <div className="flex flex-col">
                <span className="text-[9px] font-black text-[#2F748E]/40 uppercase tracking-[0.3em]">{t('sim.visual_stream')}</span>
                <span className="text-lg font-black text-[#2F748E]">{t('sim.ava_interface')}</span>
              </div>
              <div className="flex items-center gap-3">
                 <div className="flex items-center gap-1 bg-white/40 rounded-full px-3 py-1 border border-white/20">
                    <span className="text-[8px] font-black text-[#2F748E]/60">TTS: {ttsSpeed}x</span>
                 </div>
                 <div className="px-3 py-1 bg-emerald-500 text-white rounded-full flex items-center gap-2 shadow-lg shadow-emerald-500/10 border border-emerald-400/20">
                    <div className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                    <span className="text-[9px] font-black uppercase tracking-widest leading-none">{t('sim.active')}</span>
                 </div>
              </div>
            </div>

            <div className="flex-1 mx-6 mb-6 rounded-[2rem] overflow-hidden bg-slate-50 border border-[#20AA99]/5 relative">
              <AvatarDisplay
                isRecording={isRecording}
                isLoading={isLoading || isAvatarLoading}
                isSpeaking={isSpeaking}
                isMuted={isMuted}
                onToggleMute={() => setIsMuted(m => !m)}
                onToggleRecording={toggleRecording}
                onVideoPlay={() => setIsSpeaking(true)}
                onVideoEnded={() => { setDidVideoUrl(null); setIsSpeaking(false); }}
                sessionTime={sessionTime}
                role={role}
                langFlag={language === 'AR' ? '🇸🇦' : language === 'FR' ? '🇫🇷' : '🇬🇧'}
                langLabel={language === 'AR' ? 'العربية' : language === 'FR' ? 'Français' : 'English'}
                didVideoUrl={didVideoUrl}
              />
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 flex flex-col min-h-0">
          <div className="bg-white/80 backdrop-blur-2xl border border-white/40 rounded-[2.5rem] shadow-sm flex-1 flex flex-col min-h-0 relative overflow-hidden">
            <AnimatePresence>
              {(results?.length || 0) > 0 && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="bg-[#20AA99] text-white overflow-hidden shrink-0"
                >
                  <div className="p-4 flex items-center justify-between px-8">
                    <div className="flex items-center gap-4">
                      <div className="w-8 h-8 rounded-lg bg-white/20 flex items-center justify-center">
                        <Sparkles size={18} />
                      </div>
                      <span className="text-sm font-black uppercase tracking-tight">{(results?.length || 0)} {t('sim.matches_found')}</span>
                    </div>
                    <button
                      onClick={() => setIsResultsDrawerOpen(true)}
                      className="px-4 py-1.5 bg-white text-[#20AA99] text-[9px] font-black uppercase tracking-widest rounded-lg"
                    >
                      {t('sim.show_results')}
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <div
              ref={messagesContainerRef}
              className="flex-1 overflow-y-auto space-y-6 p-8 pr-6 scrollbar-hide"
            >
              {messages.map((msg) => (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  key={msg.id}
                  className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div className={`max-w-[85%] flex flex-col ${msg.sender === 'user' ? 'items-end' : 'items-start'}`}>
                    <div className="flex items-center gap-2 mb-2 text-[9px] font-black text-[#2F748E]/30 uppercase tracking-[0.2em] px-2">
                      {msg.sender === 'user' ? <User size={10} /> : <Brain size={10} />}
                      {msg.sender === 'user' ? t('sim.you') : t('sim.ava')} • {msg.timestamp}
                    </div>

                    <div className={`rounded-3xl p-6 shadow-sm relative overflow-hidden transition-all hover:shadow-md ${msg.sender === 'user'
                        ? 'bg-gradient-to-br from-[#2F748E] to-[#20AA99] text-white rounded-tr-none'
                        : 'bg-white border border-[#20AA99]/10 text-[#2F748E] rounded-tl-none shadow-[0_4px_20px_rgba(32,170,153,0.04)]'
                      }`}>
                      <p className="text-base font-medium leading-relaxed whitespace-pre-wrap">{msg.text}</p>
                      {msg.audio_base64 && (
                        <CustomAudioPlayer
                          audioBase64={msg.audio_base64}
                          msgId={msg.id}
                          onToggleSpeaking={(val) => setIsSpeaking(val)}
                          autoPlay={false}
                        />
                      )}
                    </div>
                  </div>
                </motion.div>
              ))}
              {isLoading && (
                <div className="flex justify-start">
                  <div className="bg-white border border-[#20AA99]/10 rounded-2xl p-5 flex items-center gap-4">
                    <Loader2 className="animate-spin text-[#20AA99]" size={20} />
                    <span className="text-xs font-black text-[#2F748E]/40 uppercase tracking-widest">{t('sim.thinking')}</span>
                  </div>
                </div>
              )}
            </div>

            {/* Clinical Interaction Dock */}


              <div className="bg-white/60 backdrop-blur-3xl border border-[#20AA99]/20 rounded-[2.5rem] p-6 shadow-2xl shadow-[#20AA99]/5 flex items-center justify-between group">
                <div className="flex items-center gap-6">
                  <div className={`w-16 h-16 rounded-2xl flex items-center justify-center transition-all duration-500 shadow-lg ${
                    isRecording 
                      ? 'bg-red-500 shadow-red-500/30 scale-110 animate-pulse' 
                      : 'bg-[#20AA99] shadow-[#20AA99]/30'
                  }`}>
                    <button 
                      onClick={toggleRecording}
                      className="w-full h-full flex items-center justify-center text-white"
                    >
                      {isRecording ? <MicOff size={24} /> : <Mic size={24} />}
                    </button>
                  </div>
                  
                  <div className="flex flex-col">
                    <span className="text-[10px] font-black text-[#20AA99] uppercase tracking-[0.3em] mb-1">
                      {isRecording ? t('sim.active') : t('sim.ava_interface')}
                    </span>
                    <h3 className="text-xl font-black text-[#2F748E] uppercase tracking-tight">
                      {isRecording ? t('sim.stop') : t('sim.speak_to_ava')}
                    </h3>
                  </div>
                </div>

                <div className="flex items-center gap-1 h-8 px-8 border-l border-slate-100">
                  {[...Array(12)].map((_, i) => (
                    <motion.div
                      key={i}
                      animate={isRecording ? { height: [8, 24, 8] } : { height: 8 }}
                      transition={{ duration: 0.5, repeat: Infinity, delay: i * 0.05 }}
                      className={`w-1 rounded-full ${isRecording ? 'bg-red-400' : 'bg-[#20AA99]/20'}`}
                    />
                  ))}
                </div>

                <div className="flex items-center gap-4">
                  <div className="flex flex-col items-end">
                    <span className="text-[9px] font-black text-[#2F748E]/30 uppercase tracking-widest">{t('sim.visual_stream')}</span>
                    <div className="flex items-center gap-2 mt-1">
                      <div className={`w-2 h-2 rounded-full ${isRecording ? 'bg-red-500 animate-ping' : 'bg-[#20AA99]'}`} />
                      <span className="text-[10px] font-black text-[#2F748E] uppercase tracking-tighter">
                        {isLoading ? t('sim.thinking') : (isRecording ? 'Listening...' : 'Standby')}
                      </span>
                    </div>
                  </div>
                </div>
            </div>
          </div>
        </div>
      </div>

      <AnimatePresence>
        {(isResultsDrawerOpen || isHistoryDrawerOpen) && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => { setIsResultsDrawerOpen(false); setIsHistoryDrawerOpen(false); }}
              className="fixed inset-0 bg-[#2F748E]/10 backdrop-blur-md z-[100]"
            />
            <motion.div
              initial={{ x: language === 'AR' ? '-100%' : '100%' }}
              animate={{ x: 0 }}
              exit={{ x: language === 'AR' ? '-100%' : '100%' }}
              transition={{ type: 'spring', damping: 30, stiffness: 300 }}
              className={`fixed ${language === 'AR' ? 'left-0' : 'right-0'} top-0 bottom-0 w-full md:w-[500px] bg-white/90 backdrop-blur-3xl z-[110] shadow-[-20px_0_100px_rgba(0,0,0,0.08)] ${language === 'AR' ? 'border-r' : 'border-l'} border-white/40 flex flex-col`}
              style={{ direction: language === 'AR' ? 'rtl' : 'ltr' }}
            >
              <div className="p-8 flex-1 overflow-y-auto scrollbar-hide">
                <div className={`flex items-center justify-between mb-8 ${language === 'AR' ? 'flex-row-reverse' : ''}`}>
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-xl shadow-[#20AA99]/20">
                      {isHistoryDrawerOpen ? <Activity size={24} className="text-white" /> : <Sparkles size={24} className="text-white" />}
                    </div>
                    <div>
                      <h2 className={`text-2xl font-black text-[#2F748E] tracking-tight uppercase leading-none ${language === 'AR' ? 'text-right' : ''}`}>
                        {isHistoryDrawerOpen ? 'Product History' : 'Candidates'}
                      </h2>
                      <p className={`text-[9px] font-black text-[#20AA99] uppercase tracking-[0.3em] mt-2 ${language === 'AR' ? 'text-right' : ''}`}>
                        {isHistoryDrawerOpen ? `${searchHistory.length} Recently Viewed` : `${results.length} Matches Detected`}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => { setIsResultsDrawerOpen(false); setIsHistoryDrawerOpen(false); }}
                    className="w-10 h-10 rounded-xl bg-white border border-[#2F748E]/10 flex items-center justify-center hover:bg-[#2F748E] hover:text-white transition-all shadow-sm"
                  >
                    <X size={20} />
                  </button>
                </div>

                <div className="space-y-6">
                  {(isHistoryDrawerOpen ? searchHistory : results).map((item, i) => (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: language === 'AR' ? -20 : 20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.1 }}
                      className={`bg-white rounded-[2rem] p-6 border border-[#20AA99]/10 hover:border-[#20AA99]/30 shadow-sm hover:shadow-md transition-all duration-500 cursor-pointer ${isHistoryDrawerOpen ? 'hover:bg-slate-50' : ''}`}
                      onClick={() => isHistoryDrawerOpen && handleManualSend(item.query)}
                    >
                      <div className={`flex items-center justify-between mb-4 ${language === 'AR' ? 'flex-row-reverse' : ''}`}>
                        <h3 className={`text-xl font-black text-[#2F748E] ${language === 'AR' ? 'text-right' : ''}`}>
                          {isHistoryDrawerOpen ? item.query : item.name}
                        </h3>
                        {(isHistoryDrawerOpen ? item.resultsCount !== undefined : item.score) && (
                          <span className="px-3 py-1 bg-[#20AA99] text-white text-[9px] font-black rounded-full uppercase tracking-widest">
                            {isHistoryDrawerOpen ? `${item.resultsCount} matches` : `${item.score}%`}
                          </span>
                        )}
                      </div>

                      {isHistoryDrawerOpen ? (
                        <div className={`flex items-center justify-between ${language === 'AR' ? 'flex-row-reverse' : ''}`}>
                          <span className="text-[9px] font-black text-[#2F748E]/40 uppercase tracking-widest">
                            {new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                          <div className="px-4 py-2 bg-[#2F748E]/5 text-[#2F748E] text-[8px] font-black rounded-xl uppercase tracking-widest">
                            {t('sim.re_search') || 'Re-run Search'}
                          </div>
                        </div>
                      ) : (
                        <>
                          <div className={`flex flex-wrap gap-2 mb-6 ${language === 'AR' ? 'flex-row-reverse justify-end' : ''}`}>
                            <span className="px-3 py-1 bg-[#F4FBFF] text-[#2F748E] rounded-lg text-[9px] font-black uppercase tracking-tighter border border-[#20AA99]/5">{item.form}</span>
                            <span className="px-3 py-1 bg-white text-[#20AA99] rounded-lg text-[9px] font-black uppercase tracking-tighter border border-[#20AA99]/5">{item.brand || 'VITAL'}</span>
                            <span className="px-3 py-1 bg-[#2F748E]/5 text-[#2F748E] rounded-lg text-[9px] font-black uppercase tracking-tighter">{item.price}</span>
                          </div>

                          {item.explanation && (
                            <div className={`bg-[#F4FBFF] p-5 rounded-2xl border border-[#20AA99]/10 relative ${language === 'AR' ? 'text-right' : ''}`}>
                              <div className={`absolute top-6 bottom-6 w-1 bg-gradient-to-b from-[#20AA99] to-[#2F748E] rounded-full ${language === 'AR' ? 'right-0' : 'left-0'}`} />
                              <p className={`text-sm text-[#2F748E] italic leading-relaxed font-medium ${language === 'AR' ? 'pr-6' : 'pl-6'}`}>"{item.explanation}"</p>
                            </div>
                          )}

                          <button
                            onClick={(e) => { e.stopPropagation(); handleDownloadPrescription(item); }}
                            className={`w-full mt-6 py-4 bg-white border-2 border-[#20AA99]/20 text-[#20AA99] font-black rounded-2xl hover:bg-[#20AA99] hover:text-white transition-all uppercase tracking-widest text-[9px] flex items-center justify-center ${language === 'AR' ? 'flex-row-reverse' : ''}`}
                          >
                            <Download size={14} className={language === 'AR' ? 'ml-2' : 'mr-2'} /> {t('sim.download_prescription')}
                          </button>
                        </>
                      )}
                    </motion.div>
                  ))}
                  
                  {isHistoryDrawerOpen && searchHistory.length === 0 && (
                    <div className="text-center py-20">
                      <p className="text-sm font-black text-[#2F748E]/30 uppercase tracking-widest">No history yet</p>
                    </div>
                  )}
                </div>
              </div>

              <div className="p-8 border-t border-[#2F748E]/5 bg-white/60">
                <button className="w-full py-5 bg-gradient-to-r from-[#2F748E] to-[#20AA99] text-white font-black rounded-2xl shadow-2xl shadow-[#20AA99]/30 uppercase tracking-[0.2em] text-xs hover:scale-[1.02] active:scale-[0.98] transition-all">
                  {isHistoryDrawerOpen ? 'Clear All History' : 'Export Intelligence Report'}
                </button>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </main>
  );
}
