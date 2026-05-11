import { Search, Bell, User, Globe, Settings, Type, Eye, Mic, MicOff } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { useLanguage } from '../contexts/LanguageContext';

const avaLogo = new URL('../../assets/ava_logo.png', import.meta.url).href;

export function TopNav() {
  const { language, setLanguage, t } = useLanguage();
  const [showA11y, setShowA11y] = useState(false);
  const [highContrast, setHighContrast] = useState(false);
  const [fontSize, setFontSize] = useState('normal');
  const [hoverReaderEnabled, setHoverReaderEnabled] = useState(false);
  const navigate = useNavigate();
  const a11yRef = useRef<HTMLDivElement>(null);

  // Click Outside logic for A11y menu
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (a11yRef.current && !a11yRef.current.contains(event.target as Node)) {
        setShowA11y(false);
      }
    };
    if (showA11y) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [showA11y]);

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

  // Hover Reader Logic
  useEffect(() => {
    if (!hoverReaderEnabled) {
      window.speechSynthesis.cancel();
      return;
    }

    let timeoutId: ReturnType<typeof window.setTimeout> | undefined;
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
        if (timeoutId !== undefined) {
          clearTimeout(timeoutId);
        }
        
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
        if (timeoutId !== undefined) {
          clearTimeout(timeoutId);
        }
    };

    window.addEventListener('mouseover', handleMouseOver);
    window.addEventListener('mouseout', handleMouseOut);

    return () => {
      window.removeEventListener('mouseover', handleMouseOver);
      window.removeEventListener('mouseout', handleMouseOut);
      if (timeoutId !== undefined) {
        clearTimeout(timeoutId);
      }
      window.speechSynthesis.cancel();
    };
  }, [hoverReaderEnabled, language]);

  return (
    <header className="sticky top-0 z-40 h-20 glass border-b border-white/20" role="banner">
      <div className="h-full px-8 flex items-center justify-between">
        {/* AVA Logo and Title */}
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-4 group cursor-pointer" onClick={() => navigate('/dashboard')}>
            <div className="relative">
              <div className="absolute -inset-1 brand-gradient rounded-xl blur opacity-25 group-hover:opacity-50 transition duration-1000 group-hover:duration-200"></div>
              <div className="relative w-11 h-11 rounded-xl bg-white flex items-center justify-center shadow-2xl overflow-hidden" aria-hidden="true">
                <img src={avaLogo} alt="AVA Logo" className="w-8 h-8 object-contain" />
              </div>
            </div>
            <div>
              <h1 className="font-bold text-xl tracking-tight bg-gradient-to-r from-[#20AA99] to-[#2F748E] bg-clip-text text-transparent">
                {t('header.title')}
              </h1>
              <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#20AA99]/70">
                {t('header.subtitle')}
              </p>
            </div>
          </div>
        </div>

        {/* Search Bar */}
        <div className="flex-1 max-w-xl mx-8">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#2F748E]/40" />
            <input
              type="text"
              placeholder="Search..."
              className="w-full pl-10 pr-4 py-2 rounded-lg bg-white border border-[#20AA99]/20 focus:outline-none focus:ring-2 focus:ring-[#20AA99]/50 focus:border-transparent transition-all text-[#2F748E]"
            />
          </div>
        </div>

        {/* Right side actions */}
        <div className="flex items-center gap-5">
          
          {/* Accessibility Settings */}
          <div className="relative" ref={a11yRef}>
            <button 
              onClick={() => setShowA11y(!showA11y)}
              aria-label={t('access.title')}
              aria-expanded={showA11y}
              className={`p-2.5 rounded-xl transition-all duration-300 ${showA11y ? 'bg-[#20AA99] text-white shadow-lg shadow-[#20AA99]/30' : 'hover:bg-white/80 text-[#2F748E] border border-transparent hover:border-[#20AA99]/20'}`}
            >
              <Settings className={`w-5 h-5 ${showA11y ? 'animate-spin-slow' : ''}`} />
            </button>

            {showA11y && (
              <div className="absolute right-0 top-full mt-4 w-72 glass rounded-2xl shadow-2xl p-5 z-50 animate-in fade-in slide-in-from-top-4 duration-300">
                <h3 className="text-sm font-bold text-[#2F748E] mb-4 flex items-center gap-2">
                  <div className="p-1.5 rounded-lg bg-[#20AA99]/10">
                    <Eye size={16} className="text-[#20AA99]" />
                  </div>
                  {t('access.title')}
                </h3>
                
                <div className="space-y-2">
                  {/* High Contrast Toggle */}
                  <label className="flex items-center justify-between p-3 rounded-xl hover:bg-[#20AA99]/5 transition-colors cursor-pointer group">
                    <span className="text-sm font-medium text-[#2F748E]">{t('access.high_contrast')}</span>
                    <input 
                      type="checkbox" 
                      className="accent-[#20AA99] w-4 h-4 rounded"
                      checked={highContrast}
                      onChange={(e) => setHighContrast(e.target.checked)}
                      aria-label={t('access.high_contrast')}
                    />
                  </label>

                  {/* Font Size Select */}
                  <div className="p-3 rounded-xl bg-[#20AA99]/5">
                    <label className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#2F748E]/60 mb-3" htmlFor="font-size-select">
                      <Type size={12} /> {t('access.text_size')}
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {['normal', 'large', 'xlarge'].map((size) => (
                        <button
                          key={size}
                          onClick={() => setFontSize(size)}
                          className={`py-1.5 text-xs rounded-lg transition-all ${fontSize === size ? 'bg-white text-[#20AA99] shadow-sm font-bold' : 'text-[#2F748E]/60 hover:text-[#2F748E]'}`}
                        >
                          {t(`access.${size}`)}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Read on Hover Toggle */}
                  <label className="flex items-center justify-between p-3 rounded-xl hover:bg-[#20AA99]/5 transition-colors cursor-pointer">
                    <div className="flex items-center gap-3 text-sm font-medium text-[#2F748E]">
                      <div className={`p-1.5 rounded-lg transition-colors ${hoverReaderEnabled ? 'bg-[#20AA99] text-white' : 'bg-[#20AA99]/10 text-[#20AA99]'}`}>
                        <Mic size={14} />
                      </div>
                      {t('access.read_hover')}
                    </div>
                    <input 
                      type="checkbox" 
                      className="accent-[#20AA99] w-4 h-4"
                      checked={hoverReaderEnabled}
                      onChange={(e) => {
                        setHoverReaderEnabled(e.target.checked);
                        if (e.target.checked) {
                          toast.success("Hover Reader Enabled!");
                          const unlock = new SpeechSynthesisUtterance("");
                          window.speechSynthesis.speak(unlock);
                        } else {
                          window.speechSynthesis.cancel();
                        }
                      }}
                      aria-label={t('access.read_hover')}
                    />
                  </label>
                </div>
              </div>
            )}
          </div> 

          {/* Language Selector */}
          <div className="flex items-center gap-3 px-4 py-2.5 rounded-xl bg-white/50 border border-white/30 hover:border-[#20AA99]/30 transition-all cursor-pointer group">
            <Globe className="w-4 h-4 text-[#20AA99] group-hover:rotate-12 transition-transform" aria-hidden="true" />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as any)}
              aria-label="Select Language"
              className="bg-transparent text-xs font-bold text-[#2F748E] focus:outline-none cursor-pointer"
            >
              <option value="EN">EN</option>
              <option value="FR">FR</option>
              <option value="AR">AR</option>
            </select>
          </div>

          {/* Notifications */}
          <button 
            className="relative p-2.5 rounded-xl hover:bg-white/80 transition-all group"
            aria-label="Notifications, 1 unread"
          >
            <Bell className="w-5 h-5 text-[#2F748E] group-hover:shake" aria-hidden="true" />
            <span className="absolute top-2 right-2 w-2 h-2 bg-[#20AA99] rounded-full ring-4 ring-white"></span>
          </button>

          {/* User Profile */}
          <div 
            className="flex items-center gap-3 pl-2 pr-4 py-2 rounded-2xl bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg shadow-[#20AA99]/20 hover:shadow-[#20AA99]/40 hover:scale-[1.02] transition-all cursor-pointer"
            role="button"
            tabIndex={0}
            aria-label="User profile: Medical Manager"
          >
            <div className="w-9 h-9 rounded-xl bg-white/20 backdrop-blur-md flex items-center justify-center border border-white/20" aria-hidden="true">
              <User className="w-5 h-5" />
            </div>
            <div className="hidden lg:block">
              <p className="text-xs font-bold leading-tight">{t('header.manager')}</p>
              <p className="text-[10px] text-white/70 font-medium">Administrator</p>
            </div>
          </div>

          {/* Static Logout Button (frontend-only) */}
          <button
            onClick={() => navigate('/login')}
            className="flex items-center gap-2 px-3 py-2 rounded-md bg-white text-[#0f5060] hover:bg-[#20AA99] hover:text-white transition-all shadow-sm"
            aria-label="Logout"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><path d="M16 17l5-5-5-5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/><path d="M21 12H9" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/><path d="M13 19H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/></svg>
            <span className="text-sm font-medium">Logout</span>
          </button>
        </div>
      </div>
    </header>

  );
}
