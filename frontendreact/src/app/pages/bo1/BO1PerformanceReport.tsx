import React, { useMemo, useState, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import { 
  Download, Trophy, TrendingUp, AlertTriangle, CheckCircle, 
  Award, Star, Target, ChevronRight, FileText, BarChart3, 
  Lightbulb, ArrowUpRight, LayoutDashboard, Share2,
  Zap
} from "lucide-react";
import { Link } from "react-router";
import { bo1Api, bo1Storage, ensureUserId } from "../../services/bo1Api";

export function BO1PerformanceReport() {
  const userId = useMemo(() => ensureUserId(), []);
  const evaluation = bo1Storage.getEvaluation();
  const sessionId = bo1Storage.getSession();

  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [progression, setProgression] = useState<any | null>(null);

  useEffect(() => {
    if (userId) {
      bo1Api.getProgression(userId).then(setProgression).catch(console.error);
    }
  }, [userId]);

  const scoreGlobal = evaluation?.score_data?.score_global ?? null;
  const scores = evaluation?.score_data?.scores ?? {};
  const pointsForts: string[] = evaluation?.score_data?.points_forts ?? [];
  const pointsAmeliorer: Array<any> = evaluation?.score_data?.points_ameliorer ?? [];
  const niveauDetecte = evaluation?.score_data?.niveau_detecte ?? null;
  const engagementObtenu = evaluation?.score_data?.engagement_obtenu ?? false;

  const downloadPdf = async () => {
    if (!sessionId) return;
    setError(null);
    setIsDownloading(true);
    try {
      const blob = await bo1Api.generatePdfReport(sessionId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `rapport_AVA_${sessionId.slice(0, 8)}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError(e?.message || "Erreur PDF");
    } finally {
      setIsDownloading(false);
    }
  };

  const getScoreColor = (score: number) => {
    if (score >= 8) return "text-green-600";
    if (score >= 6) return "text-orange-600";
    return "text-red-600";
  };

  const getScoreBackground = (score: number) => {
    if (score >= 8) return "bg-green-50 border-green-200";
    if (score >= 6) return "bg-orange-50 border-orange-200";
    return "bg-red-50 border-red-200";
  };

  const scoreLabels: Record<string, string> = {
    preparation: "Préparation",
    ouverture_permission: "Ouverture/Permission",
    gestion_temps: "Gestion du temps",
    sondage: "Sondage",
    ecoute_active: "Écoute active",
    synthese: "Synthèse (QARE)",
    argumentation: "Argumentation",
    preuves: "Preuves",
    gestion_objections: "Gestion objections",
    adaptation_profil: "Adaptation profil",
    closing_engagement: "Closing & engagement",
    crm_tracabilite: "CRM/traçabilité",
    conformite_prudence: "Conformité",
    resilience_terrain: "Résilience terrain",
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 md:p-8 pb-20 font-sans selection:bg-primary/20">
      <div className="max-w-6xl mx-auto">
        {/* Modern Header */}
        <header className="flex flex-col md:flex-row items-start md:items-center justify-between mb-10 gap-6">
          <div className="flex items-center gap-5">
            <div className="w-14 h-14 bg-white rounded-2xl shadow-xl shadow-primary/10 flex items-center justify-center border border-primary/10">
               <Trophy className="text-amber-500" size={28} />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1">
                 <span className="text-[10px] font-black uppercase tracking-[0.2em] text-primary/60">Analyse de Simulation</span>
                 <div className="h-[1px] w-8 bg-primary/20" />
              </div>
              <h1 className="text-3xl font-black text-slate-800 tracking-tight">
                Rapport de Performance
              </h1>
            </div>
          </div>
          
          <div className="flex items-center gap-3 w-full md:w-auto">
            <button
              disabled={!sessionId || isDownloading}
              onClick={downloadPdf}
              className="flex-1 md:flex-none flex items-center justify-center gap-2 px-6 py-3 bg-white border border-slate-200 text-slate-700 rounded-xl font-bold hover:bg-slate-50 hover:border-slate-300 transition-all shadow-sm active:scale-95 disabled:opacity-50"
            >
              <Share2 size={18} className="text-slate-400" />
              Partager
            </button>
            <button
              disabled={!sessionId || isDownloading}
              onClick={downloadPdf}
              className="flex-1 md:flex-none flex items-center justify-center gap-2 px-6 py-3 bg-primary text-white rounded-xl font-bold hover:bg-primary/90 transition-all shadow-lg shadow-primary/20 active:scale-95 disabled:opacity-50"
            >
              <Download size={18} />
              {isDownloading ? "Génération..." : "Exporter PDF"}
            </button>
          </div>
        </header>

        {!evaluation && (
          <motion.div 
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="bg-white rounded-3xl border border-slate-100 p-12 text-center shadow-2xl shadow-slate-200/50"
          >
            <div className="w-20 h-20 bg-slate-50 rounded-full flex items-center justify-center mx-auto mb-6">
               <FileText className="text-slate-300" size={32} />
            </div>
            <h2 className="text-xl font-bold text-slate-800 mb-2">Aucune évaluation disponible</h2>
            <p className="text-slate-500 mb-8 max-w-sm mx-auto selection:bg-primary/10">
              Il semblerait que vous n'ayez pas encore terminé de simulation. Commencez une session pour obtenir votre analyse.
            </p>
            <Link 
              to="/bo1/simulation-config" 
              className="inline-flex items-center gap-2 bg-primary text-white px-8 py-4 rounded-2xl font-bold shadow-xl shadow-primary/20 hover:scale-105 transition-transform"
            >
              Démarrer une simulation
              <ChevronRight size={18} />
            </Link>
          </motion.div>
        )}

        {evaluation && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            
            {/* LEFT SIDEBAR - General Stats */}
            <div className="lg:col-span-4 space-y-6">
              
              {/* Hero Score Card */}
              <motion.div 
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                className={`group relative bg-white rounded-[2rem] shadow-2xl shadow-slate-200/60 border border-white p-8 text-center overflow-hidden`}
              >
                {/* Visual Accent */}
                <div className="absolute -top-24 -right-24 w-48 h-48 bg-primary/5 rounded-full blur-3xl group-hover:bg-primary/10 transition-colors" />
                
                <h3 className="text-[10px] font-black text-slate-400 mb-8 uppercase tracking-[0.25em]">Score Global</h3>
                
                <div className="relative inline-block mb-6">
                  <svg className="w-32 h-32 transform -rotate-90">
                    <circle 
                      cx="64" cy="64" r="58" 
                      className="stroke-slate-100" strokeWidth="8" fill="transparent" 
                    />
                    <motion.circle 
                      cx="64" cy="64" r="58" 
                      stroke="currentColor" strokeWidth="10" fill="transparent"
                      strokeDasharray={364.4}
                      initial={{ strokeDashoffset: 364.4 }}
                      animate={{ strokeDashoffset: 364.4 - (364.4 * (scoreGlobal || 0)) / 10 }}
                      transition={{ duration: 1.5, ease: "easeOut" }}
                      className={`${getScoreColor(scoreGlobal || 0)}`}
                      strokeLinecap="round"
                    />
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    <span className={`text-4xl font-black ${getScoreColor(scoreGlobal || 0)}`}>{scoreGlobal ?? "—"}</span>
                    <span className="text-[10px] font-bold text-slate-300">/ 10</span>
                  </div>
                </div>

                <div className="space-y-4 relative z-10">
                  {niveauDetecte && (
                    <div className="flex items-center justify-center gap-2 py-2 px-4 bg-slate-50 rounded-2xl border border-slate-100">
                      <Award size={16} className="text-primary" />
                      <span className="text-sm font-bold text-slate-700">Niveau {niveauDetecte}</span>
                    </div>
                  )}
                  
                  {engagementObtenu && (
                    <div className="flex items-center justify-center gap-2 py-2 px-4 bg-emerald-50 text-emerald-700 rounded-2xl border border-emerald-100">
                      <CheckCircle size={16} className="fill-emerald-500/20" />
                      <span className="text-sm font-bold uppercase tracking-tight">Vente Validée</span>
                    </div>
                  )}
                </div>
              </motion.div>

              {/* Progression Tracker */}
              {progression?.summary?.level && (
                <motion.div 
                  initial={{ opacity: 0, x: -20 }} 
                  animate={{ opacity: 1, x: 0 }} 
                  transition={{ delay: 0.1 }}
                  className="bg-white rounded-3xl shadow-xl shadow-slate-200/40 border border-slate-100 p-6 overflow-hidden relative"
                >
                  <div className="flex items-center justify-between mb-6">
                    <h3 className="font-bold text-slate-800 flex items-center gap-2 text-sm">
                      <TrendingUp size={18} className="text-primary" />
                      Maîtrise Globale
                    </h3>
                  </div>
                  
                  <div className="flex items-center gap-4 mb-6 p-4 bg-slate-50 rounded-2xl border border-slate-100">
                     <span className="text-2xl">{progression.summary.level.current.icon}</span>
                     <div>
                        <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest leading-none mb-1">Niveau Actuel</p>
                        <p className="font-black text-slate-800 uppercase italic tracking-tighter">{progression.summary.level.current.name}</p>
                     </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between text-xs font-bold mb-1">
                      <span className="text-slate-400 uppercase tracking-tighter">Progression</span>
                      <span className="text-primary">{progression.summary.level.progress_pct}%</span>
                    </div>
                    <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden p-0.5">
                      <motion.div 
                        initial={{ width: 0 }}
                        animate={{ width: `${progression.summary.level.progress_pct}%` }}
                        transition={{ duration: 1, delay: 0.5 }}
                        className="h-full bg-gradient-to-r from-primary to-accent rounded-full shadow-[0_0_10px_rgba(32,170,153,0.3)]"
                      />
                    </div>
                    <p className="text-[10px] text-slate-400 mt-3 text-center leading-relaxed">
                      Plus que <span className="text-slate-600 font-bold">{100 - progression.summary.level.progress_pct}%</span> pour atteindre <span className="text-primary font-bold uppercase">{progression.summary.level.next?.name}</span>
                    </p>
                  </div>
                </motion.div>
              )}

              {/* Smart Recommendations */}
              {evaluation.recommendations?.length > 0 && (
                <motion.div 
                  initial={{ opacity: 0, x: -20 }} 
                  animate={{ opacity: 1, x: 0 }} 
                  transition={{ delay: 0.2 }}
                  className="bg-slate-900 rounded-3xl shadow-2xl p-6 text-white overflow-hidden relative"
                >
                  <div className="absolute top-0 right-0 p-4 opacity-10">
                     <Target size={80} />
                  </div>
                  <h3 className="font-bold mb-6 flex items-center gap-2 text-sm relative z-10 uppercase tracking-widest">
                    <Lightbulb size={18} className="text-amber-400" />
                    Exercices Recommandés
                  </h3>
                  <div className="space-y-4 relative z-10">
                    {evaluation.recommendations.map((r, idx) => (
                      <div key={idx} className="group p-4 rounded-2xl bg-white/5 border border-white/10 hover:bg-white/10 transition-colors cursor-pointer capitalize">
                        <div className="font-bold flex items-center gap-3 text-sm mb-1">
                          <span className="text-xl">{r.icon}</span>
                          {r.label || "Exercice"}
                          <ArrowUpRight size={14} className="ml-auto opacity-0 group-hover:opacity-100 transition-opacity text-primary" />
                        </div>
                        <p className="text-[11px] text-white/50 leading-relaxed font-medium lowercase first-letter:uppercase">{r.description || ""}</p>
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </div>

            {/* MAIN CONTENT - Detailed breakdown */}
            <div className="lg:col-span-8 space-y-8">
              
              {/* Score Grid */}
              <motion.div 
                initial={{ opacity: 0, y: 20 }} 
                animate={{ opacity: 1, y: 0 }}
                className="bg-white rounded-[2rem] shadow-xl shadow-slate-200/40 border border-slate-100 overflow-hidden"
              >
                <div className="px-8 py-6 border-b border-slate-50 flex items-center justify-between">
                  <h3 className="font-black text-slate-800 flex items-center gap-3 text-sm uppercase tracking-widest">
                    <BarChart3 size={18} className="text-primary" />
                    Matrice de Compétences
                  </h3>
                  <span className="text-[10px] font-bold text-slate-400 bg-slate-50 px-3 py-1 rounded-full border border-slate-100">14 CRITÈRES ANALYSÉS</span>
                </div>
                <div className="p-8 grid grid-cols-1 md:grid-cols-2 gap-4">
                  {Object.entries(scoreLabels).map(([key, label], idx) => {
                    const score = scores[key] ?? 0;
                    return (
                      <motion.div 
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.05 * idx }}
                        key={key} 
                        className="group flex flex-col p-4 rounded-2xl bg-[#F8FAFC] border border-slate-100 hover:bg-white hover:border-primary/20 hover:shadow-md transition-all"
                      >
                        <div className="flex items-center justify-between mb-2">
                           <span className="text-xs font-bold text-slate-600 truncate mr-2">{label}</span>
                           <span className={`text-xs font-black ${getScoreColor(score)}`}>{score}<span className="text-[10px] opacity-40 ml-0.5">/10</span></span>
                        </div>
                        <div className="h-1.5 w-full bg-slate-200 rounded-full overflow-hidden">
                           <motion.div 
                             initial={{ width: 0 }}
                             animate={{ width: `${score * 10}%` }}
                             transition={{ duration: 0.8, delay: 0.2 + (0.05 * idx) }}
                             className={`h-full rounded-full ${score >= 8 ? 'bg-emerald-500' : score >= 6 ? 'bg-amber-500' : 'bg-red-500'}`}
                           />
                        </div>
                      </motion.div>
                    );
                  })}
                </div>
              </motion.div>

              {/* Insight Cards (Strengths/Improve) */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <motion.div 
                  initial={{ opacity: 0, x: -20 }} 
                  animate={{ opacity: 1, x: 0 }}
                  className="bg-white border border-emerald-100 rounded-[2rem] p-8 shadow-xl shadow-emerald-500/5 relative overflow-hidden"
                >
                  <div className="absolute top-0 right-0 h-32 w-32 bg-emerald-500/5 -mr-16 -mt-16 rounded-full blur-2xl" />
                  <h3 className="text-sm font-black text-emerald-800 mb-6 flex items-center gap-3 uppercase tracking-widest">
                    <CheckCircle size={20} className="text-emerald-500" />
                    Points Forts
                  </h3>
                  <div className="space-y-4">
                    {(pointsForts.length ? pointsForts : ["Analyse en cours..."]).map((it, i) => (
                      <div key={i} className="flex items-start gap-3 p-4 bg-emerald-50/50 rounded-2xl border border-emerald-100/50">
                        <div className="mt-1 w-5 h-5 bg-white rounded-full flex items-center justify-center border border-emerald-200 shadow-sm shrink-0">
                           <Star size={10} className="text-emerald-500 fill-emerald-500" />
                        </div>
                        <span className="text-sm font-medium text-emerald-900 leading-relaxed">{it}</span>
                      </div>
                    ))}
                  </div>
                </motion.div>

                <motion.div 
                  initial={{ opacity: 0, x: 20 }} 
                  animate={{ opacity: 1, x: 0 }}
                  className="bg-white border border-amber-100 rounded-[2rem] p-8 shadow-xl shadow-amber-500/5 relative overflow-hidden"
                >
                  <div className="absolute top-0 right-0 h-32 w-32 bg-amber-500/5 -mr-16 -mt-16 rounded-full blur-2xl" />
                  <h3 className="text-sm font-black text-amber-800 mb-6 flex items-center gap-3 uppercase tracking-widest">
                    <AlertTriangle size={20} className="text-amber-500" />
                    Axes de Progrès
                  </h3>
                  <div className="space-y-4">
                    {pointsAmeliorer.length ? (
                      pointsAmeliorer.map((p, i) => (
                        <div key={i} className="p-4 rounded-2xl bg-amber-50/50 border border-amber-100/50 group hover:bg-white transition-all hover:shadow-md">
                          <div className="font-bold text-amber-900 text-xs mb-1 uppercase tracking-tighter">{p.critere}</div>
                          <p className="text-[11px] text-amber-700/80 mb-3 font-medium leading-relaxed">{p.observation}</p>
                          <div className="flex items-start gap-2 p-2.5 bg-white rounded-xl border border-amber-100">
                             <Zap size={12} className="text-amber-500 mt-0.5 shrink-0" />
                             <span className="text-[10px] font-bold text-slate-600 leading-tight">ACTION: {p.action}</span>
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="p-4 text-center text-sm text-amber-900/40 font-bold italic">Excellent travail, aucune faiblesse majeure détectée.</div>
                    )}
                  </div>
                </motion.div>
              </div>

              {/* Coach Expert Feedback */}
              {evaluation.coach_feedback && (
                <motion.div 
                  initial={{ opacity: 0, y: 20 }} 
                  animate={{ opacity: 1, y: 0 }}
                  className="bg-white rounded-[2rem] border border-primary/10 p-8 shadow-2xl shadow-primary/5 relative group"
                >
                  <div className="absolute top-8 right-8 text-primary/10 group-hover:text-primary/20 transition-colors">
                     <LayoutDashboard size={64} />
                  </div>
                  <h3 className="text-sm font-black text-primary mb-6 flex items-center gap-3 uppercase tracking-widest">
                    🎓 Feedback Coach AVA
                  </h3>
                  <div className="relative z-10 text-sm text-slate-600 leading-loose whitespace-pre-wrap font-medium bg-slate-50/50 p-6 rounded-2xl border border-slate-100 italic selection:bg-primary/20">
                    "{evaluation.coach_feedback}"
                  </div>
                </motion.div>
              )}

              {error && (
                <div className="p-4 bg-red-50 text-red-700 rounded-2xl border border-red-100 text-xs font-bold flex items-center gap-2">
                  <AlertTriangle size={16} />
                  {error}
                </div>
              )}

              {/* Navigation Actions */}
              <div className="flex flex-col sm:flex-row items-center justify-end gap-4 pt-8">
                <Link to="/bo1/live-simulation" className="w-full sm:w-auto text-center text-slate-400 hover:text-slate-800 text-xs font-black uppercase tracking-widest py-3 px-6 transition-all">
                  ← Revoir Simulation
                </Link>
                <Link to="/bo1/training" className="w-full sm:w-auto bg-slate-800 text-white hover:bg-black px-10 py-4 rounded-2xl font-black uppercase tracking-widest text-xs shadow-xl shadow-slate-200 transition-all hover:-translate-y-1">
                  Menu d'Entraînement
                </Link>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}