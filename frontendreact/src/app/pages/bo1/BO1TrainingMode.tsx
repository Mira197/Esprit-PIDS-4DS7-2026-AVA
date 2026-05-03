import React, { useEffect, useMemo, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/tabs";
import { motion } from "motion/react";
import { 
  Brain, Zap, BookOpen, MessageSquare, Trophy, 
  ChevronRight, RefreshCw, Loader2, AlertCircle,
  CheckCircle, XCircle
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
      // Transformer le format si nécessaire
      let formatted = res;
      if (res && res.length > 0 && !res[0].options) {
        // Format différent, essayer de normaliser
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
      // Transformer le format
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

  const answerQuiz = (selectedIdx: number) => {
    if (!quiz || quizCompleted) return;
    const current = quiz[quizIndex];
    const isCorrect = selectedIdx === current.correct_index;
    
    setQuizAnswers({ ...quizAnswers, [quizIndex]: selectedIdx });
    if (isCorrect) setQuizScore(prev => prev + 1);
    setShowExplanation(true);
    
    // Progression automatique après 2 secondes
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
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-slate-100 p-8">
      <div className="max-w-7xl mx-auto">
        <header className="mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
            Mode Entraînement
          </h1>
          <p className="text-muted-foreground mt-1">Quiz, flashcards et micro-simulations ciblées</p>
        </header>

        <div className="mb-6 bg-white rounded-2xl shadow-sm border border-slate-200 p-4">
          <div className="text-sm font-medium text-slate-700 mb-2">Product Name</div>
          <input
            type="text"
            value={productName}
            onChange={(e) => setProductName(e.target.value)}
            placeholder="Ex: Fersang"
            className="w-full max-w-md bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-sm focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none"
          />
        </div>

        <Tabs defaultValue="quiz" className="space-y-6">
          <TabsList className="bg-white shadow-sm border border-slate-200 rounded-xl p-1">
            <TabsTrigger value="quiz" className="rounded-lg gap-2">
              <Brain size={16} /> Quiz produits
            </TabsTrigger>
            <TabsTrigger value="situational" className="rounded-lg gap-2">
              <MessageSquare size={16} /> Quiz situationnel
            </TabsTrigger>
            <TabsTrigger value="flashcards" className="rounded-lg gap-2">
              <BookOpen size={16} /> Flashcards
            </TabsTrigger>
            <TabsTrigger value="micro" className="rounded-lg gap-2">
              <Zap size={16} /> Micro-simulation
            </TabsTrigger>
            <TabsTrigger value="progress" className="rounded-lg gap-2">
              <Trophy size={16} /> Progression
            </TabsTrigger>
          </TabsList>

          {/* Quiz Produits */}
          <TabsContent value="quiz">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-semibold text-slate-800">Quiz Produits VITAL</h2>
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-slate-600">Questions</span>
                    <input
                      type="number"
                      min={3}
                      max={15}
                      value={quizN}
                      onChange={(e) => setQuizN(Math.max(3, Math.min(15, Number(e.target.value) || 3)))}
                      className="w-20 bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    />
                  </div>
                  <select
                    value={quizGeneration}
                    onChange={(e) => setQuizGeneration(e.target.value as any)}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    title="Source"
                  >
                    <option value="auto">Auto (cache → IA)</option>
                    <option value="new">New (RAG+IA)</option>
                    <option value="cached">Cache only</option>
                  </select>
                  <button
                    onClick={generateQuiz}
                    disabled={isLoading}
                    className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 disabled:opacity-50"
                  >
                    {isLoading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                    Générer
                  </button>
                </div>
              </div>

              {isLoading && (
                <div className="flex justify-center py-12">
                  <Loader2 size={32} className="animate-spin text-primary" />
                  <span className="ml-2 text-slate-500">Génération IA en cours...</span>
                </div>
              )}

              {!isLoading && quiz && !quizCompleted && quiz[quizIndex] && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between text-sm text-slate-500">
                    <span>Question {quizIndex + 1}/{quiz.length}</span>
                    <span>Score: {quizScore}</span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full">
                    <div className="h-full bg-primary rounded-full transition-all" style={{ width: `${((quizIndex + 1) / quiz.length) * 100}%` }} />
                  </div>
                  
                  <div className="p-6 bg-slate-50 rounded-xl">
                    <p className="text-lg font-medium text-slate-800">{quiz[quizIndex].question}</p>
                  </div>
                  
                  <div className="space-y-3">
                    {quiz[quizIndex].options.map((opt, idx) => {
                      const isAnswered = quizAnswers[quizIndex] !== undefined;
                      const isSelected = quizAnswers[quizIndex] === idx;
                      const isCorrect = idx === quiz[quizIndex].correct_index;
                      
                      let bgColor = "border-slate-200 hover:border-primary hover:bg-primary/5";
                      if (isAnswered && isSelected) {
                        bgColor = isCorrect ? "border-green-500 bg-green-50" : "border-red-500 bg-red-50";
                      } else if (isAnswered && isCorrect) {
                        bgColor = "border-green-500 bg-green-50";
                      }
                      
                      return (
                        <button
                          key={idx}
                          onClick={() => !isAnswered && answerQuiz(idx)}
                          disabled={isAnswered}
                          className={`w-full text-left p-4 rounded-xl border transition-all disabled:opacity-80 ${bgColor}`}
                        >
                          <span className="font-medium text-slate-700">{String.fromCharCode(65 + idx)}.</span> {opt}
                          {isAnswered && isSelected && (
                            <span className="ml-2">
                              {isCorrect ? <CheckCircle size={16} className="inline text-green-500" /> : <XCircle size={16} className="inline text-red-500" />}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>

                  {showExplanation && quiz[quizIndex].explanation && (
                    <div className="p-4 bg-blue-50 rounded-xl text-sm text-blue-800">
                      💡 {quiz[quizIndex].explanation}
                    </div>
                  )}
                </div>
              )}

              {!isLoading && quiz && quizCompleted && (
                <div className="text-center py-8">
                  <div className={`text-5xl font-bold mb-4 ${quizScore / quiz.length >= 0.7 ? "text-green-600" : "text-orange-600"}`}>
                    {quizScore}/{quiz.length}
                  </div>
                  <p className="text-slate-600 mb-4">
                    {quizScore / quiz.length >= 0.7 ? "🎉 Félicitations !" : quizScore / quiz.length >= 0.5 ? "👍 Bon travail, continuez !" : "📚 Des révisions s'imposent. Utilisez les flashcards produits pour revoir."}
                  </p>
                  <button onClick={generateQuiz} className="px-6 py-2 bg-primary text-white rounded-xl">
                    Nouveau quiz
                  </button>
                </div>
              )}

              {!isLoading && !quiz && (
                <div className="text-center py-12 text-slate-500">
                  Cliquez sur "Générer" pour commencer un quiz IA basé sur le RAG
                </div>
              )}
            </div>
          </TabsContent>

          {/* Quiz Situationnel */}
          <TabsContent value="situational">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-semibold text-slate-800">Quiz Situationnel</h2>
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-slate-600">Scénarios</span>
                    <input
                      type="number"
                      min={3}
                      max={10}
                      value={sitN}
                      onChange={(e) => setSitN(Math.max(3, Math.min(10, Number(e.target.value) || 3)))}
                      className="w-20 bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    />
                  </div>
                  <select
                    value={sitTopic}
                    onChange={(e) => setSitTopic(e.target.value)}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    title="Thème"
                  >
                    {situationalTopics.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                  <select
                    value={sitGeneration}
                    onChange={(e) => setSitGeneration(e.target.value as any)}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    title="Source"
                  >
                    <option value="auto">Auto (cache → IA)</option>
                    <option value="new">New (RAG+IA)</option>
                    <option value="cached">Cache only</option>
                  </select>
                  <button
                    onClick={generateSituationalQuiz}
                    disabled={isLoading}
                    className="flex items-center gap-2 px-4 py-2 bg-accent text-white rounded-xl hover:bg-accent/90 disabled:opacity-50"
                  >
                    {isLoading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                    Générer
                  </button>
                </div>
              </div>

              {isLoading && (
                <div className="flex justify-center py-12">
                  <Loader2 size={32} className="animate-spin text-accent" />
                  <span className="ml-2 text-slate-500">Génération IA de scénarios...</span>
                </div>
              )}

              {!isLoading && quiz && quizType === "situationnel" && !quizCompleted && quiz[quizIndex] && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between text-sm text-slate-500">
                    <span>Scénario {quizIndex + 1}/{quiz.length}</span>
                    <span>Score: {quizScore}</span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full">
                    <div className="h-full bg-accent rounded-full transition-all" style={{ width: `${((quizIndex + 1) / quiz.length) * 100}%` }} />
                  </div>
                  
                  <div className="p-6 bg-slate-50 rounded-xl">
                    <p className="text-lg font-medium text-slate-800">{quiz[quizIndex].question}</p>
                  </div>
                  
                  <div className="space-y-3">
                    {quiz[quizIndex].options.map((opt, idx) => {
                      const isAnswered = quizAnswers[quizIndex] !== undefined;
                      const isSelected = quizAnswers[quizIndex] === idx;
                      const isCorrect = idx === quiz[quizIndex].correct_index;
                      
                      let bgColor = "border-slate-200 hover:border-accent hover:bg-accent/5";
                      if (isAnswered && isSelected) {
                        bgColor = isCorrect ? "border-green-500 bg-green-50" : "border-red-500 bg-red-50";
                      } else if (isAnswered && isCorrect) {
                        bgColor = "border-green-500 bg-green-50";
                      }
                      
                      return (
                        <button
                          key={idx}
                          onClick={() => !isAnswered && answerQuiz(idx)}
                          disabled={isAnswered}
                          className={`w-full text-left p-4 rounded-xl border transition-all disabled:opacity-80 ${bgColor}`}
                        >
                          <span className="font-medium text-slate-700">{String.fromCharCode(65 + idx)}.</span> {opt}
                        </button>
                      );
                    })}
                  </div>

                  {showExplanation && quiz[quizIndex].explanation && (
                    <div className="p-4 bg-blue-50 rounded-xl text-sm text-blue-800">
                      💡 {quiz[quizIndex].explanation}
                    </div>
                  )}
                </div>
              )}

              {!isLoading && quiz && quizType === "situationnel" && quizCompleted && (
                <div className="text-center py-8">
                  <div className={`text-5xl font-bold mb-4 ${quizScore / quiz.length >= 0.7 ? "text-green-600" : "text-orange-600"}`}>
                    {quizScore}/{quiz.length}
                  </div>
                  <p className="text-slate-600 mb-4">
                    {quizScore / quiz.length >= 0.7 ? "🎉 Excellente gestion des situations !" : "📚 Les micro-simulations peuvent vous aider à progresser."}
                  </p>
                  <button onClick={generateSituationalQuiz} className="px-6 py-2 bg-accent text-white rounded-xl">
                    Nouveau quiz
                  </button>
                </div>
              )}

              {!isLoading && (!quiz || quizType !== "situationnel") && (
                <div className="text-center py-12 text-slate-500">
                  Cliquez sur "Générer" pour des scénarios de visite médicale IA
                </div>
              )}
            </div>
          </TabsContent>

          {/* Flashcards */}
          <TabsContent value="flashcards">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-semibold text-slate-800">Flashcards</h2>
                <div className="flex items-center gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-slate-600">Cartes</span>
                    <input
                      type="number"
                      min={3}
                      max={30}
                      value={fcN}
                      onChange={(e) => setFcN(Math.max(3, Math.min(30, Number(e.target.value) || 3)))}
                      className="w-20 bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    />
                  </div>
                  <select
                    value={fcTopic}
                    onChange={(e) => setFcTopic(e.target.value)}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    title="Thème"
                  >
                    <option value="produits">Produit</option>
                    <option value="objections">Objections</option>
                    <option value="methodes">Méthode</option>
                    <option value="etapes">Étapes</option>
                    <option value="mixte">Mixte</option>
                  </select>
                  <select
                    value={fcGeneration}
                    onChange={(e) => setFcGeneration(e.target.value as any)}
                    className="bg-slate-50 border border-slate-200 rounded-lg px-2 py-1 text-sm"
                    title="Source"
                  >
                    <option value="auto">Auto (cache → IA)</option>
                    <option value="new">New (RAG+IA)</option>
                    <option value="cached">Cache only</option>
                  </select>
                  <button
                    onClick={generateFlashcards}
                    disabled={isLoading}
                    className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 disabled:opacity-50"
                  >
                    {isLoading ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                    Charger
                  </button>
                </div>
              </div>

              {isLoading && (
                <div className="flex justify-center py-12">
                  <Loader2 size={32} className="animate-spin text-primary" />
                  <span className="ml-2 text-slate-500">Génération IA des flashcards...</span>
                </div>
              )}

              {!isLoading && flashcards && flashcards.length > 0 && (
                <div className="space-y-6">
                  <div className="text-sm text-slate-500 text-center">
                    Carte {fcIndex + 1}/{flashcards.length} — {flashcards[fcIndex]?.category || ""}
                  </div>
                  
                  <motion.div 
                    initial={{ scale: 0.95, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    className="min-h-[250px] p-8 rounded-2xl text-center flex flex-col items-center justify-center"
                  >
                    {!fcRevealed ? (
                      <div className="bg-gradient-to-br from-primary to-accent text-white p-8 rounded-2xl w-full cursor-pointer" onClick={() => setFcRevealed(true)}>
                        <p className="text-xl font-medium">{flashcards[fcIndex]?.front || flashcards[fcIndex]?.question}</p>
                        <p className="text-sm opacity-70 mt-4">👆 Cliquez pour révéler</p>
                      </div>
                    ) : (
                      <div className="bg-slate-50 border-2 border-primary/30 p-8 rounded-2xl w-full">
                        <p className="text-lg text-slate-800">{flashcards[fcIndex]?.back || flashcards[fcIndex]?.answer}</p>
                      </div>
                    )}
                  </motion.div>

                  <div className="flex justify-center gap-4">
                    {fcRevealed && (
                      <>
                        <button 
                          onClick={() => {
                            if (fcIndex + 1 < flashcards.length) {
                              setFcIndex(fcIndex + 1);
                              setFcRevealed(false);
                            } else {
                              setFcIndex(0);
                              setFcRevealed(false);
                            }
                          }} 
                          className="px-6 py-2 bg-slate-600 text-white rounded-xl hover:bg-slate-700"
                        >
                          Suivant
                        </button>
                      </>
                    )}
                  </div>
                </div>
              )}

              {!isLoading && (!flashcards || flashcards.length === 0) && (
                <div className="text-center py-12 text-slate-500">
                  Cliquez sur "Charger (IA)" pour générer des flashcards dynamiques avec RAG
                </div>
              )}
            </div>
          </TabsContent>

          {/* Micro-simulation */}
          <TabsContent value="micro">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-semibold text-slate-800">Micro-simulation ciblée</h2>
                <div className="flex flex-wrap gap-2 justify-end">
                  {microModes.map((mode) => (
                    <button
                      key={mode.id}
                      onClick={() => {
                        setMicroMode(mode.id);
                        // Align UX with Streamlit: switching mode resets current exercise.
                        resetMicroSim();
                      }}
                      className={`px-3 py-1 rounded-lg text-sm font-medium transition-colors ${
                        microMode === mode.id
                          ? "bg-primary text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {mode.icon} {mode.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mb-4 p-4 bg-slate-50 border border-slate-200 rounded-xl">
                <div className="text-slate-800 font-medium">
                  {microModeInfo.icon} {microModeInfo.label}
                </div>
                <div className="text-sm text-slate-600 mt-1">{microModeInfo.description}</div>
                <div className="text-sm text-slate-500 mt-2">⏱️ {microModeInfo.duration}</div>
              </div>

              {microScore && !microScore?.score?.error && (
                <div className="mb-4 p-4 border rounded-xl bg-slate-50 border-slate-200">
                  <div className="font-semibold text-slate-800">
                    Score {microModeInfo.icon} {microModeInfo.label} : {microScore.focus_score}/10
                  </div>
                  {microScore.focus_score >= 7 ? (
                    <div className="mt-2 text-green-700">✅ Exercice réussi !</div>
                  ) : (
                    <div className="mt-2 text-amber-700">⚠️ À retravailler. Recommencez cet exercice.</div>
                  )}
                </div>
              )}

              {microScore?.score?.error && (
                <div className="mb-4 p-3 rounded-xl border border-amber-200 bg-amber-50 text-amber-800 text-sm">
                  {microScore.score.error}
                </div>
              )}

              {!microActive ? (
                <div className="text-center py-8 space-y-4">
                  <button onClick={startMicroSim} disabled={isLoading} className="px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90">
                    {isLoading ? <Loader2 size={16} className="animate-spin inline mr-2" /> : "🎮 "}Démarrer l'exercice
                  </button>
                  <button onClick={resetMicroSim} className="w-full py-2 bg-slate-100 text-slate-600 rounded-xl hover:bg-slate-200">
                    Reset exercice
                  </button>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="h-[350px] overflow-y-auto space-y-3 p-3 bg-slate-50 rounded-xl">
                    {microFirstMessage && (
                      <div className="flex justify-start">
                        <div className="max-w-[85%] bg-slate-200 rounded-xl p-3">
                          <div className="text-xs text-slate-500 mb-1">👨‍⚕️ Médecin</div>
                          <p className="text-sm">{microFirstMessage}</p>
                        </div>
                      </div>
                    )}
                    {microMessages.map((msg, idx) => (
                      <div key={idx} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                        <div className={`max-w-[85%] rounded-xl p-3 ${msg.role === "user" ? "bg-primary text-white" : "bg-slate-200 text-slate-800"}`}>
                          <div className="text-xs opacity-70 mb-1">{msg.role === "user" ? "👔 Vous" : "👨‍⚕️ Médecin"}</div>
                          <p className="text-sm">{msg.content}</p>
                        </div>
                      </div>
                    ))}
                    {isLoading && (
                      <div className="flex justify-center py-4">
                        <Loader2 size={20} className="animate-spin text-primary" />
                        <span className="ml-2 text-sm text-slate-500">Le médecin réfléchit...</span>
                      </div>
                    )}
                  </div>

                  <form onSubmit={sendMicroMessage} className="relative">
                    <input
                      type="text"
                      value={microInput}
                      onChange={(e) => setMicroInput(e.target.value)}
                      placeholder="Votre réponse..."
                      className="w-full bg-slate-50 border border-slate-200 rounded-xl pl-4 pr-12 py-3 focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none"
                    />
                    <button type="submit" className="absolute right-2 top-1/2 -translate-y-1/2 p-2 bg-primary text-white rounded-lg hover:bg-primary/90">
                      <ChevronRight size={18} />
                    </button>
                  </form>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <button
                      onClick={evaluateMicroSim}
                      disabled={isLoading || microMessages.length < 2}
                      className="w-full py-2 bg-slate-800 text-white rounded-xl hover:bg-slate-900 disabled:opacity-50"
                    >
                      ⏹️ Terminer & évaluer
                    </button>
                    <button
                      onClick={resetMicroSim}
                      className="w-full py-2 bg-slate-100 text-slate-600 rounded-xl hover:bg-slate-200"
                    >
                      Reset exercice
                    </button>
                  </div>

                </div>
              )}
            </div>
          </TabsContent>

          {/* Progression */}
          <TabsContent value="progress">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
              <h2 className="text-xl font-semibold text-slate-800 mb-6">Ma progression</h2>
              {progression?.summary ? (
                <div className="space-y-6">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="text-center p-4 bg-slate-50 rounded-xl">
                      <Trophy size={24} className="mx-auto mb-2 text-yellow-500" />
                      <div className="text-2xl font-bold">{progression.summary.level?.current?.name || "Stagiaire"}</div>
                      <div className="text-xs text-slate-500">Niveau</div>
                    </div>
                    <div className="text-center p-4 bg-slate-50 rounded-xl">
                      <div className="text-2xl font-bold">{progression.summary.level?.points || 0}</div>
                      <div className="text-xs text-slate-500">Points</div>
                    </div>
                    <div className="text-center p-4 bg-slate-50 rounded-xl">
                      <div className="text-2xl font-bold">{progression.summary.simulations || 0}</div>
                      <div className="text-xs text-slate-500">Simulations</div>
                    </div>
                    <div className="text-center p-4 bg-slate-50 rounded-xl">
                      <div className="text-2xl font-bold">{progression.summary.best_score || 0}/10</div>
                      <div className="text-xs text-slate-500">Meilleur score</div>
                    </div>
                  </div>

                  {progression.summary.badges?.length > 0 && (
                    <div>
                      <h3 className="font-semibold mb-3">🏅 Badges obtenus</h3>
                      <div className="flex flex-wrap gap-2">
                        {progression.summary.badges.map((b: any) => (
                          <span key={b.id} className="px-3 py-1 bg-yellow-50 text-yellow-700 rounded-full text-sm">
                            {b.icon} {b.label}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {progression.summary.competences && (
                    <div>
                      <h3 className="font-semibold mb-3">📊 Compétences</h3>
                      <div className="space-y-3">
                        {Object.entries(progression.summary.competences).map(([key, data]: [string, any]) => {
                          const avg = data?.average;
                          return (
                            <div key={key}>
                              <div className="flex justify-between text-sm mb-1">
                                <span className="capitalize">{key.replace(/_/g, " ")}</span>
                                <span>{avg ? `${avg}/10` : "—"}</span>
                              </div>
                              <div className="h-2 bg-slate-100 rounded-full">
                                <div className="h-full bg-primary rounded-full transition-all" style={{ width: `${(avg || 0) * 10}%` }} />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-center py-8 text-slate-500">Chargez votre progression...</div>
              )}
            </div>
          </TabsContent>
        </Tabs>

        {error && (
          <div className="fixed bottom-4 right-4 bg-red-100 border border-red-300 text-red-700 px-4 py-2 rounded-lg shadow-lg flex items-center gap-2 z-50">
            <AlertCircle size={16} /> {error}
          </div>
        )}
      </div>
    </div>
  );
}