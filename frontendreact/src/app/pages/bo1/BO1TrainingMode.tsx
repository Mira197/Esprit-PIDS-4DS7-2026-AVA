import React, { useEffect, useMemo, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/tabs";
import { motion, AnimatePresence } from "motion/react";
import { 
  Brain, Zap, BookOpen, MessageSquare, Trophy, 
  ChevronRight, RefreshCw, Loader2, AlertCircle,
  CheckCircle, XCircle, ChevronLeft, Settings, HelpCircle,
  Award, Star, Clock, Target, Send, Trash2, BookMarked,
  Search, LayoutDashboard, CheckCircle2, Lightbulb, X, Play
} from "lucide-react";
import { bo1Api, ensureUserId, type ChatMessage } from "../../services/bo1Api";

interface QuizQuestion {
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  type?: string;
  subtopic?: string;
  product?: string;
}

interface Flashcard {
  front: string;
  back: string;
  category: string;
  tag: string;
  question?: string;
  answer?: string;
}

export function BO1TrainingMode() {
  const userId = useMemo(() => ensureUserId(), []);
  const [progression, setProgression] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Shared product context (typed by user; used for RAG-based generation)
  const [productName, setProductName] = useState<string>("Fersang");

  // Quiz state
  const [quiz, setQuiz] = useState<QuizQuestion[] | null>(null);
  const [quizType, setQuizType] = useState<"produit" | "situationnel">("produit");
  const [quizIndex, setQuizIndex] = useState(0);
  const [quizAnswers, setQuizAnswers] = useState<Record<number, number>>({});
  const [quizScore, setQuizScore] = useState(0);
  const [quizCompleted, setQuizCompleted] = useState(false);
  const [showExplanation, setShowExplanation] = useState(false);
  const [quizN, setQuizN] = useState<number>(5);
  const [quizGeneration, setQuizGeneration] = useState<"auto" | "new" | "cached">("auto");

  // Situational quiz config
  const [sitN, setSitN] = useState<number>(4);
  const [sitTopic, setSitTopic] = useState<string>("Tous");
  const [sitGeneration, setSitGeneration] = useState<"auto" | "new" | "cached">("auto");

  const situationalTopics = useMemo(
    () => [
      { value: "Tous", label: "Tous" },
      { value: "ouverture", label: "Ouverture" },
      { value: "objections", label: "Objections" },
      { value: "synthese", label: "Synthèse" },
      { value: "closing", label: "Closing" },
      { value: "sondage", label: "Sondage" },
      { value: "argumentation", label: "Argumentation" },
      { value: "flash", label: "Visite Flash" },
      { value: "preuves", label: "Preuves" },
    ],
    []
  );

  // Flashcards state
  const [flashcards, setFlashcards] = useState<Flashcard[] | null>(null);
  const [fcIndex, setFcIndex] = useState(0);
  const [fcRevealed, setFcRevealed] = useState(false);
  const [fcN, setFcN] = useState<number>(10);
  const [fcTopic, setFcTopic] = useState<string>("mixte");
  const [fcGeneration, setFcGeneration] = useState<"auto" | "new" | "cached">("auto");
  const [isLoading, setIsLoading] = useState(false);

  // Micro-sim state
  const [microMode, setMicroMode] = useState<string>("objections");
  const [microMessages, setMicroMessages] = useState<ChatMessage[]>([]);
  const [microInput, setMicroInput] = useState("");
  const [microActive, setMicroActive] = useState(false);
  const [microFirstMessage, setMicroFirstMessage] = useState<string | null>(null);
  const [microScore, setMicroScore] = useState<any | null>(null);

  const microModes = useMemo(
    () =>
      [
        {
          id: "ouverture",
          label: "Ouverture / Permission",
          icon: "🚪",
          description:
            "Travaillez l'Instant Zéro : présentation, gestion du temps, obtenir la permission.",
          duration: "2-3 échanges",
          focus: "ouverture_permission",
        },
        {
          id: "objections",
          label: "Gestion des objections",
          icon: "🛡️",
          description: "Entraînez-vous sur les 4 objections les plus fréquentes avec A-C-R-V.",
          duration: "4-6 échanges",
          focus: "gestion_objections",
        },
        {
          id: "closing",
          label: "Closing & Engagement",
          icon: "🎯",
          description: "Détectez les signaux BIP et concluez avec un micro-engagement.",
          duration: "3-5 échanges",
          focus: "closing_engagement",
        },
        {
          id: "preuves",
          label: "Preuves & Crédibilité",
          icon: "📊",
          description: "Apprenez à utiliser les preuves au bon moment, sans surcharger.",
          duration: "3-5 échanges",
          focus: "preuves",
        },
        {
          id: "visite_flash",
          label: "Visite Flash",
          icon: "⚡",
          description:
            "Entraînez-vous au format ultra-court : 20-60 secondes, 1 bénéfice, 1 engagement.",
          duration: "1-2 échanges",
          focus: "adaptation_profil",
        },
        {
          id: "sondage",
          label: "Sondage & Découverte",
          icon: "🔍",
          description: "Posez les bonnes questions, pratiquez les relances, écoutez activement.",
          duration: "4-6 échanges",
          focus: "sondage",
        },
      ] as const,
    []
  );

  const microModeInfo = useMemo(
    () => microModes.find((m) => m.id === microMode) || microModes[1],
    [microMode, microModes]
  );

  // Charger la progression au montage
  useEffect(() => {
    (async () => {
      try {
        const p = await bo1Api.getProgression(userId);
        setProgression(p);
      } catch (e: any) {
        setError(e?.message || "Erreur progression");
      }
    })();
  }, [userId]);

  // === QUIZ PRODUITS - Logique IA intacte ===
  const generateQuiz = async () => {
    setIsLoading(true);
    setError(null);
    setQuizType("produit");
    setQuizCompleted(false);
    setQuizAnswers({});
    setQuizScore(0);
    setQuizIndex(0);
    try {
      const res = await bo1Api.generateQuiz({
        n: quizN,
        generation: quizGeneration,
        topic: "Tous",
        product: (productName || "").trim() || "Fersang",
      });
      let formatted = res;
      if (res && res.length > 0 && !res[0].options) {
        formatted = res.map((q: any) => ({
          question: q.question || q.text,
          options: q.options || q.choices || [],
          correct_index: q.correct_index || q.correct_answer_index || 0,
          explanation: q.explanation || "",
          type: "produit",
          product: q.product || ""
        }));
      }
      setQuiz(formatted);
    } catch (e: any) {
      setError(e?.message || "Erreur génération quiz");
    } finally {
      setIsLoading(false);
    }
  };

  // === QUIZ SITUATIONNEL - Logique IA intacte ===
  const generateSituationalQuiz = async () => {
    setIsLoading(true);
    setError(null);
    setQuizType("situationnel");
    setQuizCompleted(false);
    setQuizAnswers({});
    setQuizScore(0);
    setQuizIndex(0);
    try {
      const res = await bo1Api.generateSituationalQuiz({
        n: sitN,
        topic: sitTopic,
        generation: sitGeneration,
        product: (productName || "").trim() || "Fersang",
      });
      let formatted = res;
      if (res && res.length > 0 && !res[0].options) {
        formatted = res.map((q: any) => ({
          question: q.question || q.scenario || q.text,
          options: q.options || q.choices || [],
          correct_index: q.correct_index || 0,
          explanation: q.explanation || "",
          type: "situationnel",
          subtopic: q.subtopic || ""
        }));
      }
      setQuiz(formatted);
    } catch (e: any) {
      setError(e?.message || "Erreur génération quiz situationnel");
    } finally {
      setIsLoading(false);
    }
  };

  // === FLASHCARDS - Logique IA intacte ===
  const generateFlashcards = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await bo1Api.generateFlashcards({
        topic: fcTopic,
        product: (productName || "").trim() || "Fersang",
        n: fcN,
        generation: fcGeneration,
      });
      let formatted = res;
      if (res && res.length > 0) {
        formatted = res.map((c: any) => ({
          front: c.front || c.question || "",
          back: c.back || c.answer || "",
          category: c.category || "",
          tag: c.tag || ""
        }));
      }
      setFlashcards(formatted);
      setFcIndex(0);
      setFcRevealed(false);
    } catch (e: any) {
      setError(e?.message || "Erreur génération flashcards");
    } finally {
      setIsLoading(false);
    }
  };

  // === RÉPONSE AU QUIZ - Logique intacte ===
  const answerQuiz = (selectedIdx: number) => {
    if (!quiz || quizCompleted) return;
    const current = quiz[quizIndex];
    const isCorrect = selectedIdx === current.correct_index;
    
    setQuizAnswers({ ...quizAnswers, [quizIndex]: selectedIdx });
    if (isCorrect) setQuizScore(prev => prev + 1);
    setShowExplanation(true);
    
    setTimeout(() => {
      if (quizIndex + 1 < quiz.length) {
        setQuizIndex(prev => prev + 1);
        setShowExplanation(false);
      } else {
        setQuizCompleted(true);
        bo1Api.updateProgression({
          user_id: userId,
          event: "quiz_complete",
          meta: { score: quizScore + (isCorrect ? 1 : 0), total: quiz.length }
        }).catch(console.error);
      }
    }, 1500);
  };

  // === MICRO-SIMULATION - Logique IA intacte ===
  const startMicroSim = async () => {
    setIsLoading(true);
    setError(null);
    setMicroScore(null);
    try {
      const res = await bo1Api.startMicroSim({
        mode: microMode,
        product: "Fersang",
        difficulty: "Junior",
      });
      setMicroFirstMessage(res.first_message);
      setMicroMessages([]);
      setMicroActive(true);
    } catch (e: any) {
      setError(e?.message || "Erreur démarrage micro-simulation");
    } finally {
      setIsLoading(false);
    }
  };

  const sendMicroMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!microInput.trim() || isLoading) return;
    
    const text = microInput;
    setMicroInput("");
    setIsLoading(true);
    
    const updatedMessages = [...microMessages, { role: "user" as const, content: text }];
    setMicroMessages(updatedMessages);
    
    try {
      const res = await bo1Api.continueMicroSim({
        mode: microMode,
        product: "Fersang",
        difficulty: "Junior",
        user_text: text,
        messages: updatedMessages,
      });
      setMicroMessages(res.messages);
    } catch (e: any) {
      setError(e?.message);
    } finally {
      setIsLoading(false);
    }
  };

  const resetMicroSim = () => {
    setMicroActive(false);
    setMicroMessages([]);
    setMicroFirstMessage(null);
    setMicroScore(null);
  };

  const evaluateMicroSim = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await bo1Api.evaluateMicroSim({
        mode: microMode,
        difficulty: "Junior",
        first_message: microFirstMessage,
        messages: microMessages,
      });
      setMicroScore(res);
      setMicroActive(false);

      if (!res?.score?.error) {
        bo1Api
          .updateProgression({
            user_id: userId,
            event: "microsim_complete",
            mode: microMode,
          })
          .catch(console.error);
      }
    } catch (e: any) {
      setError(e?.message || "Erreur évaluation micro-simulation");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 md:p-8 pb-20 font-sans selection:bg-primary/20">
      <div className="max-w-6xl mx-auto">
        {/* Modern Header */}
        <header className="flex flex-col md:flex-row items-start md:items-center justify-between mb-10 gap-6">
          <div className="flex items-center gap-5">
            <div className="w-14 h-14 bg-white rounded-2xl shadow-xl shadow-primary/10 flex items-center justify-center border border-primary/10">
               <Brain className="text-primary" size={28} />
            </div>
            <div>
              <div className="flex items-center gap-2 mb-1">
                 <span className="text-[10px] font-black uppercase tracking-[0.2em] text-primary/60">Centre d'Excellence</span>
                 <div className="h-[1px] w-8 bg-primary/20" />
              </div>
              <h1 className="text-3xl font-black text-slate-800 tracking-tight">
                Mode Entraînement
              </h1>
            </div>
          </div>
          
          <div className="bg-white p-2 rounded-2xl border border-slate-100 shadow-sm flex items-center gap-3">
            <div className="px-4 py-2 bg-slate-50 rounded-xl border border-slate-100">
               <p className="text-[9px] font-black text-slate-400 uppercase tracking-widest leading-none mb-1">Produit Focus</p>
               <input
                type="text"
                value={productName}
                onChange={(e) => setProductName(e.target.value)}
                className="bg-transparent border-none p-0 text-sm font-bold text-slate-700 focus:ring-0 w-32 outline-none"
              />
            </div>
          </div>
        </header>

        <Tabs defaultValue="quiz" className="space-y-8">
          <div className="relative">
            <div className="absolute inset-0 bg-slate-200/50 h-[1px] top-1/2 -z-10" />
            <TabsList className="bg-transparent h-auto p-0 gap-2 flex flex-wrap justify-center md:justify-start">
              {[
                { value: "quiz", icon: Brain, label: "Quiz Produits" },
                { value: "situational", icon: MessageSquare, label: "Situations" },
                { value: "flashcards", icon: BookOpen, label: "Flashcards" },
                { value: "micro", icon: Zap, label: "Micro-Sim" },
                { value: "progress", icon: Award, label: "Progression" },
              ].map((tab) => (
                <TabsTrigger 
                  key={tab.value}
                  value={tab.value} 
                  className="bg-white border border-slate-200 data-[state=active]:bg-primary data-[state=active]:text-white data-[state=active]:border-primary px-5 py-2.5 rounded-xl shadow-sm hover:translate-y-[-2px] transition-all font-bold text-xs uppercase tracking-widest flex items-center gap-2"
                >
                  <tab.icon size={14} /> {tab.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </div>

          <AnimatePresence mode="wait">
            {/* Quiz Produits */}
            <TabsContent key="quiz" value="quiz" className="mt-0 outline-none">
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8"
              >
                {/* Configuration Sidebar */}
                <div className="lg:col-span-4 space-y-6">
                  <div className="bg-white rounded-3xl p-8 border border-slate-100 shadow-xl shadow-slate-200/50 relative overflow-hidden">
                    <div className="absolute top-0 right-0 p-4 opacity-5">
                       <HelpCircle size={80} className="text-primary" />
                    </div>
                    <h3 className="text-sm font-black text-slate-800 mb-6 uppercase tracking-widest flex items-center gap-2">
                       <Settings size={18} className="text-primary" /> Configuration
                    </h3>
                    
                    <div className="space-y-6 relative z-10">
                      <div>
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3 block">Nombre de questions</label>
                        <div className="flex items-center gap-4">
                          <input
                            type="range" min={3} max={15} value={quizN}
                            onChange={(e) => setQuizN(Number(e.target.value))}
                            className="flex-1 accent-primary"
                          />
                          <span className="w-10 h-10 bg-slate-50 rounded-xl flex items-center justify-center font-black text-primary border border-slate-100">{quizN}</span>
                        </div>
                      </div>

                      <div>
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3 block">Stratégie IA</label>
                        <select
                          value={quizGeneration}
                          onChange={(e) => setQuizGeneration(e.target.value as any)}
                          className="w-full bg-slate-50 border border-slate-100 rounded-2xl px-4 py-3 text-sm font-bold text-slate-700 outline-none focus:ring-2 focus:ring-primary/20 appearance-none"
                        >
                          <option value="auto">Auto (Smart Cache)</option>
                          <option value="new">Nouveau (Full RAG)</option>
                          <option value="cached">Ancienne session</option>
                        </select>
                      </div>

                      <button
                        onClick={generateQuiz}
                        disabled={isLoading}
                        className="w-full py-4 bg-primary text-white rounded-2xl font-black uppercase tracking-[0.2em] text-[10px] shadow-xl shadow-primary/20 hover:scale-[1.02] active:scale-95 transition-all disabled:opacity-50 flex items-center justify-center gap-2"
                      >
                        {isLoading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                        Générer le Quiz
                      </button>
                    </div>
                  </div>
                </div>

                {/* Question Area */}
                <div className="lg:col-span-8">
                  <div className="bg-white rounded-[2.5rem] border border-slate-100 shadow-2xl shadow-slate-200/60 min-h-[500px] flex flex-col overflow-hidden">
                    {isLoading ? (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
                        <div className="relative mb-8">
                           <div className="absolute inset-0 bg-primary/20 rounded-full animate-ping" />
                           <div className="relative w-24 h-24 bg-white rounded-full flex items-center justify-center border-4 border-primary shadow-xl">
                              <Brain size={40} className="text-primary animate-pulse" />
                           </div>
                        </div>
                        <h3 className="text-xl font-black text-slate-800 mb-2 italic">L'Intelligence Artificielle AVA prépare vos questions...</h3>
                        <p className="text-slate-400 text-sm font-medium">Analyse du RAG pour le produit {productName}</p>
                      </div>
                    ) : quiz && !quizCompleted && quiz[quizIndex] ? (
                      <>
                        <div className="p-8 border-b border-slate-50 flex items-center justify-between">
                          <div>
                            <span className="text-[10px] font-black text-primary uppercase tracking-[0.3em]">Question {quizIndex + 1} sur {quiz.length}</span>
                            <div className="h-1.5 w-48 bg-slate-100 rounded-full mt-2 overflow-hidden">
                               <motion.div 
                                 className="h-full bg-primary" 
                                 initial={{ width: 0 }}
                                 animate={{ width: `${((quizIndex + 1) / quiz.length) * 100}%` }}
                               />
                            </div>
                          </div>
                          <div className="bg-slate-50 px-4 py-2 rounded-xl border border-slate-100">
                             <span className="text-[10px] font-black text-slate-400 uppercase block tracking-tighter">Score</span>
                             <span className="text-xl font-black text-slate-800">{quizScore}</span>
                          </div>
                        </div>

                        <div className="p-10 flex-1">
                          <h2 className="text-2xl font-black text-slate-800 leading-tight mb-10 selection:bg-primary/20 capitalize first-letter:text-4xl first-letter:text-primary">
                            {quiz[quizIndex].question}
                          </h2>

                          <div className="space-y-4">
                            {quiz[quizIndex].options.map((opt, idx) => {
                              const isAnswered = quizAnswers[quizIndex] !== undefined;
                              const isSelected = quizAnswers[quizIndex] === idx;
                              const isCorrect = idx === quiz[quizIndex].correct_index;
                              
                              return (
                                <motion.button
                                  key={idx}
                                  initial={{ x: -20, opacity: 0 }}
                                  animate={{ x: 0, opacity: 1 }}
                                  transition={{ delay: idx * 0.1 }}
                                  onClick={() => !isAnswered && answerQuiz(idx)}
                                  disabled={isAnswered}
                                  className={`group w-full text-left p-6 rounded-2xl border-2 transition-all flex items-center gap-4 ${
                                    !isAnswered 
                                      ? "border-slate-50 hover:border-primary/50 hover:bg-slate-50 shadow-sm"
                                      : isCorrect 
                                        ? "border-emerald-500 bg-emerald-50" 
                                        : isSelected ? "border-red-500 bg-red-50" : "border-slate-100 opacity-50"
                                  }`}
                                >
                                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center font-black text-sm shrink-0 transition-colors ${
                                    !isAnswered ? "bg-slate-100 text-slate-500 group-hover:bg-primary group-hover:text-white" : isCorrect ? "bg-emerald-500 text-white" : isSelected ? "bg-red-500 text-white" : "bg-slate-100 text-slate-400"
                                  }`}>
                                    {String.fromCharCode(65 + idx)}
                                  </div>
                                  <span className={`text-base font-bold ${isCorrect ? 'text-emerald-900' : isSelected ? 'text-red-900' : 'text-slate-700'}`}>{opt}</span>
                                  {isAnswered && (isCorrect || isSelected) && (
                                    <div className="ml-auto">
                                      {isCorrect ? <CheckCircle size={20} className="text-emerald-500" /> : <XCircle size={20} className="text-red-500" />}
                                    </div>
                                  )}
                                </motion.button>
                              );
                            })}
                          </div>
                        </div>
                        
                        <AnimatePresence>
                          {showExplanation && (
                            <motion.div 
                              initial={{ height: 0 }} animate={{ height: 'auto' }}
                              className="bg-primary/5 border-t border-primary/10 overflow-hidden"
                            >
                               <div className="p-8 flex gap-4">
                                  <div className="w-10 h-10 bg-primary/20 rounded-xl flex items-center justify-center shrink-0">
                                     <Lightbulb size={20} className="text-primary" />
                                  </div>
                                  <div>
                                     <p className="text-[11px] font-black text-primary uppercase tracking-widest mb-1">Analyse de l'expert</p>
                                     <p className="text-sm font-medium text-slate-600 leading-relaxed italic selection:bg-primary/20">"{quiz[quizIndex].explanation}"</p>
                                  </div>
                               </div>
                            </motion.div>
                          )}
                        </AnimatePresence>
                      </>
                    ) : quizCompleted ? (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
                        <div className="w-24 h-24 bg-primary/10 rounded-full flex items-center justify-center mb-6">
                           <Trophy size={48} className="text-primary" />
                        </div>
                        <h2 className="text-4xl font-black text-slate-800 mb-2">{quizScore} / {quiz?.length || 0}</h2>
                        <p className="text-slate-500 font-bold max-w-sm mb-10">
                           {(quiz && quiz.length > 0 && quizScore / quiz.length >= 0.8) ? "Impressionnant ! Vous maîtrisez parfaitement le sujet." : "Bon score, quelques révisions vous permettront d'atteindre l'excellence."}
                        </p>
                        <button onClick={generateQuiz} className="px-10 py-4 bg-slate-900 text-white rounded-2xl font-black uppercase tracking-widest text-xs hover:scale-105 transition-transform">
                          Recommencer un Quiz
                        </button>
                      </div>
                    ) : (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 opacity-40">
                        <Search size={64} className="text-slate-300 mb-4" />
                        <p className="font-bold text-slate-400 uppercase tracking-widest">Prêt à tester vos connaissances ?</p>
                      </div>
                    )}
                  </div>
                </div>
              </motion.div>
            </TabsContent>

            {/* Quiz Situationnel */}
            <TabsContent key="situational" value="situational" className="mt-0 outline-none">
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8"
              >
                <div className="lg:col-span-4 space-y-6">
                  <div className="bg-white rounded-3xl p-8 border border-slate-100 shadow-xl shadow-slate-200/50">
                    <h3 className="text-sm font-black text-slate-800 mb-6 uppercase tracking-widest flex items-center gap-2">
                       <Settings size={18} className="text-accent" /> Configuration
                    </h3>
                    
                    <div className="space-y-6">
                      <div>
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3 block">Nombre de scénarios</label>
                        <div className="flex items-center gap-4">
                          <input
                            type="range" min={3} max={10} value={sitN}
                            onChange={(e) => setSitN(Number(e.target.value))}
                            className="flex-1 accent-accent"
                          />
                          <span className="w-10 h-10 bg-slate-50 rounded-xl flex items-center justify-center font-black text-accent border border-slate-100">{sitN}</span>
                        </div>
                      </div>

                      <div>
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3 block">Thème</label>
                        <select
                          value={sitTopic}
                          onChange={(e) => setSitTopic(e.target.value)}
                          className="w-full bg-slate-50 border border-slate-100 rounded-2xl px-4 py-3 text-sm font-bold text-slate-700 outline-none focus:ring-2 focus:ring-accent/20 appearance-none"
                        >
                          {situationalTopics.map((t) => (
                            <option key={t.value} value={t.value}>{t.label}</option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-3 block">Stratégie IA</label>
                        <select
                          value={sitGeneration}
                          onChange={(e) => setSitGeneration(e.target.value as any)}
                          className="w-full bg-slate-50 border border-slate-100 rounded-2xl px-4 py-3 text-sm font-bold text-slate-700 outline-none focus:ring-2 focus:ring-accent/20 appearance-none"
                        >
                          <option value="auto">Auto (Smart Cache)</option>
                          <option value="new">Nouveau (Full RAG)</option>
                          <option value="cached">Ancienne session</option>
                        </select>
                      </div>

                      <button
                        onClick={generateSituationalQuiz}
                        disabled={isLoading}
                        className="w-full py-4 bg-accent text-white rounded-2xl font-black uppercase tracking-[0.2em] text-[10px] shadow-xl shadow-accent/20 hover:scale-[1.02] active:scale-95 transition-all disabled:opacity-50 flex items-center justify-center gap-2"
                      >
                        {isLoading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                        Générer les Scénarios
                      </button>
                    </div>
                  </div>
                </div>

                <div className="lg:col-span-8">
                  <div className="bg-white rounded-[2.5rem] border border-slate-100 shadow-2xl shadow-slate-200/60 min-h-[500px] flex flex-col overflow-hidden">
                    {isLoading ? (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
                        <div className="relative mb-8">
                           <div className="absolute inset-0 bg-accent/20 rounded-full animate-ping" />
                           <div className="relative w-24 h-24 bg-white rounded-full flex items-center justify-center border-4 border-accent shadow-xl">
                              <MessageSquare size={40} className="text-accent animate-pulse" />
                           </div>
                        </div>
                        <h3 className="text-xl font-black text-slate-800 mb-2 italic">Génération de scénarios situationnels...</h3>
                      </div>
                    ) : quiz && quizType === "situationnel" && !quizCompleted && quiz[quizIndex] ? (
                      <>
                        <div className="p-8 border-b border-slate-50 flex items-center justify-between">
                          <div>
                            <span className="text-[10px] font-black text-accent uppercase tracking-[0.3em]">Scénario {quizIndex + 1} sur {quiz.length}</span>
                            <div className="h-1.5 w-48 bg-slate-100 rounded-full mt-2 overflow-hidden">
                               <motion.div 
                                 className="h-full bg-accent" 
                                 initial={{ width: 0 }}
                                 animate={{ width: `${((quizIndex + 1) / quiz.length) * 100}%` }}
                               />
                            </div>
                          </div>
                          <div className="bg-slate-50 px-4 py-2 rounded-xl border border-slate-100">
                             <span className="text-[10px] font-black text-slate-400 uppercase block tracking-tighter">Score</span>
                             <span className="text-xl font-black text-slate-800">{quizScore}</span>
                          </div>
                        </div>

                        <div className="p-10 flex-1">
                          <h2 className="text-2xl font-black text-slate-800 leading-tight mb-10 selection:bg-accent/20">
                            {quiz[quizIndex].question}
                          </h2>

                          <div className="space-y-4">
                            {quiz[quizIndex].options.map((opt, idx) => {
                              const isAnswered = quizAnswers[quizIndex] !== undefined;
                              const isSelected = quizAnswers[quizIndex] === idx;
                              const isCorrect = idx === quiz[quizIndex].correct_index;
                              
                              return (
                                <motion.button
                                  key={idx}
                                  initial={{ x: -20, opacity: 0 }}
                                  animate={{ x: 0, opacity: 1 }}
                                  transition={{ delay: idx * 0.1 }}
                                  onClick={() => !isAnswered && answerQuiz(idx)}
                                  disabled={isAnswered}
                                  className={`group w-full text-left p-6 rounded-2xl border-2 transition-all flex items-center gap-4 ${
                                    !isAnswered 
                                      ? "border-slate-50 hover:border-accent/50 hover:bg-slate-50 shadow-sm"
                                      : isCorrect 
                                        ? "border-emerald-500 bg-emerald-50" 
                                        : isSelected ? "border-red-500 bg-red-50" : "border-slate-100 opacity-50"
                                  }`}
                                >
                                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center font-black text-sm shrink-0 transition-colors ${
                                    !isAnswered ? "bg-slate-100 text-slate-500 group-hover:bg-accent group-hover:text-white" : isCorrect ? "bg-emerald-500 text-white" : isSelected ? "bg-red-500 text-white" : "bg-slate-100 text-slate-400"
                                  }`}>
                                    {String.fromCharCode(65 + idx)}
                                  </div>
                                  <span className={`text-base font-bold ${isCorrect ? 'text-emerald-900' : isSelected ? 'text-red-900' : 'text-slate-700'}`}>{opt}</span>
                                </motion.button>
                              );
                            })}
                          </div>
                        </div>
                        
                        <AnimatePresence>
                          {showExplanation && quiz[quizIndex]?.explanation && (
                            <motion.div 
                              initial={{ height: 0 }} animate={{ height: 'auto' }}
                              className="bg-accent/5 border-t border-accent/10 overflow-hidden"
                            >
                               <div className="p-8 flex gap-4">
                                  <div className="w-10 h-10 bg-accent/20 rounded-xl flex items-center justify-center shrink-0">
                                     <Lightbulb size={20} className="text-accent" />
                                  </div>
                                  <div>
                                     <p className="text-[11px] font-black text-accent uppercase tracking-widest mb-1">Analyse de l'expert</p>
                                     <p className="text-sm font-medium text-slate-600 leading-relaxed italic">"{quiz[quizIndex].explanation}"</p>
                                  </div>
                               </div>
                            </motion.div>
                          )}
                        </AnimatePresence>
                      </>
                    ) : quizCompleted && quizType === "situationnel" ? (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
                        <div className="w-24 h-24 bg-accent/10 rounded-full flex items-center justify-center mb-6">
                           <Trophy size={48} className="text-accent" />
                        </div>
                        <h2 className="text-4xl font-black text-slate-800 mb-2">{quizScore} / {quiz?.length || 0}</h2>
                        <p className="text-slate-500 font-bold max-w-sm mb-10">
                           {(quiz && quiz.length > 0 && quizScore / quiz.length >= 0.7) ? "🎉 Excellente gestion des situations !" : "📚 Les micro-simulations peuvent vous aider à progresser."}
                        </p>
                        <button onClick={generateSituationalQuiz} className="px-10 py-4 bg-accent text-white rounded-2xl font-black uppercase tracking-widest text-xs hover:scale-105 transition-transform">
                          Nouveau Quiz
                        </button>
                      </div>
                    ) : (
                      <div className="flex-1 flex flex-col items-center justify-center p-12 opacity-40">
                        <MessageSquare size={64} className="text-slate-300 mb-4" />
                        <p className="font-bold text-slate-400 uppercase tracking-widest">Générez des scénarios situationnels</p>
                      </div>
                    )}
                  </div>
                </div>
              </motion.div>
            </TabsContent>

            {/* Flashcards - UI améliorée avec logique intacte */}
            <TabsContent key="flashcards" value="flashcards" className="mt-0 outline-none">
              <motion.div 
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                className="max-w-4xl mx-auto space-y-8"
              >
                <div className="bg-white rounded-3xl p-6 border border-slate-100 shadow-xl flex flex-col md:flex-row items-center justify-between gap-6">
                   <div className="flex items-center gap-4">
                      <div className="w-12 h-12 bg-primary/10 rounded-2xl flex items-center justify-center text-primary">
                         <BookOpen size={24} />
                      </div>
                      <div>
                         <h3 className="font-black text-slate-800 uppercase tracking-tighter">Deck IA interactif</h3>
                         <p className="text-xs text-slate-400 font-bold uppercase italic">{flashcards?.length || 0} cartes disponibles</p>
                      </div>
                   </div>
                   
                   <div className="flex flex-wrap items-center justify-center gap-3">
                      <select value={fcTopic} onChange={(e) => setFcTopic(e.target.value)} className="bg-slate-50 border-none rounded-xl px-4 py-2 text-xs font-bold text-slate-600 outline-none uppercase tracking-tighter">
                        <option value="produits">Produits</option>
                        <option value="objections">Objections</option>
                        <option value="methodes">Méthodes</option>
                        <option value="mixte">Mixte</option>
                      </select>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-slate-400 font-black">N:</span>
                        <input
                          type="number"
                          min={3}
                          max={30}
                          value={fcN}
                          onChange={(e) => setFcN(Math.max(3, Math.min(30, Number(e.target.value) || 3)))}
                          className="w-16 bg-slate-50 border border-slate-100 rounded-xl px-2 py-2 text-xs font-bold text-slate-700 outline-none"
                        />
                      </div>
                      <select
                        value={fcGeneration}
                        onChange={(e) => setFcGeneration(e.target.value as any)}
                        className="bg-slate-50 border border-slate-100 rounded-xl px-3 py-2 text-xs font-bold text-slate-600 outline-none"
                      >
                        <option value="auto">Auto</option>
                        <option value="new">New RAG</option>
                        <option value="cached">Cache</option>
                      </select>
                      <button onClick={generateFlashcards} disabled={isLoading} className="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl text-xs font-black uppercase tracking-widest shadow-lg shadow-primary/20">
                        {isLoading ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} 
                        Charger IA
                      </button>
                   </div>
                </div>

                {!isLoading && flashcards && flashcards.length > 0 ? (
                  <div className="flex flex-col items-center">
                    <div className="w-full relative h-[450px] perspective-1000 group">
                      <motion.div 
                        initial={false}
                        animate={{ rotateY: fcRevealed ? 180 : 0 }}
                        transition={{ duration: 0.6, type: "spring", stiffness: 260, damping: 20 }}
                        onClick={() => setFcRevealed(!fcRevealed)}
                        className="w-full h-full relative preserve-3d cursor-pointer"
                        style={{ transformStyle: 'preserve-3d' }}
                      >
                        {/* Front */}
                        <div className="absolute inset-0 backface-hidden bg-white rounded-[3rem] shadow-2xl border-2 border-slate-100 p-12 flex flex-col items-center justify-center text-center">
                           <span className="absolute top-8 left-8 text-[10px] font-black text-primary/40 uppercase tracking-[0.4em]">Carte {fcIndex + 1} / {flashcards.length}</span>
                           <div className="w-20 h-20 bg-slate-50 rounded-full flex items-center justify-center mb-8 border border-slate-100 shadow-inner">
                              <HelpCircle size={32} className="text-slate-300" />
                           </div>
                           <h3 className="text-2xl md:text-3xl font-black text-slate-800 leading-tight">
                             {flashcards[fcIndex]?.front || flashcards[fcIndex]?.question}
                           </h3>
                           <p className="mt-12 text-[10px] font-black text-slate-300 uppercase tracking-widest animate-bounce">Cliquer pour découvrir</p>
                        </div>

                        {/* Back */}
                        <div className="absolute inset-0 backface-hidden bg-slate-900 rounded-[3rem] shadow-2xl p-12 flex flex-col items-center justify-center text-center" 
                             style={{ transform: 'rotateY(180deg)', backfaceVisibility: 'hidden' }}>
                           <span className="absolute top-8 left-8 text-[10px] font-black text-white/20 uppercase tracking-[0.4em]">Réponse Expert</span>
                           <h3 className="text-xl md:text-2xl font-bold text-white leading-relaxed italic">
                             "{flashcards[fcIndex]?.back || flashcards[fcIndex]?.answer}"
                           </h3>
                           <div className="mt-10 h-1 w-20 bg-primary/40 rounded-full" />
                        </div>
                      </motion.div>
                    </div>

                    <div className="flex items-center gap-6 mt-12 bg-white p-3 rounded-3xl border border-slate-100 shadow-xl">
                       <button 
                         onClick={() => { setFcIndex(Math.max(0, fcIndex - 1)); setFcRevealed(false); }}
                         className="p-4 bg-slate-50 text-slate-800 rounded-2xl hover:bg-slate-100 disabled:opacity-20"
                         disabled={fcIndex === 0}
                       >
                         <ChevronLeft size={24} />
                       </button>

                       <div className="flex gap-1.5">
                          {flashcards.slice(0, 8).map((_, i) => (
                            <div key={i} className={`h-2 rounded-full transition-all ${i === fcIndex ? 'w-8 bg-primary shadow-[0_0_10px_rgba(32,170,153,0.5)]' : 'w-2 bg-slate-200'}`} />
                          ))}
                       </div>

                       <button 
                         onClick={() => { 
                           if (fcIndex + 1 < flashcards.length) { setFcIndex(fcIndex + 1); setFcRevealed(false); }
                           else { setFcIndex(0); setFcRevealed(false); }
                         }}
                         className="p-4 bg-primary text-white rounded-2xl hover:scale-110 active:scale-95 transition-all shadow-lg shadow-primary/20"
                       >
                         <ChevronRight size={24} />
                       </button>
                    </div>
                  </div>
                ) : !isLoading && (
                  <div className="bg-white rounded-[2.5rem] border-2 border-dashed border-slate-200 p-24 text-center">
                     <BookMarked size={64} className="mx-auto text-slate-200 mb-6" />
                     <h3 className="text-xl font-black text-slate-800 mb-2 uppercase tracking-tighter">Votre deck est vide</h3>
                     <p className="text-slate-400 font-bold uppercase text-[10px] tracking-widest">Lancez une génération IA pour commencer à mémoriser</p>
                  </div>
                )}
              </motion.div>
            </TabsContent>

            {/* Micro-Simulation - UI améliorée avec logique intacte */}
            <TabsContent key="micro" value="micro" className="mt-0 outline-none">
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8"
              >
                {/* Mode Selection Grid */}
                <div className="lg:col-span-12">
                   <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
                      {microModes.map((mode) => (
                        <button
                          key={mode.id}
                          onClick={() => { setMicroMode(mode.id); resetMicroSim(); }}
                          className={`flex flex-col items-center p-5 rounded-3xl border-2 transition-all group ${
                            microMode === mode.id ? "border-primary bg-white shadow-xl shadow-primary/5" : "border-slate-50 bg-slate-50 hover:bg-white hover:border-slate-200"
                          }`}
                        >
                          <span className={`text-3xl mb-3 transition-transform group-hover:scale-110 ${microMode === mode.id ? 'scale-110' : ''}`}>{mode.icon}</span>
                          <span className={`text-[10px] font-black uppercase text-center tracking-tighter leading-tight ${microMode === mode.id ? 'text-primary' : 'text-slate-500'}`}>{mode.label}</span>
                        </button>
                      ))}
                   </div>
                </div>

                {/* Left side: Context & Score */}
                <div className="lg:col-span-4 space-y-6">
                   <div className="bg-slate-900 rounded-[2rem] p-8 text-white relative overflow-hidden">
                      <div className="absolute top-0 right-0 p-4 opacity-10 text-8xl">
                         {microModeInfo.icon}
                      </div>
                      <h3 className="text-xs font-black uppercase tracking-[0.2em] mb-8 text-primary">Objectif de l'exercice</h3>
                      <p className="text-lg font-bold mb-4 leading-tight">{microModeInfo.description}</p>
                      <div className="space-y-4">
                         <div className="flex items-center gap-3 bg-white/5 p-3 rounded-2xl border border-white/10">
                            <Clock size={16} className="text-primary" />
                            <span className="text-xs font-bold text-white/70 italic uppercase">{microModeInfo.duration} environ</span>
                         </div>
                         <div className="flex items-center gap-3 bg-white/5 p-3 rounded-2xl border border-white/10">
                            <Target size={16} className="text-primary" />
                            <span className="text-xs font-bold text-white/70 italic uppercase">Focus: {microModeInfo.focus.replace(/_/g, " ")}</span>
                         </div>
                      </div>
                   </div>

                   {microScore && (
                     <motion.div initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                       className={`rounded-[2rem] p-8 border-2 text-center ${microScore.focus_score >= 7 ? 'border-emerald-100 bg-white shadow-xl shadow-emerald-500/10' : 'border-amber-100 bg-white shadow-xl shadow-amber-500/10'}`}
                     >
                        <h3 className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-4">Résultat Analyse IA</h3>
                        <div className={`text-5xl font-black mb-2 ${microScore.focus_score >= 7 ? 'text-emerald-500' : 'text-amber-500'}`}>
                           {microScore.focus_score}/10
                        </div>
                        <p className={`text-xs font-black uppercase italic ${microScore.focus_score >= 7 ? 'text-emerald-600' : 'text-amber-600'}`}>
                           {microScore.focus_score >= 7 ? "Objectif Atteint !" : "Attention - À revoir"}
                        </p>
                     </motion.div>
                   )}
                </div>

                {/* Right side: Chat Area */}
                <div className="lg:col-span-8">
                   <div className="bg-white rounded-[2.5rem] border border-slate-100 shadow-2xl shadow-slate-200/60 min-h-[550px] flex flex-col overflow-hidden relative">
                      {!microActive ? (
                        <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
                           <div className="w-20 h-20 bg-slate-50 rounded-full flex items-center justify-center mb-6">
                              <Play size={32} className="text-primary ml-1" />
                           </div>
                           <h3 className="text-xl font-black text-slate-800 mb-6 uppercase tracking-tighter">Prêt pour l'entraînement ?</h3>
                           <button onClick={startMicroSim} disabled={isLoading} className="px-12 py-5 bg-primary text-white rounded-[2rem] font-black uppercase tracking-[0.2em] text-xs shadow-xl shadow-primary/20 hover:scale-[1.05] active:scale-95 transition-all">
                              {isLoading ? <Loader2 size={20} className="animate-spin" /> : "Lancer Micro-Simulation"}
                           </button>
                        </div>
                      ) : (
                        <>
                           <div className="flex-1 overflow-y-auto p-10 space-y-6 pb-24 scrollbar-thin scrollbar-thumb-slate-200">
                              {microFirstMessage && (
                                <div className="flex justify-start">
                                  <div className="bg-slate-100 border border-slate-200 rounded-[2rem] rounded-tl-none p-5 max-w-[80%] shadow-sm relative group overflow-hidden">
                                     <div className="absolute top-0 left-0 w-1 h-full bg-slate-300" />
                                     <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Médecin</p>
                                     <p className="text-sm font-medium text-slate-700 leading-relaxed italic">"{microFirstMessage}"</p>
                                  </div>
                                </div>
                              )}
                              
                              {microMessages.map((msg, idx) => (
                                <motion.div 
                                  initial={{ y: 10, opacity: 0 }} 
                                  animate={{ y: 0, opacity: 1 }}
                                  key={idx} 
                                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                                >
                                  <div className={`rounded-[2rem] p-5 max-w-[80%] shadow-sm overflow-hidden ${
                                    msg.role === "user" 
                                      ? "bg-primary text-white rounded-tr-none shadow-primary/20" 
                                      : "bg-slate-100 border border-slate-200 text-slate-800 rounded-tl-none"
                                  }`}>
                                     <p className={`text-[10px] font-black uppercase tracking-widest mb-2 opacity-60 ${msg.role === "user" ? 'text-white' : 'text-slate-400'}`}>
                                        {msg.role === "user" ? "Vous" : "Médecin"}
                                     </p>
                                     <p className="text-sm font-bold leading-relaxed">{msg.content}</p>
                                  </div>
                                </motion.div>
                              ))}
                              
                              {isLoading && (
                                <div className="flex justify-start">
                                   <div className="bg-slate-50 border border-slate-100 rounded-2xl px-6 py-4 flex items-center gap-3">
                                      <div className="flex gap-1">
                                         <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" />
                                         <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce delay-150" />
                                         <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce delay-300" />
                                      </div>
                                      <span className="text-[10px] font-black text-primary uppercase tracking-widest">Le médecin réagit...</span>
                                   </div>
                                </div>
                              )}
                           </div>

                           <div className="absolute bottom-0 left-0 right-0 p-6 bg-gradient-to-t from-white via-white to-transparent">
                              <form onSubmit={sendMicroMessage} className="relative group">
                                 <input
                                   type="text"
                                   value={microInput}
                                   onChange={(e) => setMicroInput(e.target.value)}
                                   placeholder="Développez votre argumentation ici..."
                                   className="w-full bg-slate-50 border border-slate-200 rounded-[2rem] pl-8 pr-16 py-5 text-sm font-bold text-slate-700 focus:ring-4 focus:ring-primary/10 focus:border-primary outline-none transition-all"
                                 />
                                 <button type="submit" className="absolute right-4 top-1/2 -translate-y-1/2 w-10 h-10 bg-primary text-white rounded-full flex items-center justify-center shadow-lg shadow-primary/20 hover:scale-110 active:scale-95 transition-all">
                                    <Send size={18} />
                                 </button>
                              </form>
                           </div>
                           
                           <div className="absolute top-6 right-6 flex gap-2">
                              <button onClick={evaluateMicroSim} disabled={isLoading || microMessages.length < 2} className="px-4 py-2 bg-slate-900/90 backdrop-blur rounded-xl text-[10px] font-black text-white uppercase tracking-widest hover:bg-black transition-all disabled:opacity-20">
                                Analyser
                              </button>
                               <button onClick={resetMicroSim} className="p-2 bg-white/90 backdrop-blur border border-slate-100 rounded-xl text-slate-400 hover:text-red-500 transition-colors">
                                <Trash2 size={16} />
                              </button>
                           </div>
                        </>
                      )}
                   </div>
                </div>
              </motion.div>
            </TabsContent>

            {/* Progression - UI améliorée avec données intactes */}
            <TabsContent key="progress" value="progress" className="mt-0 outline-none">
              <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} className="space-y-8">
                 <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                    {[
                      { label: "Niveau", value: progression?.summary?.level?.current?.name || "Stagiaire", icon: Trophy, color: "text-amber-500", bg: "bg-amber-50" },
                      { label: "Points Exp", value: progression?.summary?.level?.points || 0, icon: Star, color: "text-primary", bg: "bg-primary/5" },
                      { label: "Simulations", value: progression?.summary?.simulations || 0, icon: LayoutDashboard, color: "text-blue-500", bg: "bg-blue-50" },
                      { label: "Meilleur Score", value: `${progression?.summary?.best_score || 0}/10`, icon: Award, color: "text-emerald-500", bg: "bg-emerald-50" },
                    ].map((stat, i) => (
                      <div key={i} className="bg-white rounded-[2rem] p-6 border border-slate-100 shadow-xl shadow-slate-200/40 flex flex-col items-center text-center">
                         <div className={`w-12 h-12 ${stat.bg} ${stat.color} rounded-2xl flex items-center justify-center mb-4`}>
                            <stat.icon size={24} />
                         </div>
                         <h4 className="text-[10px] font-black text-slate-400 uppercase tracking-[0.2em] mb-1">{stat.label}</h4>
                         <p className="text-xl font-black text-slate-800 uppercase tracking-tighter">{stat.value}</p>
                      </div>
                    ))}
                 </div>

                 <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                    <div className="bg-white rounded-[2.5rem] p-10 border border-slate-100 shadow-xl">
                       <h3 className="text-sm font-black text-slate-800 mb-8 uppercase tracking-widest flex items-center gap-3">
                          <CheckCircle2 size={18} className="text-primary" /> Badges de Succès
                       </h3>
                       <div className="grid grid-cols-3 sm:grid-cols-4 gap-4">
                          {progression?.summary?.badges?.length > 0 ? progression.summary.badges.map((b: any) => (
                            <div key={b.id} className="group flex flex-col items-center text-center p-4 bg-slate-50 rounded-[2rem] hover:bg-white border-2 border-transparent hover:border-primary/20 transition-all cursor-help relative">
                               <span className="text-3xl mb-2 group-hover:scale-125 transition-transform">{b.icon}</span>
                               <span className="text-[9px] font-black text-slate-400 uppercase tracking-tighter group-hover:text-primary">{b.label}</span>
                            </div>
                          )) : (
                            <div className="col-span-4 p-8 text-center text-slate-300 font-black uppercase text-[10px] tracking-widest italic">Aucun badge débloqué pour le moment</div>
                          )}
                       </div>
                    </div>

                    <div className="bg-white rounded-[2.5rem] p-10 border border-slate-100 shadow-xl">
                        <h3 className="text-sm font-black text-slate-800 mb-8 uppercase tracking-widest flex items-center gap-3">
                          <Target size={18} className="text-primary" /> Maîtrise des Compétences
                       </h3>
                       <div className="space-y-6">
                          {progression?.summary?.competences ? Object.entries(progression.summary.competences).map(([key, data]: [string, any]) => (
                            <div key={key}>
                               <div className="flex justify-between items-center text-[10px] font-black uppercase text-slate-500 mb-2">
                                  <span>{key.replace(/_/g, " ")}</span>
                                  <span className="text-primary">{data?.average || 0}/10</span>
                               </div>
                               <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                                  <motion.div 
                                    initial={{ width: 0 }} 
                                    animate={{ width: `${(data?.average || 0) * 10}%` }}
                                    className="h-full bg-gradient-to-r from-primary to-accent rounded-full"
                                  />
                               </div>
                            </div>
                          )) : (
                            <div className="p-8 text-center text-slate-300 font-black uppercase text-[10px] tracking-widest italic">Analyse en cours...</div>
                          )}
                       </div>
                    </div>
                 </div>
              </motion.div>
            </TabsContent>
          </AnimatePresence>
        </Tabs>

        {error && (
          <motion.div 
            initial={{ y: 50, opacity: 0 }} 
            animate={{ y: 0, opacity: 1 }}
            className="fixed bottom-8 right-8 bg-slate-900 text-white px-6 py-4 rounded-2xl shadow-2xl flex items-center gap-4 z-50 border border-white/10 backdrop-blur-md"
          >
            <AlertCircle size={20} className="text-red-400" /> 
            <span className="text-xs font-bold uppercase tracking-widest">{error}</span>
            <button onClick={() => setError(null)} className="ml-4 opacity-50 hover:opacity-100 transition-opacity">
               <X size={16} />
            </button>
          </motion.div>
        )}
      </div>
    </div>
  );
}