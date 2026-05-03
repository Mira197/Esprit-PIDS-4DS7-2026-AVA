import React, { useMemo, useState, useEffect } from "react";
import { motion } from "motion/react";
import { Download, Trophy, TrendingUp, AlertTriangle, CheckCircle, Award, Star, Target } from "lucide-react";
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
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-slate-100 p-8 pb-20">
      <div className="max-w-7xl mx-auto">
        <header className="flex flex-col md:flex-row items-start md:items-center justify-between mb-8 gap-4">
          <div>
            <h1 className="text-3xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent flex items-center gap-3">
              <Trophy className="text-yellow-500" />
              Rapport de performance
            </h1>
            <p className="text-muted-foreground mt-1">Analyse détaillée de votre simulation</p>
          </div>
          <button
            disabled={!sessionId || isDownloading}
            onClick={downloadPdf}
            className="flex items-center gap-2 px-4 py-2 border border-border bg-white rounded-xl hover:bg-slate-50 transition-colors disabled:opacity-60 shadow-sm"
          >
            <Download size={18} />
            {isDownloading ? "Génération..." : "Exporter PDF"}
          </button>
        </header>

        {!evaluation && (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center shadow-sm">
            <div className="text-slate-500 mb-4">Aucune évaluation trouvée pour cette session.</div>
            <Link to="/bo1/simulation-config" className="text-primary font-medium hover:underline">
              Démarrer une nouvelle simulation
            </Link>
          </div>
        )}

        {evaluation && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            {/* Left Column - Score & Level */}
            <div className="lg:col-span-4 space-y-6">
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className={`bg-white rounded-2xl shadow-sm border p-8 text-center relative overflow-hidden ${getScoreBackground(scoreGlobal || 0)}`}
              >
                <div className="absolute top-0 left-0 w-full h-2 bg-gradient-to-r from-primary to-accent" />
                <h3 className="text-sm font-medium text-slate-500 mb-4 uppercase tracking-wider">Score Global</h3>
                <div className={`text-6xl font-bold ${getScoreColor(scoreGlobal || 0)}`}>
                  {scoreGlobal ?? "—"}
                </div>
                <div className="text-sm text-slate-500 mt-1">/10</div>
                
                {niveauDetecte && (
                  <div className="mt-4 inline-flex items-center gap-2 px-3 py-1.5 bg-white/80 rounded-full text-sm">
                    <Award size={16} className="text-primary" />
                    <span className="font-medium">Niveau: {niveauDetecte}</span>
                  </div>
                )}
                
                {engagementObtenu && (
                  <div className="mt-2 inline-flex items-center gap-2 px-3 py-1.5 bg-green-50 text-green-700 rounded-full text-sm">
                    <CheckCircle size={16} />
                    <span>Engagement obtenu</span>
                  </div>
                )}
              </motion.div>

              {progression?.summary?.level && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
                  className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
                  <h3 className="font-semibold text-slate-800 mb-3 flex items-center gap-2">
                    <TrendingUp size={18} className="text-primary" />
                    Progression générale
                  </h3>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm text-slate-600">Niveau actuel</span>
                    <span className="font-bold text-primary">
                      {progression.summary.level.current.icon} {progression.summary.level.current.name}
                    </span>
                  </div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm text-slate-600">Points totaux</span>
                    <span className="font-bold">{progression.summary.level.points}</span>
                  </div>
                  <div className="mt-3">
                    <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div 
                        className="h-full bg-gradient-to-r from-primary to-accent rounded-full transition-all"
                        style={{ width: `${progression.summary.level.progress_pct}%` }}
                      />
                    </div>
                    <p className="text-xs text-slate-500 mt-1 text-center">
                      {progression.summary.level.progress_pct}% vers {progression.summary.level.next?.name}
                    </p>
                  </div>
                </motion.div>
              )}

              {evaluation.recommendations?.length > 0 && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}
                  className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
                  <h3 className="font-semibold text-slate-800 mb-4 flex items-center gap-2">
                    <Target size={18} className="text-accent" />
                    Exercices recommandés
                  </h3>
                  <div className="space-y-3">
                    {evaluation.recommendations.map((r, idx) => (
                      <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                        <div className="font-medium text-slate-800 flex items-center gap-2">
                          {r.icon} {r.label || "Exercice"}
                        </div>
                        <div className="text-sm text-slate-500 mt-1">{r.description || ""}</div>
                        {r.score && (
                          <div className="text-xs text-slate-400 mt-2">Score: {r.score}/10</div>
                        )}
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </div>

            {/* Right Column - Detailed Scores */}
            <div className="lg:col-span-8 space-y-6">
              <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
                className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
                <div className="p-5 border-b border-slate-100 bg-slate-50">
                  <h3 className="font-semibold text-slate-800">Scores détaillés - 14 critères</h3>
                </div>
                <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {Object.entries(scoreLabels).map(([key, label]) => {
                    const score = scores[key] ?? 0;
                    return (
                      <div key={key} className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-100">
                        <span className="text-sm text-slate-700">{label}</span>
                        <span className={`text-sm font-bold ${getScoreColor(score)}`}>
                          {score}/10
                        </span>
                      </div>
                    );
                  })}
                </div>
              </motion.div>

              {/* Strengths & Improvements */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <motion.div initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }}
                  className="bg-green-50/70 border border-green-200 rounded-2xl p-6">
                  <h3 className="text-lg font-semibold text-green-800 mb-4 flex items-center gap-2">
                    <CheckCircle size={20} />
                    Points forts
                  </h3>
                  <ul className="space-y-2">
                    {(pointsForts.length ? pointsForts : ["Aucun point fort identifié"]).map((it, i) => (
                      <li key={i} className="text-sm text-green-900/80 flex items-start gap-2">
                        <Star size={14} className="text-green-600 mt-0.5 shrink-0" />
                        <span>{it}</span>
                      </li>
                    ))}
                  </ul>
                </motion.div>

                <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }}
                  className="bg-orange-50/70 border border-orange-200 rounded-2xl p-6">
                  <h3 className="text-lg font-semibold text-orange-800 mb-4 flex items-center gap-2">
                    <AlertTriangle size={20} />
                    Axes d'amélioration
                  </h3>
                  <ul className="space-y-3">
                    {pointsAmeliorer.length ? (
                      pointsAmeliorer.map((p, i) => (
                        <li key={i} className="text-sm text-orange-900/80">
                          <div className="font-medium text-orange-800">{p.critere}</div>
                          <div className="text-xs text-orange-700/70 mt-0.5">{p.observation}</div>
                          <div className="text-xs text-orange-600 mt-1">💡 {p.action}</div>
                        </li>
                      ))
                    ) : (
                      <li className="text-sm text-orange-900/80">Aucune amélioration suggérée</li>
                    )}
                  </ul>
                </motion.div>
              </div>

              {/* Coach Feedback */}
              {evaluation.coach_feedback && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
                  className="bg-indigo-50/70 border border-indigo-200 rounded-2xl p-6">
                  <h3 className="text-lg font-semibold text-indigo-800 mb-3 flex items-center gap-2">
                    🎓 Feedback Coach AVA
                  </h3>
                  <div className="text-sm text-indigo-900/80 leading-relaxed whitespace-pre-wrap">
                    {evaluation.coach_feedback}
                  </div>
                </motion.div>
              )}

              {error && <div className="text-sm text-red-600">{error}</div>}

              <div className="flex justify-end gap-4 pt-4">
                <Link to="/bo1/live-simulation" className="text-slate-500 hover:text-slate-700 text-sm font-medium py-2 px-4 transition-colors">
                  ← Retour à la simulation
                </Link>
                <Link to="/bo1/training" className="bg-primary text-white hover:bg-primary/90 text-sm font-medium py-2 px-6 rounded-xl shadow-md transition-all">
                  Mode entraînement
                </Link>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}