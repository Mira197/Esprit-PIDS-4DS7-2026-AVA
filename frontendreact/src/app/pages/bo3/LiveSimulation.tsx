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
  Pill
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
    <div className="h-screen w-screen bg-slate-50 flex flex-col overflow-hidden fixed inset-0">
      {/* Top Floating Bar with Settings */}
      <div className="absolute top-4 left-1/2 -translate-x-1/2 z-50 w-full max-w-4xl px-4">
        <motion.div
          initial={{ y: -50, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          className="bg-white/90 backdrop-blur-md border border-slate-200 rounded-2xl shadow-xl p-3 flex items-center justify-between gap-4"
        >
          <div className="flex items-center gap-6 px-4">
            {/* Manual Mode Selection Removed: Now purely automatic via voice detection */}


            <div className="w-px h-8 bg-slate-200" />

            <div className="flex flex-col items-center">
              <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">Engine Status</span>
              <div className="flex items-center gap-1.5 mt-1">
                <div className={`w-2 h-2 rounded-full ${isLoading ? 'bg-blue-500' : getModeColor(voiceMode)} animate-pulse`} />
                <span className={`text-sm font-bold ${isLoading ? 'text-blue-600' :
                    voiceMode === 'flash' ? 'text-amber-600' :
                      voiceMode === 'urgent' ? 'text-red-600' : 'text-emerald-600'
                  }`}>{isLoading ? 'Processing...' : 'Ready'}</span>
              </div>
            </div>

            <div className="w-px h-8 bg-slate-200" />

            <button className="flex items-center gap-2 text-slate-600 hover:text-blue-600 transition-colors text-sm font-medium">
              <Settings2 size={16} /> Filters
            </button>
          </div>

          <div className="flex items-center gap-3 pr-2">
            <button
              onClick={() => navigate('/simulation-config')}
              className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200 rounded-lg text-sm font-medium transition-colors"
            >
              Switch to Text Mode
            </button>
          </div>
        </motion.div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 overflow-hidden h-full min-h-0">
        {/* LEFT SIDE - Doctor Video Interface */}
        <div className="lg:col-span-7 relative bg-slate-900 flex flex-col justify-center items-center overflow-hidden h-full">
          {/* Background Gradient */}
          <div className="absolute inset-0 bg-gradient-to-br from-[#1E3A8A] via-[#0F2438] to-[#0a1826]" />

          {/* Main Video Container */}
          <div className="relative w-full h-full aspect-video max-w-6xl mx-auto p-4 flex items-center justify-center min-h-0">
            <div className="relative w-full h-full rounded-2xl overflow-hidden shadow-2xl border border-white/10 ring-1 ring-white/20 group">
              {/* Subtle animated glow frame */}
              <div className="absolute inset-0 z-20 pointer-events-none rounded-2xl ring-1 ring-blue-500/30 animate-pulse" />

              {/* Depth blur background effect for image container */}
              <div className="absolute inset-0 bg-black/20 backdrop-blur-[2px] z-10" />

              <img
                src={DOCTOR_VIDEO_PLACEHOLDER}
                alt="Doctor Simulation"
                className="relative z-0 w-full h-full object-cover object-top opacity-95 transform scale-105"
              />

              {/* Overlay UI Elements */}
              <div className="absolute top-6 left-6 z-30 flex items-center gap-3">
                <div className={`flex items-center gap-2 px-3 py-1.5 ${getModeColor(voiceMode)} backdrop-blur-md text-white rounded-full shadow-lg transition-colors`}>
                  <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
                  <span className="text-xs font-bold tracking-wider">{voiceMode.toUpperCase()}</span>
                </div>
                <div className="px-3 py-1.5 bg-black/40 backdrop-blur-md border border-white/10 rounded-full">
                  <span className="text-xs text-white font-medium">AVA • AI Clinical Assistant</span>
                </div>
              </div>

              {/* Waveform Animation (Bottom) */}
              <div className="absolute bottom-0 left-0 right-0 h-32 bg-gradient-to-t from-black/80 via-black/40 to-transparent flex items-end justify-center pb-8 gap-1 z-30">
                {[...Array(isRecording || isLoading ? 20 : 5)].map((_, i) => (
                  <motion.div
                    key={i}
                    animate={{
                      height: isRecording ? [10, Math.random() * 60 + 10, 10] : (isLoading ? [10, Math.random() * 30 + 10, 10] : 10),
                      opacity: [0.3, 0.8, 0.3]
                    }}
                    transition={{
                      duration: 0.8,
                      repeat: Infinity,
                      delay: i * 0.05,
                      ease: "easeInOut"
                    }}
                    className={`w-1.5 rounded-full ${isLoading ? 'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.5)]' : 'bg-blue-400 shadow-[0_0_10px_rgba(96,165,250,0.5)]'}`}
                  />
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT SIDE - Panel */}
        <div className="lg:col-span-5 bg-slate-50 border-l border-slate-200 flex flex-col h-full min-h-0 relative z-10 shadow-[-10px_0_30px_rgba(0,0,0,0.02)]">
          {/* Tabs/Sections container */}
          <div className="flex-1 flex flex-col min-h-0 overflow-hidden">
            {/* Conversation Section */}
            <div className="flex-[0.6] flex flex-col bg-white border-b border-slate-200 min-h-0">
              <div className="p-4 border-b border-slate-200 bg-white/80 backdrop-blur shrink-0">
                <h3 className="font-bold text-slate-800 flex items-center gap-2">
                  <MessageSquare size={18} className="text-blue-600" />
                  Conversation Log
                </h3>
              </div>

              <div 
                ref={messagesContainerRef}
                className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-hide"
              >
            {messages.map((msg) => (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                key={msg.id}
                className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div className={`max-w-[85%] rounded-2xl p-4 shadow-sm ${msg.sender === 'user'
                    ? 'bg-blue-600 text-white rounded-br-none'
                    : 'bg-slate-50 text-slate-800 rounded-bl-none border border-slate-200'
                  }`}>
                  <div className="flex items-center gap-2 mb-1.5 opacity-80 text-xs">
                    {msg.sender === 'user' ? <User size={12} /> : <Bot size={12} />}
                    <span className="font-bold tracking-wide uppercase">{msg.sender === 'user' ? 'You' : 'AVA'}</span>
                  </div>
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.text}</p>
                  {msg.sender === 'bot' && msg.audio_base64 && (
                    <button 
                      onClick={() => {
                        const audio = new Audio(`data:audio/mp3;base64,${msg.audio_base64}`);
                        audio.play();
                      }}
                      className="mt-2 p-1.5 bg-blue-500/20 hover:bg-blue-500/30 text-blue-600 rounded-lg transition-colors flex items-center gap-2 text-[10px] font-bold border border-blue-200"
                    >
                      <Activity size={12} /> Play Response
                    </button>
                  )}
                </div>
              </motion.div>
            ))}

            {isLoading && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex justify-start">
                <div className="bg-slate-50 text-slate-800 rounded-2xl rounded-bl-none p-4 border border-slate-200 flex items-center gap-2 shadow-sm">
                  <Loader2 className="animate-spin text-blue-600" size={16} />
                  <span className="text-sm font-medium text-slate-500">AVA is thinking...</span>
                </div>
              </motion.div>
            )}

                <div ref={messagesEndRef} />
              </div>
            </div>

            {/* Recommendations Section */}
            <div className="flex-[0.4] flex flex-col bg-slate-50 min-h-0">
              <div className="p-4 border-b border-slate-200 bg-white/80 backdrop-blur shrink-0 flex items-center justify-between">
                <h3 className="font-bold text-slate-800 flex items-center gap-2">
                  <Pill size={18} className="text-emerald-600" />
                  Recommendations
                </h3>
                {results.length > 0 && (
                  <span className="text-[10px] font-bold px-2 py-1 bg-emerald-100 text-emerald-700 rounded-full">
                    {results.length} Products
                  </span>
                )}
              </div>

              <div className="flex-1 overflow-y-auto p-4 space-y-3">
                {results.length === 0 ? (
                  <div className="h-full flex flex-col items-center justify-center text-slate-400 opacity-50 space-y-2">
                    <Activity size={32} />
                    <p className="text-xs">No products found yet</p>
                  </div>
                ) : (
                  results.map((product, idx) => (
                    <motion.div
                      initial={{ opacity: 0, x: 20 }}
                      animate={{ opacity: 1, x: 0 }}
                      key={idx}
                      className="bg-white p-3 rounded-xl border-l-4 border-emerald-500 shadow-sm border border-slate-200"
                    >
                      <div className="flex justify-between items-start mb-1">
                        <h4 className="text-sm font-bold text-slate-900 leading-tight">{product.name}</h4>
                        <span className="text-[10px] font-bold text-emerald-600 shrink-0 ml-2">{product.score}%</span>
                      </div>
                      <div className="text-[10px] text-slate-500 mb-2">
                        {product.form} • {product.brand} • <span className="text-blue-600 font-bold">{product.price}</span>
                      </div>
                      <div className="text-[10px] bg-slate-50 p-2 rounded-lg text-slate-600 italic">
                        "{product.explanation?.substring(0, 80)}..."
                      </div>
                    </motion.div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Input Area */}
          <div className="p-4 bg-white border-t border-slate-200 shrink-0">
            <form onSubmit={handleSendMessage} className="relative">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                disabled={isLoading || isRecording}
                placeholder={isRecording ? "Listening..." : "Hold mic to speak or type query..."}
                className="w-full bg-white border border-slate-200 text-slate-800 rounded-2xl pl-4 pr-24 py-4 focus:ring-4 focus:ring-blue-500/10 focus:border-blue-500 outline-none transition-all placeholder:text-slate-400 shadow-sm disabled:opacity-70"
              />
              <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1">
                <button
                  type="button"
                  onClick={toggleRecording}
                  disabled={isLoading}
                  className={`p-2.5 rounded-xl transition-all ${isRecording
                      ? 'bg-red-500 text-white shadow-md shadow-red-500/25 animate-pulse'
                      : 'hover:bg-slate-100 text-slate-400'
                    }`}
                >
                  {isRecording ? <MicOff size={18} /> : <Mic size={18} />}
                </button>
                <button
                  type="submit"
                  disabled={!inputText.trim() || isLoading || isRecording}
                  className="p-2.5 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md shadow-blue-600/25"
                >
                  <ChevronRight size={18} />
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
