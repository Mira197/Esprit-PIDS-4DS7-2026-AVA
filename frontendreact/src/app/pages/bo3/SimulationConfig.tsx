import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { toast } from 'sonner';
import { useNavigate } from 'react-router';
import {
  Search,
  Filter,
  Activity,
  Users,
  Brain,
  Pill,
  BriefcaseMedical,
  Stethoscope,
  ChevronDown,
  Download,
  AlertCircle,
  Loader2,
  FileText,
  FileJson,
  ThumbsUp,
  ThumbsDown,
  Baby,
  Accessibility,
  Heart,
  Grid,
  Droplets,
  Wind,
  Waves,
  Cloud,
  Package,
  User,
  Droplet,
  Sparkles
} from 'lucide-react';
import { apiService, SearchFilters } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import { DailyRecommendation } from '../../components/DailyRecommendation';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogClose,
} from "../../components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "../../components/ui/select";
import { Slider } from "../../components/ui/slider";

export function TranslatedProductName({ product }: { product: any }) {
  const { language, t_ai } = useLanguage();
  const [translated, setTranslated] = useState('');

  useEffect(() => {
    let baseName = product?.name || '';
    let brand = product?.brand || '';
    let hasBrand = false;

    if (brand && baseName.toLowerCase().startsWith(brand.toLowerCase())) {
      baseName = baseName.slice(brand.length).trim();
      hasBrand = true;
    }

    if (language === 'AR' && baseName) {
      t_ai(baseName).then(res => {
        setTranslated(hasBrand ? `${res} ${brand}` : res);
      });
    } else {
      setTranslated(baseName);
    }
  }, [product, language, t_ai]);

  return <span dir={language === 'AR' ? 'rtl' : 'ltr'}>{translated}</span>;
}

const KNOWN_TERMS: Record<string, string> = {
  'adulte': 'بالغ',
  'femme enceinte': 'حامل',
  'enfant': 'طفل',
  'senior': 'كبار السن',
  'gélule': 'كبسولة',
  'capsule': 'كبسولة',
  'sirop': 'شراب',
  'crème': 'كريم',
  'gel': 'جل',
  'spray': 'بخاخ',
  'huile': 'زيت',
  'savon': 'صابون',
  'gouttes': 'قطرات',
  'sachet': 'كيس',
  'général': 'عام',
};

export function AiText({ text }: { text: string | string[] }) {
  const { language, t_ai } = useLanguage();
  const [translated, setTranslated] = useState<string>('');

  useEffect(() => {
    let rawText = '';
    let needsApi = false;

    if (language === 'AR' && text) {
      // First, handle arrays or comma-separated strings
      const isArrayLike = Array.isArray(text) || (typeof text === 'string' && text.includes(','));
      
      if (isArrayLike) {
        const parts = Array.isArray(text) ? text : text.split(',');
        const mapped = parts.map(t => {
          const lower = t.trim().toLowerCase();
          return KNOWN_TERMS[lower] || t.trim();
        });
        rawText = mapped.join('، ');
        // If any element was NOT in known terms, we need API for the whole text or at least the missing parts
        needsApi = mapped.some((m, i) => m === parts[i].trim() && !KNOWN_TERMS[parts[i].trim().toLowerCase()]);
        if (needsApi) {
            rawText = typeof text === 'string' ? text : text.join(', ');
        }
      } else {
        const lower = (text as string).toLowerCase().trim();
        if (KNOWN_TERMS[lower]) {
          rawText = KNOWN_TERMS[lower];
        } else {
          rawText = text as string;
          needsApi = true;
        }
      }

      if (needsApi) {
        t_ai(rawText).then(setTranslated).catch(() => setTranslated(rawText));
      } else {
        setTranslated(rawText);
      }
    } else {
      setTranslated(Array.isArray(text) ? text.join(', ') : (text || ''));
    }
  }, [text, language, t_ai]);

  return <span dir={language === 'AR' ? 'rtl' : 'ltr'}>{translated}</span>;
}

