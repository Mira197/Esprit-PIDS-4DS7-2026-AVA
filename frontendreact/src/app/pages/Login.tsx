/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState } from 'react';
import "./Login.css"
import { useNavigate } from 'react-router';
import { motion, AnimatePresence } from 'motion/react';
import { 
  Dna, 
  ArrowRight, 
  Mail, 
  Lock, 
  Cpu, 
  Zap, 
  Globe,
  MonitorSmartphone,
  Eye,
  EyeOff,
  CheckCircle2,
  Terminal as TerminalIcon
} from 'lucide-react';
const avaImage = new URL('../../assets/ava.png', import.meta.url).href;
const avaLogo = new URL('../../assets/ava_logo.png', import.meta.url).href;

const Logo = () => (
  <motion.div 
    initial={{ opacity: 0, y: -20 }}
    animate={{ opacity: 1, y: 0 }}
    className="flex items-center gap-2 group cursor-pointer"
  >
    <div className="relative">
      <div className="absolute inset-0 bg-brand-primary/20 blur-md opacity-20 group-hover:opacity-40 transition-opacity" />
      <img
        src={avaLogo}
        alt="AVA logo"
        className="relative w-10 h-8 object-contain drop-shadow-lg"
      />
    </div>
    <span className="font-display text-2xl font-bold tracking-tighter text-brand-secondary italic">
      AVA<span className="text-brand-primary">TAR</span>
    </span>
  </motion.div>
);

const FeatureItem = ({ icon: Icon, title, description, delay = 0 }: { icon: any, title: string, description: string, delay?: number }) => (
  <motion.div
    initial={{ opacity: 0, x: -20 }}
    animate={{ opacity: 1, x: 0 }}
    transition={{ duration: 0.5, delay, ease: [0.23, 1, 0.32, 1] }}
    className="flex gap-4 p-4 rounded-2xl bg-black/5 border border-slate-200 backdrop-blur-sm hover:bg-black/10 transition-all group"
  >
    <div className="flex-shrink-0 w-12 h-12 rounded-xl bg-brand-primary/10 flex items-center justify-center border border-brand-primary/10 group-hover:border-brand-primary/30 transition-colors">
      <Icon className="w-5 h-5 text-brand-primary" />
    </div>
    <div>
      <h3 className="font-display font-semibold text-brand-secondary group-hover:text-brand-primary transition-colors">{title}</h3>
      <p className="text-sm text-slate-500 leading-relaxed font-light">{description}</p>
    </div>
  </motion.div>
);

const TypewriterText = ({ text, delay = 0 }: { text: string, delay?: number }) => {
  const [displayText, setDisplayText] = useState('');
  

  return (
    <motion.span
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay }}
    >
      {displayText}
      <motion.span
        animate={{ opacity: [0, 1, 0] }}
        transition={{ repeat: Infinity, duration: 0.8 }}
        className="inline-block w-1 h-6 bg-brand-primary ml-1 translate-y-1"
      />
    </motion.span>
  );
};

