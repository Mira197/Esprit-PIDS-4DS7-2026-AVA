import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router';
import {
  Mic,
  MicOff,
  MessageSquare,
  Settings2,
  Activity,
  ShieldCheck,
  Zap,
  Brain,
  ChevronRight,
  User,
  Bot,
  Loader2,
  Pill,
  ThumbsUp,
  ThumbsDown
} from 'lucide-react';
import { apiService } from '../../services/api';

const avaDoctorImage = new URL('../../../assets/avaDoctor.png', import.meta.url).href;
const DOCTOR_VIDEO_PLACEHOLDER = avaDoctorImage;

export function LiveSimulation() {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<any[]>([
    { id: 1, sender: 'bot', text: "Hello, I am AVA, your clinical assistant. How can I help you today?" }
  ]);
  const [isRecording, setIsRecording] = useState(false);
  const [inputText, setInputText] = useState('');
  const [voiceMode, setVoiceMode] = useState('normal'); // normal, urgent, flash
  const [role, setRole] = useState('Pharmacist');
  const [filters, setFilters] = useState({
    budget: 500,
    form: 'All',
    target: 'All',
    rating: 'All',
    specialty: 'All'
  });
  const [results, setResults] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isResultsDrawerOpen, setIsResultsDrawerOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);

  // Audio recording refs
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  // Auto-scroll to bottom of chat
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
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        await processVoiceAudio(audioBlob);

        // Stop all tracks to release microphone
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (err) {
      console.error("Microphone access denied:", err);
      alert("Microphone access is required for voice assistant.");
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const toggleRecording = () => {
    if (isRecording) {
      handleStopRecording();
    } else {
      handleStartRecording();
    }
  };

  const processVoiceAudio = async (audioBlob: Blob) => {
    setIsLoading(true);
    try {
      // Map current messages to history format
      const history = messages.map(m => ({
        role: m.sender === 'user' ? 'user' : 'assistant',
        content: m.text
      }));

      const response = await apiService.processVoice(audioBlob, voiceMode, role, history, filters, results);

      // Build new messages
      const newMessages = [];
      if (response.user_text) {
        newMessages.push({ id: Date.now(), sender: 'user', text: response.user_text });
      }
      if (response.ava_text) {
        newMessages.push({ 
          id: Date.now() + 1, 
          sender: 'bot', 
          text: response.ava_text,
          audio_base64: response.audio_base64 
        });
      }

      if (newMessages.length > 0) {
        setMessages(prev => [...prev, ...newMessages]);
      }

      // Update results
      if (response.products) {
        setResults(response.products);
      }

      // SYNC FILTERS AUTOMATICALLY (Exact Streamlit logic)
      if (response.detected_params) {
        const { mode: detectedMode, role: detectedRole, budget: detectedBudget } = response.detected_params;
        
        if (detectedMode && ['normal', 'urgent', 'flash'].includes(detectedMode)) {
          console.log("[SYNC] Mode updated to:", detectedMode);
          setVoiceMode(detectedMode);
        }
        
        if (detectedRole) {
          const capitalizedRole = detectedRole.charAt(0).toUpperCase() + detectedRole.slice(1);
          console.log("[SYNC] Role updated to:", capitalizedRole);
          setRole(capitalizedRole);
        }
        
        if (detectedBudget) {
          console.log("[SYNC] Budget updated to:", detectedBudget);
          setFilters(prev => ({ ...prev, budget: detectedBudget }));
        }
      }

      // Play audio response if available
      if (response.audio_base64) {
        const audio = new Audio(`data:audio/mp3;base64,${response.audio_base64}`);
        audio.play().catch(e => {
          console.error("Audio auto-play failed:", e);
        });
      }

    } catch (error) {
      console.error("Voice processing error:", error);
      setMessages(prev => [...prev, { id: Date.now(), sender: 'bot', text: "Sorry, an error occurred while processing your request." }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendMessage = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim()) return;

    // For text input, we would ideally have a text endpoint. 
    // Since we only built a voice endpoint in FastAPI, we simulate text here or prompt user to use voice.
    const newMessage = { id: Date.now(), sender: 'user', text: inputText };
    setMessages([...messages, newMessage]);
    setInputText('');

    setTimeout(() => {
      setMessages(prev => [...prev, { id: Date.now() + 1, sender: 'bot', text: "Text search is currently handled on the other page. Please use the microphone for the voice assistant experience." }]);
    }, 1000);
  };

  const getModeColor = (mode: string) => {
    if (mode === 'flash') return 'bg-amber-500';
    if (mode === 'urgent') return 'bg-red-500';
    return 'bg-emerald-500';
  };

  return (
    <div className="h-screen w-screen bg-slate-50 flex flex-col overflow-hidden fixed inset-0 font-sans">
      {/* Top Protocol Header */}
      <div className="bg-white border-b border-slate-200 z-50 shadow-sm">
        <div className="max-w-[1600px] mx-auto px-8 py-3 flex items-center justify-between">
          <div className="flex items-center gap-10">
            <div className="flex flex-col">
              <span className="text-[9px] text-slate-400 uppercase tracking-[0.2em] font-black">AVA Intelligence Unit</span>
              <div className="flex items-center gap-2 mt-1">
                <div className={`w-2 h-2 rounded-full ${isLoading ? 'bg-blue-500 animate-pulse' : 'bg-[#20AA99]'} shadow-[0_0_8px_rgba(32,170,153,0.4)]`} />
                <span className="text-sm font-black text-slate-800 tracking-tight uppercase">System Synchronized</span>
              </div>
            </div>
            
            <div className="h-10 w-px bg-slate-100 hidden md:block" />
            
            {/* Detected Parameters Display - Premium Chips */}
            <div className="hidden lg:flex items-center gap-4">
              <div className="flex items-center gap-3 px-4 py-1.5 bg-slate-50 border border-slate-100 rounded-xl">
                <User size={14} className="text-slate-400" />
                <div className="flex flex-col">
                  <span className="text-[8px] text-slate-400 uppercase tracking-widest font-black">Clinical Role</span>
                  <span className="text-xs font-black text-[#2F748E] uppercase">{role}</span>
                </div>
              </div>

              <div className="flex items-center gap-3 px-4 py-1.5 bg-amber-50/50 border border-amber-100 rounded-xl">
                <Zap size={14} className="text-amber-500" />
                <div className="flex flex-col">
                  <span className="text-[8px] text-amber-600/60 uppercase tracking-widest font-black">Response Mode</span>
                  <span className="text-xs font-black text-amber-600 uppercase">{voiceMode}</span>
                </div>
              </div>

              <div className="flex items-center gap-3 px-4 py-1.5 bg-[#F4FBFF] border border-[#20AA99]/10 rounded-xl">
                <Activity size={14} className="text-[#20AA99]" />
                <div className="flex flex-col">
                  <span className="text-[8px] text-[#20AA99]/60 uppercase tracking-widest font-black">Budget Ceiling</span>
                  <span className="text-xs font-black text-[#20AA99] uppercase">{filters.budget} TND</span>
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {results.length > 0 && (
              <button
                onClick={() => setIsResultsDrawerOpen(true)}
                className="px-4 py-2 bg-[#20AA99]/10 text-[#20AA99] border border-[#20AA99]/20 rounded-xl text-xs font-black tracking-widest uppercase transition-all flex items-center gap-2 animate-bounce-subtle"
              >
                <Pill size={14} /> {results.length} Matches Found
              </button>
            )}
            <button
              onClick={() => navigate('/simulation-config')}
              className="px-4 py-2 bg-slate-50 hover:bg-slate-100 text-slate-600 border border-slate-200 rounded-xl text-xs font-black tracking-widest uppercase transition-all"
            >
              Exit Voice
            </button>
          </div>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
        {/* LEFT SIDE - Clinical Interaction Presence */}
        <div className="lg:col-span-7 relative flex flex-col justify-center items-center overflow-hidden p-6 lg:p-12">
          <div className="relative w-full max-w-4xl aspect-[16/10] rounded-3xl overflow-hidden shadow-2xl border border-slate-200 bg-white group">
            {/* Presence Indicators */}
            <div className="absolute top-6 left-6 z-30">
              <div className="px-3 py-1.5 bg-white/80 backdrop-blur-md border border-slate-200 rounded-full flex items-center gap-2 shadow-sm">
                <div className={`w-2 h-2 rounded-full ${isRecording ? 'bg-red-500 animate-pulse' : 'bg-[#20AA99]'}`} />
                <span className="text-[10px] font-black text-slate-800 uppercase tracking-widest">
                  {isRecording ? 'Listening...' : 'AVA Clinical Agent'}
                </span>
              </div>
            </div>

            <img
              src={DOCTOR_VIDEO_PLACEHOLDER}
              alt="AVA Assistant"
              className={`relative z-0 w-full h-full object-cover object-top transition-all duration-700 ${isRecording ? 'scale-105' : 'scale-100'}`}
            />

            {/* Voice Spectrum (Bottom) */}
            <div className="absolute bottom-0 left-0 right-0 z-30 h-32 bg-gradient-to-t from-white via-white/40 to-transparent flex items-end justify-center pb-8 gap-1.5 px-12">
              {[...Array(24)].map((_, i) => (
                <motion.div
                  key={i}
                  animate={{
                    height: isRecording ? [8, Math.random() * 60 + 10, 8] : (isLoading ? [8, Math.random() * 30 + 8, 8] : 8),
                  }}
                  transition={{
                    duration: 0.6,
                    repeat: Infinity,
                    delay: i * 0.04,
                    ease: "easeInOut"
                  }}
                  className={`w-1.5 rounded-full ${isRecording ? 'bg-red-400' : 'bg-[#20AA99]/40'}`}
                />
              ))}
            </div>
          </div>
        </div>

        {/* RIGHT SIDE - Conversation Panel */}
        <div className="lg:col-span-5 bg-white border-l border-slate-200 flex flex-col h-full min-h-0 relative z-10 shadow-lg">
          <div className="flex-1 flex flex-col min-h-0">
            <div className="p-6 border-b border-slate-100 flex items-center justify-between">
              <h3 className="font-black text-slate-800 text-sm uppercase tracking-widest flex items-center gap-3">
                <MessageSquare size={18} className="text-[#20AA99]" />
                Intelligence Log
              </h3>
            </div>

            <div 
              ref={messagesContainerRef}
              className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-hide"
            >
              {messages.map((msg) => (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  key={msg.id}
                  className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div className={`max-w-[85%] rounded-2xl p-4 shadow-sm ${msg.sender === 'user'
                      ? 'bg-[#20AA99] text-white rounded-br-none'
                      : 'bg-slate-50 text-slate-800 rounded-bl-none border border-slate-200'
                    }`}>
                    <div className="flex items-center gap-2 mb-1.5 opacity-60 text-[10px] font-black uppercase tracking-widest">
                      {msg.sender === 'user' ? <User size={12} /> : <Bot size={12} />}
                      {msg.sender === 'user' ? 'You' : 'AVA'}
                    </div>
                    <div className="text-sm leading-relaxed font-medium space-y-2">
                      {msg.text.split(/(?=\d[\.\)]\s)/).map((part: string, i: number) => (
                        <p key={i} className={i > 0 ? "pt-1 border-t border-white/5" : ""}>
                          {part.replace(/\*\*/g, '').trim()}
                        </p>
                      ))}
                    </div>
                    
                    {msg.sender === 'bot' && msg.audio_base64 && (
                      <button 
                        onClick={() => {
                          const audio = new Audio(`data:audio/mp3;base64,${msg.audio_base64}`);
                          audio.play();
                        }}
                        className="mt-3 py-1.5 px-3 bg-white border border-slate-200 text-[#20AA99] rounded-lg transition-all flex items-center gap-2 text-[10px] font-black uppercase tracking-widest"
                      >
                        <Activity size={12} /> Play Response
                      </button>
                    )}
                  </div>
                </motion.div>
              ))}

              {isLoading && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex justify-start">
                  <div className="bg-slate-50 text-slate-400 rounded-2xl rounded-bl-none p-4 border border-slate-200 flex items-center gap-3">
                    <Loader2 className="animate-spin text-[#20AA99]" size={16} />
                    <span className="text-[10px] font-black uppercase tracking-widest">Processing...</span>
                  </div>
                </motion.div>
              )}
            </div>
          </div>

          {/* Interaction Area */}
          <div className="p-6 bg-slate-50 border-t border-slate-200">
            <div className="flex items-center gap-4">
              <div className="flex-1 relative">
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  disabled={isLoading || isRecording}
                  placeholder={isRecording ? "Listening..." : "Type or hold mic..."}
                  className="w-full bg-white border border-slate-200 text-slate-800 rounded-2xl pl-5 pr-14 py-4 focus:ring-4 focus:ring-[#20AA99]/10 outline-none transition-all placeholder:text-slate-400 font-medium"
                />
                <button
                  onClick={toggleRecording}
                  className={`absolute right-2 top-1/2 -translate-y-1/2 p-3 rounded-xl transition-all ${
                    isRecording 
                    ? 'bg-red-500 text-white shadow-lg animate-pulse' 
                    : 'bg-white text-slate-400 border border-slate-200 hover:text-[#20AA99]'
                  }`}
                >
                  {isRecording ? <MicOff size={20} /> : <Mic size={20} />}
                </button>
              </div>
              <button
                onClick={handleSendMessage}
                disabled={!inputText.trim() || isLoading || isRecording}
                className="p-4 bg-[#20AA99] text-white rounded-2xl hover:bg-[#2F748E] disabled:opacity-50 transition-all shadow-md"
              >
                <ChevronRight size={24} />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* RESULTS DRAWER / MODAL */}
      <AnimatePresence>
        {isResultsDrawerOpen && (
          <div className="fixed inset-0 z-[100] flex justify-end">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsResultsDrawerOpen(false)}
              className="absolute inset-0 bg-slate-900/40 backdrop-blur-sm"
            />
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              transition={{ type: 'spring', damping: 25, stiffness: 200 }}
              className="relative w-full max-w-xl bg-white h-full shadow-2xl flex flex-col"
            >
              <div className="p-6 border-b border-slate-100 flex items-center justify-between bg-white sticky top-0 z-10">
                <h3 className="font-black text-slate-800 flex items-center gap-3">
                  <Pill size={20} className="text-[#20AA99]" />
                  Detected Solutions
                </h3>
                <button 
                  onClick={() => setIsResultsDrawerOpen(false)}
                  className="p-2 hover:bg-slate-100 rounded-xl text-slate-400 transition-all"
                >
                  <ChevronRight size={24} />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {results.map((product, idx) => (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: idx * 0.05 }}
                    className="bg-white border border-slate-100 rounded-2xl p-5 shadow-sm hover:shadow-md transition-all group"
                  >
                    <div className="flex justify-between items-start mb-3">
                      <h4 className="text-base font-black text-[#2F748E] group-hover:text-[#20AA99] transition-colors">{product.name}</h4>
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] font-black text-[#20AA99] px-2 py-0.5 bg-[#20AA99]/5 rounded-md uppercase tracking-wider">{product.form}</span>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2 mb-4">
                      <span className="text-[10px] font-bold text-slate-400 px-2 py-1 bg-white rounded-lg border border-slate-50 uppercase tracking-wide">
                        {product.brand}
                      </span>
                      <span className="text-xs font-black text-[#2F748E] ml-auto">{product.price} TND</span>
                    </div>

                    <div className="bg-[#F4FBFF] border-l-4 border-[#20AA99] p-4 rounded-r-xl mb-4">
                      <div className="flex items-center gap-1.5 text-[#20AA99] font-black text-[9px] uppercase tracking-widest mb-1.5">
                         <Brain size={12} /> AI Reasoning
                      </div>
                      <p className="text-xs text-slate-600 leading-relaxed italic">"{product.explanation?.replace(/\*\*/g, '')}"</p>
                    </div>

                    {/* Role-Specific Details - Concise Numerated Lists */}
                    <div className="space-y-3 pt-4 border-t border-slate-50">
                      {role?.toLowerCase() === 'doctor' ? (
                        <>
                          <div className="flex flex-col gap-1.5">
                            <span className="text-[9px] font-black text-slate-400 uppercase tracking-widest">Composition Glance</span>
                            <div className="space-y-3">
                              {product.compositions?.slice(0, 2).map((item: string, i: number) => (
                                <div key={i} className="text-[10px] text-slate-600 font-medium flex items-start gap-2 leading-relaxed">
                                  <span className="text-[#20AA99] font-black shrink-0">{i + 1}.</span>
                                  <span>{item.replace(/\*\*/g, '')}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                          <div className="flex flex-col gap-2">
                            <span className="text-[9px] font-black text-slate-400 uppercase tracking-widest">Primary Indications</span>
                            <div className="space-y-3">
                              {product.indications?.slice(0, 2).map((item: string, i: number) => (
                                <div key={i} className="text-[10px] text-slate-600 font-medium flex items-start gap-2 leading-relaxed">
                                  <span className="text-[#20AA99] font-black shrink-0">{i + 1}.</span>
                                  <span>{item.replace(/\*\*/g, '')}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        </>
                      ) : (
                        <>
                          <div className="flex flex-col gap-2">
                            <span className="text-[9px] font-black text-[#20AA99] uppercase tracking-widest">Key Benefits</span>
                            <div className="space-y-3">
                              {product.benefits?.slice(0, 2).map((item: string, i: number) => (
                                <div key={i} className="text-[10px] text-slate-600 font-medium flex items-start gap-2 leading-relaxed">
                                  <span className="text-[#20AA99] font-black shrink-0">{i + 1}.</span>
                                  <span>{item.replace(/\*\*/g, '')}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                          <div className="flex flex-col gap-2">
                            <span className="text-[9px] font-black text-[#20AA99] uppercase tracking-widest">Usage Advice</span>
                            <div className="text-[10px] text-slate-600 font-medium italic pl-1 leading-relaxed">
                              {typeof product.advice === 'string' 
                                ? product.advice.replace(/\*\*/g, '') 
                                : Array.isArray(product.advice) 
                                  ? product.advice.join(' ').replace(/\*\*/g, '')
                                  : 'Follow package instructions'}
                            </div>
                          </div>
                        </>
                      )}
                    </div>
                  </motion.div>
                ))}
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
