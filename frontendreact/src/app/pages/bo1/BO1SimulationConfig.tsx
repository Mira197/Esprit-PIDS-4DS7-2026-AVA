import React, { useMemo, useState } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { 
  Play, Settings2, Mic, MessageSquare, Globe, User, 
  Stethoscope, Brain, Pill, Clock, CheckCircle2, ChevronRight,
  ShieldAlert, Sparkles, Filter
} from "lucide-react";
import { bo1Api, bo1Storage, ensureUserId, type InteractionMode, type LanguageCode, type SimulationConfig } from "../../services/bo1Api";

const avaDoctorImage = new URL("../../../assets/avaDoctor.png", import.meta.url).href;

export function BO1SimulationConfig() {
  const navigate = useNavigate();
  const userId = useMemo(() => ensureUserId(), []);

  const [interactionMode, setInteractionMode] = useState<InteractionMode>("text");
  const [config, setConfig] = useState<SimulationConfig>({
    doctor_name: "Salem Trabelsi",
    doctor_specialty: "Médecin Généraliste (MG)",
    doctor_style: "Analysant",
    difficulty: "Junior",
    product_focus: "Fersang",
    visit_format: "Standard (2-4 min)",
    language: "fr",
  });

  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const specialties = [
    { value: "Médecin Généraliste (MG)", icon: User, label: "Généraliste" },
    { value: "Pédiatre", icon: User, label: "Pédiatre" },
    { value: "Gynécologue", icon: User, label: "Gynécologue" },
    { value: "ORL", icon: User, label: "ORL" },
    { value: "Dermatologue", icon: User, label: "Dermatologue" },
  ];

  const styles = [
    { value: "Analysant", icon: Brain, label: "Analytique", desc: "Focus données & stats" },
    { value: "Contrôlant", icon: Clock, label: "Direct", desc: "Efficace, va au but" },
    { value: "Facilitant", icon: MessageSquare, label: "Relationnel", desc: "Empathie & écoute" },
    { value: "Promouvant", icon: Sparkles, label: "Innovateur", desc: "Focus nouveauté" },
  ];

  const difficulties = [
    { value: "Débutant", icon: "🌱" },
    { value: "Junior", icon: "⚖️" },
    { value: "Confirmé", icon: "🔥" },
    { value: "Expert", icon: "🏆" }
  ];

  const visitFormats = ["Flash (20-60s)", "Standard (2-4 min)", "Approfondie (5-8 min)"];
  
  const languages: Array<{ label: string; value: LanguageCode; flag: string }> = [
    { label: "Français", value: "fr", flag: "🇫🇷" },
    { label: "English", value: "en", flag: "🇬🇧" },
    { label: "العربية", value: "ar", flag: "🇹🇳" },
  ];

  const start = async () => {
    setError(null);
    setIsStarting(true);
    try {
      const res = await bo1Api.startSimulation({
        user_id: userId,
        interaction_mode: interactionMode,
        config,
      });
      bo1Storage.setSession(res.session_id);
      bo1Storage.setConfig(config, interactionMode);
      navigate("/bo1/live-simulation");
    } catch (e: any) {
      setError(e?.message || "Erreur lors du démarrage");
    } finally {
      setIsStarting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background p-4 md:p-8">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 text-left flex items-end justify-between">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 flex items-center gap-3">
              <span className="p-2 bg-primary/10 rounded-xl text-primary">
                <Settings2 size={24} />
              </span>
              Configuration de la Simulation
            </h1>
            <p className="text-muted-foreground mt-2 ml-14">Optimisez vos paramètres IA pour une expérience personnalisée.</p>
          </div>
          
          <div className="hidden md:flex items-center gap-2 px-4 py-2 bg-white rounded-full border border-slate-100 shadow-sm text-xs font-medium text-slate-500">
            <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            AVA ENGINE READY
          </div>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* LEFT - Main Configuration */}
          <div className="lg:col-span-7 xl:col-span-8 space-y-6">
            
            {/* Quick Settings Section */}
            <motion.section 
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100"
            >
              <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider mb-6 flex items-center gap-2">
                <Filter size={14} /> Réglages de base
              </h2>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-3">Langue d'interaction</label>
                  <div className="flex p-1 bg-slate-50 rounded-xl border border-slate-100 gap-1">
                    {languages.map((l) => (
                      <button
                        key={l.value}
                        onClick={() => setConfig({ ...config, language: l.value })}
                        className={`flex-1 py-2.5 px-2 rounded-lg text-sm font-medium transition-all ${
                          config.language === l.value
                            ? "bg-white text-primary shadow-sm ring-1 ring-primary/10"
                            : "text-slate-500 hover:text-slate-700"
                        }`}
                      >
                        <span className="mr-1.5">{l.flag}</span> {l.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-3">Mode de communication</label>
                  <div className="flex p-1 bg-slate-50 rounded-xl border border-slate-100 gap-1">
                    <button
                      onClick={() => setInteractionMode("text")}
                      className={`flex-1 py-2.5 px-3 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
                        interactionMode === "text"
                          ? "bg-white text-primary shadow-sm ring-1 ring-primary/10"
                          : "text-slate-500 hover:text-slate-700"
                      }`}
                    >
                      <MessageSquare size={16} /> Texte
                    </button>
                    <button
                      onClick={() => setInteractionMode("voice")}
                      className={`flex-1 py-2.5 px-3 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
                        interactionMode === "voice"
                          ? "bg-white text-primary shadow-sm ring-1 ring-primary/10"
                          : "text-slate-500 hover:text-slate-700"
                      }`}
                    >
                      <Mic size={16} /> Vocal
                    </button>
                  </div>
                </div>
              </div>
            </motion.section>

            {/* Doctor Profile Selection */}
            <motion.section 
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 }}
              className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100"
            >
              <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider mb-6 flex items-center gap-2">
                <User size={14} /> Profil du Docteur
              </h2>

              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-4">Style cognitif & comportemental</label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {styles.map((s) => (
                      <button
                        key={s.value}
                        onClick={() => setConfig({ ...config, doctor_style: s.value })}
                        className={`group relative flex flex-col items-start p-4 rounded-xl border transition-all text-left ${
                          config.doctor_style === s.value
                            ? "border-primary bg-primary/5 ring-1 ring-primary"
                            : "border-slate-100 bg-slate-50/50 hover:bg-slate-50 hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-center justify-between w-full mb-1">
                          <span className={`p-2 rounded-lg ${config.doctor_style === s.value ? "bg-primary text-white" : "bg-white text-slate-400 group-hover:text-primary transition-colors"}`}>
                            <s.icon size={18} />
                          </span>
                          {config.doctor_style === s.value && <CheckCircle2 size={18} className="text-primary" />}
                        </div>
                        <span className="font-bold text-slate-800 mt-2">{s.label}</span>
                        <span className="text-xs text-slate-500 leading-relaxed">{s.desc}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-2">Identité</label>
                    <div className="relative">
                      <input
                        type="text"
                        placeholder="Nom du médecin"
                        value={config.doctor_name}
                        onChange={(e) => setConfig({ ...config, doctor_name: e.target.value })}
                        className="w-full pl-10 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all text-sm"
                      />
                      <User size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-2">Secteur / Spécialité</label>
                    <div className="relative">
                      <select
                        value={config.doctor_specialty}
                        onChange={(e) => setConfig({ ...config, doctor_specialty: e.target.value })}
                        className="w-full pl-10 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all text-sm appearance-none"
                      >
                        {specialties.map((s) => (
                          <option key={s.value} value={s.value}>
                            {s.label}
                          </option>
                        ))}
                      </select>
                      <Stethoscope size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                    </div>
                  </div>
                </div>
              </div>
            </motion.section>

            {/* Simulation Parameters */}
            <motion.section 
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
              className="bg-white rounded-2xl p-6 shadow-sm border border-slate-100"
            >
              <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider mb-6 flex items-center gap-2">
                <ShieldAlert size={14} /> Paramètres de Simulation
              </h2>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <div>
                  <label className="block text-sm font-semibold text-slate-700 mb-4 flex items-center justify-between">
                    Niveau de complexité
                    <span className="text-[10px] text-primary bg-primary/10 px-2 py-0.5 rounded-full font-bold uppercase tracking-tight">Challenge</span>
                  </label>
                  <div className="flex gap-2">
                    {difficulties.map((d) => (
                      <button
                        key={d.value}
                        onClick={() => setConfig({ ...config, difficulty: d.value })}
                        className={`flex-1 flex flex-col items-center py-3 rounded-xl transition-all border ${
                          config.difficulty === d.value
                            ? "bg-primary border-primary text-white shadow-md shadow-primary/20"
                            : "bg-slate-50 border-slate-100 text-slate-600 hover:border-slate-300"
                        }`}
                      >
                        <span className="text-lg mb-1">{d.icon}</span>
                        <span className="text-[10px] font-bold uppercase tracking-wide">{d.value}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-4 text-sm">
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-2">Produit mis en avant</label>
                    <div className="relative">
                      <input
                        type="text"
                        value={config.product_focus}
                        onChange={(e) => setConfig({ ...config, product_focus: e.target.value })}
                        className="w-full pl-10 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                      />
                      <Pill size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                    </div>
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 mb-2">Durée de la visite</label>
                    <div className="relative">
                      <select
                        value={config.visit_format}
                        onChange={(e) => setConfig({ ...config, visit_format: e.target.value })}
                        className="w-full pl-10 pr-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all appearance-none"
                      >
                        {visitFormats.map((f) => (
                          <option key={f} value={f}>{f}</option>
                        ))}
                      </select>
                      <Clock size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                    </div>
                  </div>
                </div>
              </div>
            </motion.section>
          </div>

          {/* RIGHT - Dynamic Preview & Actions */}
          <div className="lg:col-span-5 xl:col-span-4 lg:sticky lg:top-8 space-y-6">
            <motion.div 
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              className="relative group bg-white rounded-2xl overflow-hidden shadow-xl border border-slate-100"
            >
              {/* Doctor Visual Card */}
              <div className="h-64 relative overflow-hidden">
                <img src={avaDoctorImage} alt="AI Doctor" className="w-full h-full object-cover object-top" />
                <div className="absolute inset-0 bg-gradient-to-t from-slate-900/80 via-transparent to-transparent" />
                
                <div className="absolute top-4 right-4 animate-bounce-slow">
                   <div className="bg-white/90 backdrop-blur p-2 rounded-full shadow-lg">
                      <span className="text-xl">👩‍⚕️</span>
                   </div>
                </div>

                <div className="absolute bottom-4 left-4 right-4">
                  <div className="flex items-center gap-3">
                    <div className="bg-primary p-2 rounded-lg shadow-lg">
                      <Brain size={20} className="text-white" />
                    </div>
                    <div>
                      <h4 className="text-white font-bold leading-none">Simulation IA</h4>
                      <p className="text-white/70 text-xs mt-1">Génération en temps réel active</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="p-6">
                <div className="flex items-center justify-between mb-6">
                  <h3 className="font-bold text-slate-800 flex items-center gap-2">
                    Aperçu de la session
                  </h3>
                  <div className="flex gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary/60 animate-pulse delay-75" />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary/30 animate-pulse delay-150" />
                  </div>
                </div>
                
                <div className="space-y-4 mb-8">
                  <div className="flex items-start gap-4 p-3 bg-slate-50 rounded-xl">
                    <div className="mt-1"><User size={16} className="text-slate-400" /></div>
                    <div>
                      <p className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Cible</p>
                      <p className="text-sm font-semibold text-slate-700">Dr. {config.doctor_name}</p>
                      <p className="text-xs text-slate-500">{config.doctor_specialty}</p>
                    </div>
                  </div>

                  <div className="flex items-start gap-4 p-3 bg-slate-50 rounded-xl">
                    <div className="mt-1"><Sparkles size={16} className="text-slate-400" /></div>
                    <div>
                      <p className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Scénario</p>
                      <p className="text-sm font-semibold text-slate-700">Focus {config.product_focus}</p>
                      <p className="text-xs text-slate-500">Niveau {config.difficulty} • {config.visit_format}</p>
                    </div>
                  </div>
                </div>

                {error && (
                  <motion.div 
                    initial={{ opacity: 0, x: -10 }} 
                    animate={{ opacity: 1, x: 0 }}
                    className="mb-6 flex items-center gap-3 p-4 bg-red-50 text-red-700 rounded-xl border border-red-100 text-sm"
                  >
                    <ShieldAlert size={18} />
                    {error}
                  </motion.div>
                )}

                <button
                  disabled={isStarting}
                  onClick={start}
                  className="w-full relative group overflow-hidden py-4 px-6 bg-primary text-white rounded-2xl font-bold shadow-lg shadow-primary/25 hover:shadow-xl hover:shadow-primary/35 transition-all duration-300 flex items-center justify-center gap-3 disabled:opacity-60"
                >
                  <div className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/20 to-white/0 -translate-x-full group-hover:translate-x-full transition-transform duration-1000 ease-in-out" />
                  {isStarting ? (
                    <>
                      <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      <span>Initialisation...</span>
                    </>
                  ) : (
                    <>
                      <Play size={18} className="fill-current" />
                      <span>Lancer la Simulation</span>
                      <ChevronRight size={18} className="group-hover:translate-x-1 transition-transform" />
                    </>
                  )}
                </button>
                
                <p className="text-[10px] text-center text-slate-400 mt-4 leading-relaxed">
                  En démarrant, vous acceptez de participer à une simulation générée par IA à des fins d'entraînement pédagogique.
                </p>
              </div>
            </motion.div>
          </div>
        </div>
      </div>
    </div>
  );
}
