import React, { useMemo, useState } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { Play, Settings2, Mic, MessageSquare, Globe, User, Stethoscope, Brain, Pill, Clock } from "lucide-react";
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
    { value: "Analysant", icon: Brain, desc: "Orienté preuves, études, mécanismes" },
    { value: "Contrôlant", icon: Clock, desc: "Peu de temps, va à l'essentiel" },
    { value: "Facilitant", icon: MessageSquare, desc: "Relationnel, confiance, écoute" },
    { value: "Promouvant", icon: Pill, desc: "Innovation, nouveauté" },
  ];

  const difficulties = ["Débutant", "Junior", "Confirmé", "Expert"];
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
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-slate-100 p-8">
      <div className="max-w-7xl mx-auto">
        <header className="mb-8 text-center">
          <h1 className="text-4xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
            Configuration Simulation
          </h1>
          <p className="text-muted-foreground mt-2">Personnalisez votre session d'entraînement AVA</p>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* LEFT - Configuration Panel */}
          <motion.div initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} className="lg:col-span-7 xl:col-span-8">
            <div className="bg-white/80 backdrop-blur-xl border border-white/20 shadow-xl rounded-2xl p-8">
              <div className="space-y-8">
                {/* Language & Mode row */}
                <div className="grid grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Globe size={16} /> Langue
                    </label>
                    <div className="flex gap-2">
                      {languages.map((l) => (
                        <button
                          key={l.value}
                          onClick={() => setConfig({ ...config, language: l.value })}
                          className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all ${
                            config.language === l.value
                              ? "bg-primary text-white shadow-md"
                              : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                          }`}
                        >
                          {l.flag} {l.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Mic size={16} /> Mode
                    </label>
                    <div className="flex gap-2">
                      <button
                        onClick={() => setInteractionMode("text")}
                        className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
                          interactionMode === "text"
                            ? "bg-primary text-white shadow-md"
                            : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                        }`}
                      >
                        <MessageSquare size={16} /> Texte
                      </button>
                      <button
                        onClick={() => setInteractionMode("voice")}
                        className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
                          interactionMode === "voice"
                            ? "bg-primary text-white shadow-md"
                            : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                        }`}
                      >
                        <Mic size={16} /> Vocal
                      </button>
                    </div>
                  </div>
                </div>

                {/* Doctor Name & Specialty */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <User size={16} /> Nom du médecin
                    </label>
                    <input
                      type="text"
                      value={config.doctor_name}
                      onChange={(e) => setConfig({ ...config, doctor_name: e.target.value })}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Stethoscope size={16} /> Spécialité
                    </label>
                    <select
                      value={config.doctor_specialty}
                      onChange={(e) => setConfig({ ...config, doctor_specialty: e.target.value })}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                    >
                      {specialties.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Style & Difficulty */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Brain size={16} /> Style du médecin
                    </label>
                    <select
                      value={config.doctor_style}
                      onChange={(e) => setConfig({ ...config, doctor_style: e.target.value })}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                    >
                      {styles.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.value} — {s.desc}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3">Niveau de difficulté</label>
                    <div className="flex gap-2">
                      {difficulties.map((d) => (
                        <button
                          key={d}
                          onClick={() => setConfig({ ...config, difficulty: d })}
                          className={`flex-1 py-2 px-2 rounded-lg text-xs font-medium transition-all ${
                            config.difficulty === d
                              ? "bg-primary text-white shadow-md"
                              : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                          }`}
                        >
                          {d}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Product & Format */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Pill size={16} /> Produit
                    </label>
                    <input
                      type="text"
                      value={config.product_focus}
                      onChange={(e) => setConfig({ ...config, product_focus: e.target.value })}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                      <Clock size={16} /> Format
                    </label>
                    <select
                      value={config.visit_format}
                      onChange={(e) => setConfig({ ...config, visit_format: e.target.value })}
                      className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all"
                    >
                      {visitFormats.map((f) => (
                        <option key={f} value={f}>
                          {f}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {error && <div className="text-sm text-red-600 bg-red-50 p-3 rounded-xl">{error}</div>}

                <button
                  disabled={isStarting}
                  onClick={start}
                  className="w-full py-4 px-6 bg-gradient-to-r from-primary to-accent hover:from-primary/90 hover:to-accent/90 text-white rounded-xl font-semibold shadow-lg hover:shadow-xl transition-all duration-300 flex items-center justify-center gap-2 group disabled:opacity-60"
                >
                  <Play size={20} className="fill-current group-hover:scale-110 transition-transform" />
                  {isStarting ? "Démarrage..." : "Démarrer la simulation"}
                </button>
              </div>
            </div>
          </motion.div>

          {/* RIGHT - Preview */}
          <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} className="lg:col-span-5 xl:col-span-4">
            <div className="sticky top-8">
              <div className="relative bg-white rounded-2xl overflow-hidden shadow-2xl border border-primary/20">
                <div className="h-64 bg-gradient-to-br from-slate-800 to-slate-900 relative overflow-hidden">
                  <img src={avaDoctorImage} alt="AI Doctor" className="w-full h-full object-cover object-top opacity-90" />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <div className="absolute bottom-4 left-4">
                    <div className="px-3 py-1 bg-white/90 rounded-full text-xs font-semibold text-primary">
                      {interactionMode === "voice" ? "🎤 Mode Vocal" : "💬 Mode Texte"}
                    </div>
                  </div>
                </div>

                <div className="p-6">
                  <h3 className="font-bold text-lg mb-3 flex items-center gap-2">
                    <Settings2 size={18} /> Récapitulatif
                  </h3>
                  
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between py-2 border-b border-slate-100">
                      <span className="text-slate-500">Médecin</span>
                      <span className="font-medium">Dr. {config.doctor_name}</span>
                    </div>
                    <div className="flex justify-between py-2 border-b border-slate-100">
                      <span className="text-slate-500">Spécialité</span>
                      <span className="font-medium">{config.doctor_specialty}</span>
                    </div>
                    <div className="flex justify-between py-2 border-b border-slate-100">
                      <span className="text-slate-500">Style</span>
                      <span className="font-medium">{config.doctor_style}</span>
                    </div>
                    <div className="flex justify-between py-2 border-b border-slate-100">
                      <span className="text-slate-500">Niveau</span>
                      <span className="font-medium">{config.difficulty}</span>
                    </div>
                    <div className="flex justify-between py-2 border-b border-slate-100">
                      <span className="text-slate-500">Produit</span>
                      <span className="font-medium">{config.product_focus}</span>
                    </div>
                    <div className="flex justify-between py-2">
                      <span className="text-slate-500">Format</span>
                      <span className="font-medium">{config.visit_format}</span>
                    </div>
                  </div>

                  <div className="mt-4 flex flex-wrap gap-2">
                    <div className="px-2 py-1 bg-primary/10 text-primary text-xs rounded-full">
                      {config.language.toUpperCase()}
                    </div>
                    <div className="px-2 py-1 bg-accent/10 text-accent text-xs rounded-full">
                      {config.doctor_style}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}