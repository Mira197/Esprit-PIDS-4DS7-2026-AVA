import { Search, Bell, User, Globe, Settings, Type, Eye, Mic, MicOff } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { useLanguage } from '../contexts/LanguageContext';

export function TopNav() {
  const { language, setLanguage, t } = useLanguage();
  const [showA11y, setShowA11y] = useState(false);
  const [highContrast, setHighContrast] = useState(false);
  const [fontSize, setFontSize] = useState('normal');
  const [voiceNavEnabled, setVoiceNavEnabled] = useState(false);
  const [hoverReaderEnabled, setHoverReaderEnabled] = useState(false);
  const navigate = useNavigate();
  const recognitionRef = useRef<any>(null);

  // Toggle High Contrast
  useEffect(() => {
    if (highContrast) {
      document.documentElement.classList.add('high-contrast');
    } else {
      document.documentElement.classList.remove('high-contrast');
    }
  }, [highContrast]);

  // Toggle Font Size
  useEffect(() => {
    document.documentElement.classList.remove('font-large', 'font-xlarge');
    if (fontSize !== 'normal') {
      document.documentElement.classList.add(`font-${fontSize}`);
    }
  }, [fontSize]);

  // Voice Navigation Logic
  useEffect(() => {
    if (!voiceNavEnabled) {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch (e) {}
      }
      return;
    }

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      toast.error("Voice navigation is not supported in your browser.");
      setVoiceNavEnabled(false);
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.lang = language === 'FR' ? 'fr-FR' : language === 'AR' ? 'ar-SA' : 'en-US';
    recognitionRef.current = recognition;

    recognition.onresult = (event: any) => {
      const last = event.results.length - 1;
      const command = event.results[last][0].transcript.trim().toLowerCase();
      
      toast(`🗣️ Heard: "${command}"`, { duration: 2000 });
      
      if (command.includes('voice') || command.includes('assistant') || command.includes('simulation')) {
        navigate('/live-simulation');
        toast.success("Navigating to Voice Assistant");
      } else if (command.includes('search') || command.includes('dashboard') || command.includes('home')) {
        navigate('/');
        toast.success("Navigating to Dashboard");
      } else if (command.includes('contrast') || command.includes('dark')) {
        setHighContrast(prev => !prev);
        toast.success("Toggled High Contrast");
      }
    };

    recognition.onerror = (event: any) => {
      console.error('Speech recognition error', event.error);
      if (event.error !== 'no-speech') {
        toast.error(`Voice error: ${event.error}`);
      }
    };

    recognition.onend = () => {
      // Auto-restart if still enabled (prevents it from shutting down after one phrase)
      if (voiceNavEnabled) {
        try { recognition.start(); } catch (e) {}
      }
    };

    try {
      recognition.start();
      toast.success("Voice Navigation Activated! Try saying 'search' or 'assistant'.", { duration: 4000 });
    } catch (e) {
      console.error(e);
    }

    return () => {
      try { recognition.stop(); } catch(e) {}
    };
  }, [voiceNavEnabled, navigate, language]);

  // Hover Reader Logic
  useEffect(() => {
    if (!hoverReaderEnabled) {
      window.speechSynthesis.cancel();
      return;
    }

    let timeoutId: NodeJS.Timeout;
    let lastSpokenTarget: HTMLElement | null = null;

    const handleMouseOver = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target) return;

      const isCohesive = ['BUTTON', 'A', 'H1', 'H2', 'H3', 'H4', 'P', 'LABEL', 'SPAN', 'TH', 'TD'].includes(target.tagName);
      
      let readableTarget = target;
      if (!isCohesive) {
        const closestCohesive = target.closest('button, a, h1, h2, h3, h4, p, label');
        if (closestCohesive) {
            readableTarget = closestCohesive as HTMLElement;
        } else {
            return;
        }
      }

      if (readableTarget === lastSpokenTarget) return;

      let textToRead = readableTarget.getAttribute('aria-label') || readableTarget.innerText || readableTarget.textContent;
      if (textToRead) textToRead = textToRead.trim();

      if (textToRead && textToRead.length > 0 && textToRead.length < 500) {
        e.stopPropagation();
        clearTimeout(timeoutId);
        
        timeoutId = setTimeout(async () => {
          window.speechSynthesis.cancel();
          lastSpokenTarget = readableTarget;

          const voices = window.speechSynthesis.getVoices();
          const hasArabic = /[\u0600-\u06FF]/.test(textToRead);
          const isArabicMode = language === 'AR' || hasArabic;
          const arabicVoice = isArabicMode
            ? voices.find(v => v.lang.toLowerCase().startsWith('ar') || v.name.toLowerCase().includes('arabic'))
            : null;

          // If Arabic mode but browser has no Arabic voice → use backend Edge TTS
          if (isArabicMode && !arabicVoice) {
            try {
              const res = await fetch('http://localhost:8000/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: textToRead, lang: 'ar' })
              });
              if (res.ok) {
                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                const audio = new Audio(url);
                (window as any)._hoverAudio = audio;
                audio.play();
              }
            } catch (err) {
              console.warn('[HoverReader] Backend TTS failed:', err);
            }
            return;
          }

          // Browser TTS path (EN/FR or AR with a local voice)
          (window as any).currentUtterance = new SpeechSynthesisUtterance(textToRead);
          
          const speak = () => {
            const v2 = window.speechSynthesis.getVoices();
            if (isArabicMode && arabicVoice) {
              (window as any).currentUtterance.voice = arabicVoice;
              (window as any).currentUtterance.lang = arabicVoice.lang;
            } else if (language === 'FR') {
              (window as any).currentUtterance.lang = 'fr-FR';
              const frVoice = v2.find(v => v.lang.startsWith('fr'));
              if (frVoice) (window as any).currentUtterance.voice = frVoice;
            } else {
              (window as any).currentUtterance.lang = 'en-US';
            }
            window.speechSynthesis.speak((window as any).currentUtterance);
          };

          if (window.speechSynthesis.getVoices().length === 0) {
            window.speechSynthesis.onvoiceschanged = () => { speak(); window.speechSynthesis.onvoiceschanged = null; };
          } else {
            speak();
          }
        }, 300);
      }
    };

    const handleMouseOut = () => {
        clearTimeout(timeoutId);
    };

    window.addEventListener('mouseover', handleMouseOver);
    window.addEventListener('mouseout', handleMouseOut);

    return () => {
      window.removeEventListener('mouseover', handleMouseOver);
      window.removeEventListener('mouseout', handleMouseOut);
      clearTimeout(timeoutId);
      window.speechSynthesis.cancel();
    };
  }, [hoverReaderEnabled, language]);

  return (
    <header className="relative z-[100] h-16 bg-white/80 backdrop-blur-xl border-b border-[#20AA99]/10 shadow-sm" role="banner">
      <div className="h-full px-8 flex items-center justify-between">
        {/* AVA Logo and Title */}
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-lg" aria-hidden="true">
              <span className="text-white font-bold text-xl">A</span>
            </div>
            <div>
              <h1 className="font-bold text-[#2F748E] text-lg">{t('header.title')}</h1>
              <p className="text-xs text-[#20AA99]">{t('header.subtitle')}</p>
            </div>
          </div>
        </div>

        {/* Search Bar */}
        <div className="flex-1 max-w-xl mx-8">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#2F748E]/40" aria-hidden="true" />
            <input
              type="text"
              placeholder={t('header.search')}
              aria-label={t('header.search')}
              className="w-full pl-10 pr-4 py-2 rounded-lg bg-white border border-[#20AA99]/20 focus:outline-none focus:ring-2 focus:ring-[#20AA99] transition-all text-[#2F748E]"
            />
          </div>
        </div>

        {/* Right side actions */}
        <div className="flex items-center gap-4">
          
          {/* Accessibility Settings */}
          <div className="relative">
            <button 
              onClick={() => setShowA11y(!showA11y)}
              aria-label="Accessibility Settings"
              aria-expanded={showA11y}
              className="p-2 rounded-lg hover:bg-[#F4FBFF] transition-colors flex items-center justify-center text-[#2F748E]"
            >
              <Settings className="w-5 h-5" />
            </button>

            {showA11y && (
              <div className="absolute right-0 top-full mt-2 w-64 bg-white border border-[#20AA99]/20 rounded-xl shadow-xl p-4 z-50">
                <h3 className="text-sm font-bold text-[#2F748E] mb-3 flex items-center gap-2">
                  <Eye size={16} /> Accessibility
                </h3>
                
                {/* High Contrast Toggle */}
                <label className="flex items-center justify-between py-2 border-b border-[#20AA99]/10 cursor-pointer">
                  <span className="text-sm font-medium text-[#2F748E]">High Contrast</span>
                  <input 
                    type="checkbox" 
                    className="accent-[#20AA99] w-4 h-4"
                    checked={highContrast}
                    onChange={(e) => setHighContrast(e.target.checked)}
                    aria-label="Toggle High Contrast"
                  />
                </label>

                {/* Font Size Select */}
                <div className="py-3 border-b border-[#20AA99]/10">
                  <label className="flex items-center gap-2 text-sm font-medium text-[#2F748E] mb-2" htmlFor="font-size-select">
                    <Type size={14} /> Text Size
                  </label>
                  <select 
                    id="font-size-select"
                    value={fontSize}
                    onChange={(e) => setFontSize(e.target.value)}
                    className="w-full bg-[#F4FBFF] border border-[#20AA99]/20 rounded-lg p-2 text-sm text-[#2F748E] focus:outline-none focus:ring-2 focus:ring-[#20AA99]"
                  >
                    <option value="normal">Normal</option>
                    <option value="large">Large</option>
                    <option value="xlarge">Extra Large</option>
                  </select>
                </div>

                {/* Voice Navigation Toggle */}
                <label className="flex items-center justify-between py-2 pt-3 cursor-pointer border-b border-[#20AA99]/10">
                  <div className="flex items-center gap-2 text-sm font-medium text-[#2F748E]">
                    {voiceNavEnabled ? <Mic size={14} className="text-[#20AA99] animate-pulse" /> : <MicOff size={14} />}
                    Voice Navigation
                  </div>
                  <input 
                    type="checkbox" 
                    className="accent-[#20AA99] w-4 h-4"
                    checked={voiceNavEnabled}
                    onChange={(e) => {
                      setVoiceNavEnabled(e.target.checked);
                      if (e.target.checked) toast.success("Starting voice engine...", { duration: 1000 });
                    }}
                    aria-label="Toggle Voice Navigation"
                  />
                </label>

                {/* Read on Hover Toggle */}
                <label className="flex items-center justify-between py-2 pt-3 cursor-pointer">
                  <div className="flex items-center gap-2 text-sm font-medium text-[#2F748E]">
                    <Type size={14} className={hoverReaderEnabled ? "text-[#20AA99]" : ""} />
                    Read on Hover
                  </div>
                  <input 
                    type="checkbox" 
                    className="accent-[#20AA99] w-4 h-4"
                    checked={hoverReaderEnabled}
                    onChange={(e) => {
                      setHoverReaderEnabled(e.target.checked);
                      if (e.target.checked) {
                        toast.success("Hover Reader Enabled!");
                        // Force unlock the TTS engine on user gesture
                        const unlock = new SpeechSynthesisUtterance("");
                        window.speechSynthesis.speak(unlock);
                      } else {
                        window.speechSynthesis.cancel();
                      }
                    }}
                    aria-label="Toggle Read on Hover"
                  />
                </label>
              </div>
            )}
          </div>

          {/* Language Selector */}
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-white border border-[#20AA99]/20">
            <Globe className="w-4 h-4 text-[#20AA99]" aria-hidden="true" />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as any)}
              aria-label="Select Language"
              className="bg-transparent text-sm text-[#2F748E] focus:outline-none cursor-pointer"
            >
              <option value="EN">EN</option>
              <option value="FR">FR</option>
              <option value="AR">AR</option>
            </select>
          </div>

          {/* Notifications */}
          <button 
            className="relative p-2 rounded-lg hover:bg-[#F4FBFF] transition-colors"
            aria-label="Notifications, 1 unread"
          >
            <Bell className="w-5 h-5 text-[#2F748E]" aria-hidden="true" />
            <span className="absolute top-1 right-1 w-2 h-2 bg-[#20AA99] rounded-full"></span>
          </button>

          {/* User Profile */}
          <div 
            className="flex items-center gap-3 px-3 py-2 rounded-lg bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white"
            role="button"
            tabIndex={0}
            aria-label="User profile: Medical Manager"
          >
            <div className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center" aria-hidden="true">
              <User className="w-5 h-5" />
            </div>
            <div className="text-sm">
              <p className="font-medium">{t('header.manager')}</p>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