export default function App() {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    // Simulate authentication
    setTimeout(() => {
      setIsLoading(false);
      setIsSuccess(true);
      setTimeout(() => {
        navigate('/dashboard', { replace: true });
      }, 700);
    }, 2500);
  };

  return (
    <div className="min-h-screen bg-brand-bg-light flex items-center justify-center p-4 relative overflow-hidden selection:bg-brand-primary/20 font-sans">
      {/* Animated Mesh Background elements from Design */}
      <div className="absolute top-[-10%] left-[-5%] w-[60%] h-[60%] bg-brand-secondary/5 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-5%] w-[50%] h-[50%] bg-brand-primary/10 rounded-full blur-[100px] pointer-events-none" />
      <div className="absolute top-[20%] right-[10%] w-[30%] h-[30%] bg-brand-accent/10 rounded-full blur-[80px] pointer-events-none" />

      {/* Main Glass Container */}
      <motion.div 
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="z-10 flex flex-col md:flex-row w-full max-w-[1000px] min-h-[600px] bg-white/40 backdrop-blur-3xl rounded-[40px] border border-white shadow-[0_32px_64px_-16px_rgba(0,0,0,0.1)] overflow-hidden"
      >
        
        {/* Left Side: Visual Showcase */}
        <div className="md:w-1/2 relative bg-brand-primary/5 border-b md:border-b-0 md:border-r border-slate-200/50 flex flex-col justify-between p-10 lg:p-12">
          <div className="relative z-10">
            <Logo />
          </div>

          <div className="relative z-10 flex flex-col items-center">
            {/* Avatar Silhouette Visual */}
            <div className="relative group">
              <motion.div 
                animate={{ scale: [1, 1.02, 1] }}
                transition={{ repeat: Infinity, duration: 6, ease: "easeInOut" }}
                className="w-56 h-56 lg:w-64 lg:h-64 rounded-full bg-gradient-to-b from-brand-primary/20 to-transparent border border-brand-primary/30 overflow-hidden flex items-center justify-center relative"
              >
                {/* The Avatar Image provided by user (Realistic woman) */}
                <img 
                  src={avaImage} 
                  alt="Avatar" 
                  className="w-full h-full object-cover grayscale-[0.2] hover:grayscale-0 transition-all duration-700"
                  referrerPolicy="no-referrer"
                />
                
                {/* Scanning Line */}
                <motion.div 
                  animate={{ top: ['0%', '100%'] }}
                  transition={{ repeat: Infinity, duration: 4, ease: "linear" }}
                  className="absolute left-0 right-0 h-[2px] bg-brand-primary/40 shadow-[0_0_15px_#20AA99] z-20 pointer-events-none"
                />
              </motion.div>
              
              <div className="absolute -inset-4 bg-brand-primary/10 blur-xl rounded-full -z-10 animate-pulse" />
            </div>

            <div className="mt-8 text-center text-slate-800">
              <h2 className="text-2xl font-light">AVA  <span className="font-bold text-brand-primary tracking-tight">MEDICAL</span></h2>
              <p className="text-brand-secondary/60 text-[10px] mt-2 tracking-[0.3em] uppercase font-mono">Votre compagnon médical intelligent</p>
            </div>
          </div>

          <div className="relative z-10 text-[10px] text-brand-secondary/30 font-mono tracking-widest">
            ...
          </div>

          {/* Grid Pattern in Left section */}
          <div className="absolute inset-0 bg-[linear-gradient(to_right,#00000005_1px,transparent_1px),linear-gradient(to_bottom,#00000005_1px,transparent_1px)] bg-[size:40px_40px] pointer-events-none" />
        </div>

        {/* Right Side: Login Form */}
        <div className="md:w-1/2 p-8 lg:p-14 flex flex-col justify-center bg-white/30">
          <AnimatePresence mode="wait">
            {!isSuccess ? (
              <motion.div
                key="login-content"
                exit={{ opacity: 0, x: 20 }}
                className="w-full space-y-8"
              >
                <div className="space-y-1">
                  <h1 className="text-3xl lg:text-4xl font-semibold text-slate-900 tracking-tight">Bon retour</h1>
                  <p className="text-slate-500 text-sm font-light">Accédez à votre centre de contrôle d’avatar IA.</p>
                </div>

                <form onSubmit={handleLogin} className="space-y-5">
                  <div className="space-y-2">
                    <label className="text-[10px] font-bold text-brand-primary uppercase tracking-[0.2em] ml-1">Identifiant</label>
                    <div className="relative group font-mono">
                      <Mail className="absolute left-5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 group-focus-within:text-brand-primary transition-colors" />
                      <input 
                        type="email" 
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="exemple@exemple.com"
                        className="w-full bg-slate-100/50 border border-slate-200 rounded-2xl py-4 pl-14 pr-6 text-slate-900 placeholder:text-slate-400 outline-none focus:border-brand-primary/50 focus:bg-white transition-all text-sm"
                        required
                      />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between items-center px-1">
                      <label className="text-[10px] font-bold text-brand-primary uppercase tracking-[0.2em]">Clé d’accès</label>
                    </div>
                    <div className="relative group font-mono">
                      <Lock className="absolute left-5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 group-focus-within:text-brand-primary transition-colors" />
                      <input 
                        type={showPassword ? 'text' : 'password'} 
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••••••"
                        className="w-full bg-slate-100/50 border border-slate-200 rounded-2xl py-4 pl-14 pr-14 text-slate-900 placeholder:text-slate-400 outline-none focus:border-brand-primary/50 focus:bg-white transition-all text-sm"
                        required
                      />
                      <button 
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        className="absolute right-5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <button 
                    type="submit" 
                    disabled={isLoading}
                    className="w-full bg-brand-primary hover:bg-brand-primary/90 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-5 rounded-2xl shadow-[0_20px_40px_-10px_rgba(32,170,153,0.3)] transition-all flex items-center justify-center gap-3 group mt-4 h-16 active:scale-[0.98] relative overflow-hidden"
                  >
                    {isLoading ? (
                      <div className="flex items-center gap-2">
                        <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                        <span className="text-sm">SYNCHRONISATION...</span>
                      </div>
                    ) : (
                      <>
                        Se connecter 
                        <ArrowRight className="w-5 h-5 transform group-hover:translate-x-1 transition-transform" />
                      </>
                    )}
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                  </button>
                </form>

                <div className="space-y-6 pt-4">
                  <div className="relative">
                    <div className="absolute inset-0 flex items-center">
                      <div className="w-full border-t border-slate-200"></div>
                    </div>
                    <div className="relative flex justify-center text-[10px] font-mono uppercase tracking-[0.5em] text-slate-400">
                      <span className="bg-white/80 backdrop-blur-md px-4 rounded-full">Connexion avec</span>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <button className="flex items-center justify-center gap-3 bg-[#1877F2]/5 border border-[#1877F2]/20 py-4 rounded-xl hover:bg-[#1877F2] hover:text-white transition-all group">
                      <svg viewBox="0 0 24 24" aria-hidden="true" className="w-4 h-4 fill-[#1877F2] group-hover:fill-white transition-colors">
                        <path d="M13.5 22v-8h2.7l.4-3.1h-3.1V9c0-.9.3-1.5 1.6-1.5H16.7V5.1c-.3 0-1.2-.1-2.2-.1-2.2 0-3.7 1.3-3.7 3.7v2.2H8v3.1h2.8v8h2.7Z" />
                      </svg>
                      <span className="text-[10px] font-bold text-slate-600 group-hover:text-white font-mono">FACEBOOK</span>
                    </button>
                    <button className="flex items-center justify-center gap-3 bg-[#EA4335]/5 border border-[#EA4335]/20 py-4 rounded-xl hover:bg-[#EA4335] hover:text-white transition-all group">
                      <Mail className="w-4 h-4 text-[#EA4335] group-hover:text-white transition-colors" />
                      <span className="text-[10px] font-bold text-slate-600 group-hover:text-white font-mono">GMAIL</span>
                    </button>
                  </div>
                </div>

                <div className="text-center pt-2">
                  <p className="text-slate-400 text-xs font-mono tracking-tight">
                    PAS DE COMPTE ? <button className="text-brand-primary hover:text-brand-primary/80 font-bold transition-colors">[CREER UN COMPTE ICI]</button>
                  </p>
                </div>
              </motion.div>
            ) : (
              <motion.div
                key="success-state"
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                className="text-center space-y-6 py-10"
              >
                <div className="flex justify-center">
                  <div className="relative">
                    <motion.div 
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: 'spring', damping: 15, stiffness: 300 }}
                      className="w-24 h-24 rounded-full bg-brand-primary/10 border border-brand-primary flex items-center justify-center relative z-10"
                    >
                      <CheckCircle2 className="w-10 h-10 text-brand-primary" />
                    </motion.div>
                  </div>
                </div>
                <div className="space-y-2">
                  <h2 className="text-3xl font-display font-bold text-slate-900 italic">Connexion intelligente établie</h2>
                  <p className="text-brand-primary/60 font-mono text-[10px] uppercase tracking-[0.3em]">Synchronisation des flux de données...</p>
                </div>
                <div className="pt-6">
                  <div className="inline-flex items-center gap-3 px-8 py-3 rounded-full bg-brand-primary text-white font-bold text-sm shadow-xl shadow-brand-primary/30">
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Accès au tableau de bord
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>

      {/* Footer decorative text */}
      <div className="absolute bottom-8 left-0 right-0 hidden md:flex items-center justify-center gap-8 text-[9px] uppercase tracking-[0.4em] text-slate-400 font-mono pointer-events-none">
        <span>Connexion sécurisée</span>
        <div className="w-1 h-1 bg-brand-primary/30 rounded-full" />
        <span>Chiffrement de bout en bout</span>
        <div className="w-1 h-1 bg-brand-primary/30 rounded-full" />
        <span>Vérification humaine requise</span>
      </div>
    </div>
  );
}