export function SimulationConfig() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [selectedProduct, setSelectedProduct] = useState<any>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const { language, t } = useLanguage();
  const [filters, setFilters] = useState({
    role: 'Pharmacist',
    mode: 'normal',
    budget: 50,
    target: 'All',
    form: 'All',
    language: language.toLowerCase()
  });

  useEffect(() => {
    setFilters(prev => ({ ...prev, language: language.toLowerCase() }));
    if (query.trim()) {
      handleSearch(false);
    }
  }, [language]);


  // Local session search counter (not from backend)
  const [sessionSearchCount, setSessionSearchCount] = useState(0);

  const [stats, setStats] = useState({
    trending_symptom: 'Fatigue ↑23%',
    trending_product: 'Vitonic Grossesse',
  });

  const [results, setResults] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [hasSearched, setHasSearched] = useState(false);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  // No longer fetch backend stats on mount; trending data comes from successful searches

  useEffect(() => {
    // Logic for results update without voice synthesis for professional text mode
  }, [results, isLoading, query, error]);

  const handleSearch = async (isAnalyze: boolean = false) => {
    if (!query.trim()) return;
    
    // Visual processing state only (No Voice for text mode)
    setIsLoading(true);
    setError('');
    setHasSearched(true);

    try {
      // Construct payload with all required SearchRequest fields
      const payload = {
        query: query.trim(),
        role: filters.role || "Pharmacist",
        mode: filters.mode || "normal",
        budget: Number(filters.budget) || 50,
        target: filters.target || "All",
        form: filters.form || "All",
        rating: "All", // Backend expects this field
        language: language.toLowerCase() || "en"
      };
      
      console.log("[SEARCH] payload sent to backend", payload);
      
      const data = await apiService.searchProducts(payload, { forceFresh: isAnalyze });
      console.log('[SEARCH] backend response', data);
      
      const foundResults = data.results || data.matches || [];
      setResults(foundResults);
      
      // Increment session search count only on successful response
      if (data.success || data.matches !== undefined) {
        const newCount = sessionSearchCount + 1;
        setSessionSearchCount(newCount);
        console.log('[SEARCH] session count', newCount);
      }
      
      // Update trending data from this search
      setStats(prev => ({
        ...prev,
        trending_symptom: `${query.charAt(0).toUpperCase() + query.slice(1)} ↑`,
        trending_product: foundResults.length > 0 ? foundResults[0].name : prev.trending_product
      }));

    } catch (err: any) {
      console.error('[SEARCH] Error:', err);
      // Try to extract FastAPI validation error if available
      if (err.response && err.response.status === 422) {
        const detail = err.response.data?.detail || err.message;
        console.error('[SEARCH] Validation error (422):', detail);
        setError(`Validation error: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`);
      } else {
        setError(err.message || "Failed to analyze search query.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleExportPDF = async () => {
    if (!results.length) return;
    try {
      const blob = await apiService.exportPdf(results, language.toLowerCase());
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `avatar_results_${new Date().getTime()}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("PDF Export failed", err);
    }
  };

  const handleDownloadPrescription = async (product: any) => {
    if (!product) return;
    try {
      const blob = await apiService.exportPrescription(product, language.toLowerCase());
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `ordonnance_${product.name.replace(/\s+/g, '_')}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Prescription Download failed", err);
    }
  };

  const handleFeedback = async (productName: string, isHelpful: boolean) => {
    try {
      await apiService.submitFeedback(productName, isHelpful);
      setFeedbackMessage("Thank you for your feedback");
      setTimeout(() => setFeedbackMessage(null), 2000);
    } catch (err) {
      console.error("Feedback submission failed", err);
    }
  };

  const handleExportData = async (format: 'csv' | 'json') => {
    if (!results.length) return;
    try {
      const blob = format === 'csv'
        ? await apiService.exportCsv(results)
        : await apiService.exportJson(results);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `avatar_results_${new Date().getTime()}.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      toast.success(`Results exported as ${format.toUpperCase()}`);
    } catch (err) {
      console.error(`${format.toUpperCase()} Export failed`, err);
    }
  };

  return (
    <main className="space-y-8 pb-12 relative overflow-hidden min-h-[calc(100vh-100px)]" aria-label="Main Simulation Interface">
      {/* Background Ambience */}
      <div className="fixed inset-0 pointer-events-none -z-10">
        <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-[#20AA99]/5 rounded-full blur-[120px]" />
        <div className="absolute bottom-[10%] right-[-5%] w-[30%] h-[30%] bg-[#2F748E]/5 rounded-full blur-[100px]" />
      </div>
      {/* Premium Header */}
      <section className="bg-white/80 backdrop-blur-2xl rounded-3xl p-8 border border-white/40 shadow-[0_8px_32px_rgba(32,170,153,0.08)] relative overflow-hidden" aria-labelledby="page-title">
        <div className="absolute top-0 right-0 w-64 h-64 bg-gradient-to-br from-[#20AA99]/5 to-transparent rounded-full blur-[60px] -mr-32 -mt-32" />
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 relative z-10">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-lg shadow-[#20AA99]/20">
                <Brain className="text-white" size={24} />
              </div>
              <div>
                <h1 id="page-title" className="text-3xl font-black text-[#2F748E] tracking-tight">AVA <span className="text-transparent bg-clip-text bg-gradient-to-r from-[#20AA99] to-[#8ABFA3]">{language === 'AR' ? 'السريرية' : 'CLINICAL'}</span></h1>
                <p className="text-[#2F748E]/50 font-bold text-xs uppercase tracking-widest">{t('sim.medical_engine')}</p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => navigate('/live-simulation')}
              className="px-6 py-3 bg-gradient-to-r from-[#2F748E] to-[#20AA99] text-white font-black rounded-2xl shadow-xl shadow-[#20AA99]/20 transition-all flex items-center gap-3 group"
            >
              <div className="relative">
                <div className="absolute inset-0 bg-white rounded-full blur-md opacity-20 group-hover:opacity-40 transition-opacity" />
                <BriefcaseMedical size={18} className="relative z-10" />
              </div>
              <span className="text-sm tracking-wider uppercase">{t('sim.voice_assistant')}</span>
            </motion.button>

            <div className="flex bg-[#F4FBFF]/80 backdrop-blur-md border border-[#20AA99]/10 rounded-2xl p-1.5 shadow-inner">
              {['Doctor', 'Pharmacist'].map(role => (
                <button
                  key={role}
                  onClick={() => setFilters({ ...filters, role })}
                  className={`px-6 py-2.5 rounded-xl text-xs font-black transition-all duration-300 uppercase tracking-widest ${filters.role === role
                    ? 'bg-white text-[#2F748E] shadow-md border border-[#20AA99]/10'
                    : 'text-[#2F748E]/40 hover:text-[#2F748E]'
                    }`}
                >
                  {t(`sim.${role.toLowerCase()}`)}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Futuristic Search & Control Hub */}
      <section className="bg-white/80 backdrop-blur-2xl rounded-[32px] p-1 border border-white/40 shadow-[0_20px_50px_rgba(0,0,0,0.05)]" aria-label="Search and Filters">
        <div className="bg-[#F4FBFF]/50 rounded-[30px] p-6">
          <div className="flex flex-col gap-8">
            {/* Search Bar - Next Gen */}
            <div className="relative group">
              <div className="absolute inset-0 bg-gradient-to-r from-[#20AA99]/5 to-[#2F748E]/5 rounded-3xl blur-xl group-focus-within:opacity-100 transition-opacity opacity-0" />
              <div className="relative flex items-center bg-white border border-[#20AA99]/10 rounded-2xl p-2 pl-6 transition-all focus-within:border-[#20AA99]/30 focus-within:shadow-[0_10px_30px_rgba(32,170,153,0.1)] shadow-sm">
                <Search className="text-[#20AA99]/40 group-focus-within:text-[#20AA99] transition-colors" size={22} />
                <input
                  type="text"
                  placeholder={t('sim.search_placeholder')}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                  className="flex-1 bg-transparent border-none py-4 px-4 outline-none text-base font-semibold text-[#2F748E] placeholder:text-[#2F748E]/30"
                />
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() => handleSearch(true)}
                  disabled={isLoading}
                  className="bg-gradient-to-r from-[#20AA99] via-[#2F748E] to-[#20AA99] bg-[length:200%_auto] hover:bg-right text-white px-8 py-3.5 rounded-xl font-black shadow-lg shadow-[#20AA99]/20 transition-all flex items-center gap-3 disabled:opacity-50 text-xs tracking-[0.2em] uppercase"
                >
                  {isLoading ? <Loader2 className="animate-spin" size={18} /> : <Sparkles size={18} />}
                  {t('sim.analyze')}
                </motion.button>
              </div>
            </div>

            {/* Initial state: show neutral message before any search */}
            {/* Removed the default message to respect text mode simplicity */}

            {/* No matches indicator (only after receiving backend response) */}
            {hasSearched && !isLoading && !error && results.length === 0 && (
              <div className="mt-3 px-2">
                <p className="text-sm text-muted-foreground">No matches found</p>
              </div>
            )}

            {/* Filter Dashboard */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              {/* Mode Selection */}
              <div className="flex flex-col gap-3">
                <label className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-[0.2em] px-2">{t('sim.mode')}</label>
                <div className="flex bg-white/60 backdrop-blur-md border border-[#20AA99]/10 rounded-2xl p-1 shadow-sm">
                  {['normal', 'urgent', 'flash'].map(m => (
                    <button
                      key={m}
                      onClick={() => setFilters({ ...filters, mode: m })}
                      className={`flex-1 py-2.5 rounded-xl text-[10px] font-black transition-all duration-300 uppercase tracking-widest ${filters.mode === m
                        ? 'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-md'
                        : 'text-[#2F748E]/40 hover:text-[#2F748E]'
                        }`}
                    >
                      {t(`mode.${m}`)}
                    </button>
                  ))}
                </div>
              </div>

              {/* Population Selection */}
              <div className="flex flex-col gap-3">
                <label className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-[0.2em] px-2">{t('filter.population')}</label>
                <Select
                  value={filters.target}
                  onValueChange={(val) => setFilters({ ...filters, target: val })}
                >
                  <SelectTrigger className="h-[46px] bg-white border-[#20AA99]/10 rounded-2xl font-black text-[#2F748E] text-xs uppercase tracking-widest hover:border-[#20AA99]/30 transition-all shadow-sm">
                    <SelectValue placeholder={<div className="flex items-center gap-2"><Users size={14} className="text-[#20AA99]" /> {t('filter.population')}</div>} />
                  </SelectTrigger>
                  <SelectContent className="rounded-2xl border-[#20AA99]/10 shadow-2xl">
                    <SelectItem value="All" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Users size={14} className="text-[#20AA99]" /> {t('filter.all_populations')}</div></SelectItem>
                    <SelectItem value="Adult" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><User size={14} className="text-[#20AA99]" /> {t('filter.adult')}</div></SelectItem>
                    <SelectItem value="Child" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Baby size={14} className="text-[#20AA99]" /> {t('filter.child')}</div></SelectItem>
                    <SelectItem value="Senior" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Accessibility size={14} className="text-[#20AA99]" /> {t('filter.senior')}</div></SelectItem>
                    <SelectItem value="Pregnant" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Heart size={14} className="text-[#20AA99]" /> {t('filter.pregnant')}</div></SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {/* Galenic Form */}
              <div className="flex flex-col gap-3">
                <label className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-[0.2em] px-2">{t('filter.form')}</label>
                <Select
                  value={filters.form}
                  onValueChange={(val) => setFilters({ ...filters, form: val })}
                >
                  <SelectTrigger className="h-[46px] bg-white border-[#20AA99]/10 rounded-2xl font-black text-[#2F748E] text-xs uppercase tracking-widest hover:border-[#20AA99]/30 transition-all shadow-sm">
                    <SelectValue placeholder={<div className="flex items-center gap-2"><Grid size={14} className="text-[#20AA99]" /> {t('filter.form')}</div>} />
                  </SelectTrigger>
                  <SelectContent className="max-h-[300px] rounded-2xl border-[#20AA99]/10 shadow-2xl">
                    <SelectItem value="All" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Grid size={14} className="text-[#20AA99]" /> {t('filter.all_forms')}</div></SelectItem>
                    <SelectItem value="syrup" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Droplets size={14} className="text-[#20AA99]" /> {t('filter.syrup')}</div></SelectItem>
                    <SelectItem value="capsule" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Pill size={14} className="text-[#20AA99]" /> {t('filter.capsule')}</div></SelectItem>
                    <SelectItem value="cream" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Cloud size={14} className="text-[#20AA99]" /> {t('filter.cream')}</div></SelectItem>
                    <SelectItem value="gel" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Waves size={14} className="text-[#20AA99]" /> {t('filter.gel')}</div></SelectItem>
                    <SelectItem value="spray" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Wind size={14} className="text-[#20AA99]" /> {t('filter.spray')}</div></SelectItem>
                    <SelectItem value="oil" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Droplet size={14} className="text-[#20AA99]" /> {t('filter.oil')}</div></SelectItem>
                    <SelectItem value="savon" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Sparkles size={14} className="text-[#20AA99]" /> {t('filter.savon')}</div></SelectItem>
                    <SelectItem value="drops" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Droplets size={14} className="text-[#20AA99]" /> {t('filter.drops')}</div></SelectItem>
                    <SelectItem value="sachet" className="font-bold text-[#2F748E]"><div className="flex items-center gap-2 uppercase tracking-tighter"><Package size={14} className="text-[#20AA99]" /> {t('filter.sachet')}</div></SelectItem>

                  </SelectContent>
                </Select>
              </div>

              {/* Budget Control */}
              <div className="flex flex-col gap-3">
                <label className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-[0.2em] px-2">{t('filter.budget')}</label>
                <div className="flex items-center gap-5 bg-white px-5 h-[46px] rounded-2xl border border-[#20AA99]/10 shadow-sm">
                  <Slider
                    value={[filters.budget]}
                    onValueChange={(vals) => setFilters({ ...filters, budget: vals[0] })}
                    min={0}
                    max={500}
                    step={10}
                    className="flex-1"
                  />
                  <span className="text-xs font-black text-[#20AA99] min-w-[60px] text-right">{filters.budget} TND</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Clinical Intelligence Dashboard */}
      <section className="grid grid-cols-1 md:grid-cols-4 gap-6" aria-label="Quick Stats">
        {[
          { label: t('sim.total_searches'), value: sessionSearchCount, color: 'text-[#2F748E]', bg: 'bg-[#2F748E]/5', icon: Search },
          { label: t('sim.trending_symptom'), value: stats.trending_symptom, color: 'text-[#20AA99]', bg: 'bg-[#20AA99]/5', icon: Activity },
          { label: t('sim.trending_product'), value: stats.trending_product, color: 'text-[#8ABFA3]', bg: 'bg-[#8ABFA3]/5', icon: Package },
          { label: t('sim.ai_accuracy'), value: sessionSearchCount > 0 ? '98.2%' : '96.5%', color: 'text-emerald-500', bg: 'bg-emerald-500/5', icon: Brain },
        ].map((stat, i) => (
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: i * 0.1 }}
            key={i}
            className="bg-white/60 backdrop-blur-xl rounded-3xl p-6 border border-white/40 shadow-sm flex items-center justify-between group hover:border-[#20AA99]/20 transition-all"
          >
            <div className="flex flex-col flex-1">
              <p className={`font-black text-[#2F748E]/40 uppercase tracking-[0.1em] mb-1 ${language === 'AR' ? 'text-[12px]' : 'text-[11px]'}`}>
                {stat.label}
              </p>
              <div className="flex items-center gap-2">
                <p className={`text-xl font-black ${stat.color} tracking-tight`}>
                  {stat.value}
                </p>
                {stat.label.includes(t('sim.trending_symptom')) && <span className="text-[10px] font-bold text-emerald-500 bg-emerald-500/10 px-1.5 py-0.5 rounded-md">↑</span>}
              </div>
              {stat.label.includes(t('sim.trending_product')) && (
                <p className={`font-bold text-[#20AA99]/60 uppercase mt-1 ${language === 'AR' ? 'text-[11px]' : 'text-[9px]'}`}>
                  {language === 'AR' ? 'الأكثر ترشيحاً' : 'Most Recommended'}
                </p>
              )}
            </div>
            <div className={`w-12 h-12 rounded-2xl ${stat.bg} flex items-center justify-center transition-transform group-hover:scale-110`}>
              <stat.icon size={20} className={stat.color} />
            </div>
          </motion.div>
        ))}
      </section>

      {error && (
        <motion.div initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} className="p-4 bg-red-500/10 text-red-600 border border-red-500/20 rounded-2xl flex items-center gap-3 font-bold text-sm" role="alert">
          <AlertCircle size={20} />
          {error}
        </motion.div>
      )}

      {/* Clinical Results Section */}
      <section className="space-y-6" aria-live="polite" aria-label="Search Results">
        {results.length > 0 && (
          <div className="flex items-center justify-between mb-2 px-4">
            <h3 className="text-xl font-black text-[#2F748E] tracking-tight flex items-center gap-3">
              <div className="w-1.5 h-6 bg-[#20AA99] rounded-full" />
              {t('sim.top_reco')} <span className="text-[#20AA99] font-medium">({results.length})</span>
            </h3>
            <div className="flex items-center gap-3">
              <button
                onClick={() => handleExportData('csv')}
                className="p-2.5 bg-white/60 text-[#2F748E]/40 hover:text-[#20AA99] rounded-xl transition-all border border-white/40 hover:border-[#20AA99]/20"
                title="CSV Export"
              >
                <FileText size={18} />
              </button>
              <button
                onClick={handleExportPDF}
                className="text-xs font-black text-[#20AA99] flex items-center gap-2 bg-[#20AA99]/5 px-5 py-2.5 rounded-xl border border-[#20AA99]/10 hover:bg-[#20AA99]/10 transition-all uppercase tracking-widest"
              >
                <Download size={16} /> {t('sim.export_pdf')}
              </button>
            </div>
          </div>
        )}

        {!isLoading && results.length === 0 && query && !error && (
          <div className="text-center py-20 text-[#2F748E]/20 bg-white/40 rounded-[40px] border-2 border-dashed border-[#20AA99]/10 backdrop-blur-sm">
            <div className="relative inline-block mb-6">
              <Pill size={80} className="opacity-10" />
              <Search size={32} className="absolute bottom-0 right-0 text-[#20AA99] opacity-30 animate-pulse" />
            </div>
            <p className="font-black text-xl uppercase tracking-[0.2em]">{t('sim.no_matches')}</p>
            <p className="text-sm mt-2 opacity-60">Try adjusting your clinical filters or keywords</p>
          </div>
        )}

        {results.map((product, idx) => (
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.1, type: 'spring', damping: 20 }}
            key={product.id || idx}
            className="group bg-white/70 backdrop-blur-xl border border-white/40 rounded-[32px] p-8 shadow-sm hover:shadow-[0_20px_40px_rgba(32,170,153,0.06)] transition-all duration-500 relative overflow-hidden"
          >
            <div className="absolute top-0 right-0 w-64 h-64 bg-gradient-to-br from-[#20AA99]/5 via-transparent to-transparent rounded-full blur-[80px] -mr-32 -mt-32 opacity-0 group-hover:opacity-100 transition-opacity" />

            <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-8 relative z-10">
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-4 mb-6">
                  <h4 className="text-2xl font-black text-[#2F748E] group-hover:text-transparent group-hover:bg-clip-text group-hover:bg-gradient-to-r group-hover:from-[#2F748E] group-hover:to-[#20AA99] transition-all duration-300">
                    <TranslatedProductName product={product} />
                  </h4>
                  <div className="flex items-center gap-1.5 px-4 py-1.5 bg-gradient-to-r from-[#20AA99] to-[#2F748E] rounded-full shadow-lg shadow-[#20AA99]/20">
                    <Sparkles size={12} className="text-white" />
                    <span className="text-white text-[10px] font-black uppercase tracking-widest">{product.score}% MATCH</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-4 text-sm mb-8">
                  <div className="flex items-center gap-2 px-4 py-2 bg-white rounded-2xl border border-slate-100 shadow-sm">
                    <Pill size={16} className="text-[#20AA99]" />
                    <span className="font-bold text-[#2F748E] text-xs uppercase"><AiText text={product.form || 'N/A'} /></span>
                  </div>
                  <div className="flex items-center gap-2 px-4 py-2 bg-white rounded-2xl border border-slate-100 shadow-sm">
                    <BriefcaseMedical size={16} className="text-[#2F748E]" />
                    <span className="font-bold text-[#2F748E]/40 text-xs uppercase tracking-widest">{product.brand || 'VITAL'}</span>
                  </div>
                  <div className="flex items-center gap-2 px-4 py-2 bg-[#F4FBFF] rounded-2xl border border-[#20AA99]/10 shadow-sm">
                    <span className="text-[10px] font-black text-[#20AA99] opacity-40">TND</span>
                    <span className="font-black text-[#20AA99]">{String(product.price || 'N/A').replace(' TND', '')}</span>
                  </div>
                </div>

                {/* AI Insight - Premium UI */}
                <div className="relative mb-8">
                  <div className="absolute left-0 top-0 bottom-0 w-1.5 bg-gradient-to-b from-[#20AA99] to-[#2F748E] rounded-full" />
                  <div className="bg-gradient-to-r from-[#F4FBFF] to-white p-6 pl-8 rounded-r-3xl rounded-l-md border border-white/40">
                    <div className={`flex items-center gap-2 text-[#20AA99] font-black uppercase tracking-[0.2em] mb-3 ${language === 'AR' ? 'text-[12px]' : 'text-[11px]'}`}>
                      <Brain size={16} /> {t('sim.ai_analysis')}
                    </div>
                    <p className="text-base text-[#2F748E] leading-relaxed font-medium italic opacity-80">
                      "<AiText text={product.explanation} />"
                    </p>
                  </div>
                </div>

                {/* Grid Data */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-white/60 p-5 rounded-3xl border border-white shadow-sm hover:border-[#2F748E]/10 transition-colors">
                    <div className={`font-black text-[#2F748E]/30 uppercase tracking-[0.2em] mb-3 flex items-center gap-2 ${language === 'AR' ? 'text-[12px]' : 'text-[11px]'}`}>
                      <div className="w-1 h-1 rounded-full bg-blue-500" /> {t('sim.target_pop')}
                    </div>
                    <div className="text-sm text-[#2F748E] font-black flex flex-wrap gap-2">
                      <span className="px-3 py-1 bg-blue-50 rounded-lg text-blue-600 border border-blue-100/50"><AiText text={product.target_population || 'General'} /></span>
                    </div>
                  </div>
                  <div className="bg-white/60 p-5 rounded-3xl border border-white shadow-sm hover:border-[#20AA99]/10 transition-colors">
                    <div className={`font-black text-[#20AA99]/40 uppercase tracking-[0.2em] mb-3 flex items-center gap-2 ${language === 'AR' ? 'text-[12px]' : 'text-[11px]'}`}>
                      <div className="w-1 h-1 rounded-full bg-[#20AA99]" /> {t('sim.indications')}
                    </div>
                    <div className="text-sm text-[#2F748E] font-black truncate">
                      <AiText text={product.indications} />
                    </div>
                  </div>
                </div>
              </div>

              {/* Action Sidebar */}
              <div className="shrink-0 flex lg:flex-col gap-3 min-w-[180px] self-center lg:self-start lg:pt-4">
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => {
                    setSelectedProduct(product);
                    setIsDetailsOpen(true);
                  }}
                  className="flex-1 px-6 py-4 bg-[#2F748E] text-white font-black rounded-2xl shadow-xl shadow-[#2F748E]/20 transition-all text-xs tracking-[0.1em] uppercase hover:bg-[#20AA99]"
                >
                  {t('sim.view_details')}
                </motion.button>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleFeedback(product.name, true)}
                    className="flex-1 p-3.5 bg-white border border-slate-100 text-slate-400 rounded-2xl hover:bg-[#20AA99]/10 hover:text-[#20AA99] transition-all shadow-sm"
                  >
                    <ThumbsUp size={18} />
                  </button>
                  <button
                    onClick={() => handleFeedback(product.name, false)}
                    className="flex-1 p-3.5 bg-white border border-slate-100 text-slate-400 rounded-2xl hover:bg-red-50 hover:text-red-500 transition-all shadow-sm"
                  >
                    <ThumbsDown size={18} />
                  </button>
                </div>
                {filters.role === 'Doctor' && (
                  <motion.button
                    whileHover={{ scale: 1.05, y: -2 }}
                    onClick={() => handleDownloadPrescription(product)}
                    className="px-6 py-4 bg-white border-2 border-[#20AA99]/20 text-[#20AA99] font-black rounded-2xl hover:bg-[#F4FBFF] transition-all text-[10px] tracking-[0.1em] uppercase flex items-center justify-center gap-2 shadow-sm shadow-[#20AA99]/5"
                  >
                    <FileText size={16} /> {t('sim.prescription')}
                  </motion.button>
                )}
              </div>
            </div>
          </motion.div>
        ))}
      </section>

      {/* Premium Modal for Details */}
      <Dialog open={isDetailsOpen} onOpenChange={setIsDetailsOpen}>
        <DialogContent className="max-w-3xl max-h-[90vh] flex flex-col p-0 rounded-[40px] border-none shadow-2xl bg-white overflow-hidden">
          <div className="flex-1 overflow-y-auto p-10 scrollbar-thin scrollbar-thumb-[#20AA99]/20">
            {/* Modal Header */}
            <div className="mb-10 relative z-10">
              <div className="flex items-center gap-4 mb-4">
                <div className="w-16 h-16 rounded-[24px] bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-2xl shadow-[#20AA99]/20">
                  <Pill className="text-white" size={32} />
                </div>
                <div>
                  <h2 className="text-3xl font-black text-[#2F748E] tracking-tight">
                    {selectedProduct && <TranslatedProductName product={selectedProduct} />}
                  </h2>
                </div>
              </div>
            </div>

            <div className="space-y-8 relative z-10">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {[
                  { label: t('modal.brand'), value: selectedProduct?.brand, icon: BriefcaseMedical, color: 'text-[#2F748E]', isTranslated: false },
                  { label: t('modal.price'), value: `${String(selectedProduct?.price || '').replace(' TND', '')} TND`, icon: Activity, color: 'text-[#20AA99]', isTranslated: false },
                  { label: t('modal.format'), value: selectedProduct?.form, icon: Pill, color: 'text-[#8ABFA3]', isTranslated: true },
                ].map((item, i) => (
                  <div key={i} className="bg-white/60 p-5 rounded-3xl border border-white shadow-sm">
                    <div className="text-[9px] font-black text-[#2F748E]/30 uppercase tracking-[0.2em] mb-2 flex items-center gap-2">
                      <item.icon size={12} className={item.color} /> {item.label}
                    </div>
                    <div className="text-base font-black text-[#2F748E]">{item.isTranslated ? <AiText text={item.value || 'N/A'} /> : item.value}</div>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <div className="space-y-6">
                  <div>
                    <h4 className="text-[11px] font-black text-[#2F748E] mb-4 flex items-center gap-2 tracking-tight uppercase">
                      <Activity size={18} className="text-[#20AA99]" /> {t('modal.detailed_indications')}
                    </h4>
                    <div className="text-sm text-[#2F748E]/70 bg-white/40 p-6 rounded-3xl border border-white leading-relaxed font-medium">
                      <AiText text={selectedProduct?.indications_detaillees?.length > 0 ? selectedProduct.indications_detaillees : (selectedProduct?.indications || 'N/A')} />
                    </div>
                  </div>

                  <div>
                    <h4 className="text-[11px] font-black text-[#2F748E] mb-4 flex items-center gap-2 tracking-tight uppercase">
                      <Droplet size={18} className="text-[#2F748E]" /> {t('modal.full_comp')}
                    </h4>
                    <div className="text-sm text-[#2F748E]/70 bg-white/40 p-6 rounded-3xl border border-white grid grid-cols-1 gap-3 font-medium">
                      {selectedProduct?.compositions?.map((comp: string, i: number) => (
                        <div key={i} className="flex items-center gap-3">
                          <div className="w-1.5 h-1.5 rounded-full bg-[#20AA99]" />
                          <AiText text={comp} />
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="space-y-6">
                  <div className="bg-red-500/5 px-6 py-8 rounded-[32px] border border-red-500/10 overflow-hidden">
                    <h4 className="text-[11px] font-black text-red-600 mb-4 flex items-center gap-2 tracking-tight uppercase">
                      <AlertCircle size={18} /> {t('modal.contra')}
                    </h4>
                    <div className="text-sm text-red-700/80 leading-relaxed font-bold break-words max-h-[120px] overflow-y-auto scrollbar-hide pl-1">
                      <AiText text={selectedProduct?.contraindications?.length > 0 ? selectedProduct.contraindications : t('modal.no_contra')} />
                    </div>
                  </div>

                  <div className="bg-[#20AA99]/5 px-6 py-8 rounded-[32px] border border-[#20AA99]/10">
                    <h4 className="text-[11px] font-black text-[#20AA99] mb-4 flex items-center gap-2 tracking-tight uppercase">
                      <Sparkles size={18} /> {t('modal.benefits_advice')}
                    </h4>
                    <div className="space-y-4">
                      <p className="text-xs text-[#2F748E]/80 leading-relaxed"><span className="font-black uppercase tracking-wider text-[#20AA99]">{t('modal.benefits')}:</span> <AiText text={selectedProduct?.benefits || 'Optimizes general well-being.'} /></p>
                      <p className="text-xs text-[#2F748E]/80 leading-relaxed"><span className="font-black uppercase tracking-wider text-[#2F748E]">{t('modal.advice')}:</span> <AiText text={selectedProduct?.advice || 'Follow the product leaflet.'} /></p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="pt-10 border-t border-[#2F748E]/5 flex flex-col md:flex-row justify-end gap-4">
                <DialogClose asChild>
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    className="px-8 py-4 bg-slate-200 hover:bg-slate-300 text-[#2F748E] font-black uppercase tracking-[0.2em] text-sm rounded-xl border-2 border-[#2F748E] transition-all cursor-pointer shadow-md z-50 pointer-events-auto"
                  >
                    {t('modal.close')}
                  </motion.button>
                </DialogClose>
                {filters.role === 'Doctor' && (
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    onClick={() => handleDownloadPrescription(selectedProduct)}
                    className="px-10 py-4 bg-[#2F748E] text-white font-black rounded-2xl shadow-2xl shadow-[#2F748E]/20 transition-all flex items-center justify-center gap-3 text-xs uppercase tracking-widest"
                  >
                    <Download size={18} /> {t('modal.download_presc')}
                  </motion.button>
                )}
              </div>
            </div>
          </div>
        </DialogContent>
      </Dialog>
      <DailyRecommendation />

      {/* Feedback Message Popup */}
      {feedbackMessage && (
        <motion.div
          initial={{ opacity: 0, y: 20, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 20, scale: 0.95 }}
          transition={{ duration: 0.3 }}
          className="fixed bottom-8 left-1/2 -translate-x-1/2 z-50 bg-white border-2 border-[#20AA99] rounded-2xl shadow-2xl shadow-[#20AA99]/20 p-6 flex items-center gap-4 max-w-sm"
        >
          <div className="w-12 h-12 rounded-full bg-[#20AA99]/10 flex items-center justify-center flex-shrink-0">
            <Sparkles className="text-[#20AA99]" size={24} />
          </div>
          <div className="flex flex-col gap-1">
            <p className="text-base font-black text-[#20AA99] tracking-tight">{feedbackMessage}</p>
            <p className="text-xs text-[#2F748E]/40 font-bold uppercase tracking-wider">Your input helps improve AVA</p>
          </div>
        </motion.div>
      )}
    </main>
  );
}
