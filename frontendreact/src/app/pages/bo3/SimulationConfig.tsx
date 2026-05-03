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
} from "../../components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "../../components/ui/select";
import { Slider } from "../../components/ui/slider";

export function SimulationConfig() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [selectedProduct, setSelectedProduct] = useState<any>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const { language, t } = useLanguage();
  const [filters, setFilters] = useState<SearchFilters>({
    role: 'Pharmacist',
    specialty: 'All',
    budget: 100,
    form: 'All',
    target: 'All',
    rating: 'All',
    mode: 'normal',
    language: language.toLowerCase()
  });

  // Sync with global language
  useEffect(() => {
    setFilters(prev => ({ ...prev, language: language.toLowerCase() }));
  }, [language]);

  const [stats, setStats] = useState({
    total_searches: 0,
    top_symptom: '-',
    top_population: '-',
  });

  const [results, setResults] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  // Fetch initial stats
  useEffect(() => {
    apiService.getStats()
      .then(data => {
        setStats({
          total_searches: data.total_searches || 0,
          top_symptom: data.top_symptom || '-',
          top_population: data.top_population || '-',
        });
      })
      .catch(err => console.error("Failed to load stats", err));
  }, []);

  // Auto-announce results (Standard TTS, no Screen Reader needed)
  useEffect(() => {
    if (results.length > 0 && !isLoading) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(`Analysis complete. Found ${results.length} clinical matches. Top recommendation is ${results[0].name}.`);
      utterance.lang = 'en-US';
      window.speechSynthesis.speak(utterance);
    } else if (results.length === 0 && query && !isLoading && !error) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance("No clinical matches found.");
      utterance.lang = 'en-US';
      window.speechSynthesis.speak(utterance);
    }
  }, [results, isLoading, query, error]);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setIsLoading(true);
    setError('');

    // Announce processing
    window.speechSynthesis.cancel();
    const processingUtterance = new SpeechSynthesisUtterance("Processing your search...");
    processingUtterance.rate = 1.1;
    window.speechSynthesis.speak(processingUtterance);

    try {
      const data = await apiService.searchProducts({ query, ...filters });
      setResults(data.results || []);
    } catch (err: any) {
      setError(err.message || "Failed to analyze search query.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleExportPDF = async () => {
    if (!results.length) return;
    try {
      const blob = await apiService.exportPdf(results);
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
      const blob = await apiService.exportPrescription(product);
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
      toast.success("Thank you for your feedback!", {
        duration: 2000,
        icon: isHelpful ? '👍' : '👎',
      });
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
    <main className="space-y-6" aria-label="Main Simulation Interface">
      {/* Header */}
      <section className="bg-white/80 backdrop-blur-xl rounded-2xl p-6 border border-[#20AA99]/10 shadow-lg" aria-labelledby="page-title">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h1 id="page-title" className="text-2xl font-semibold text-[#2F748E] mb-1">AVA <span className="text-[#20AA99]">Clinical</span></h1>
            <p className="text-[#20AA99] font-medium text-sm">{t('sim.medical_engine')}</p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/live-simulation')}
              className="px-4 py-2 bg-gradient-to-r from-[#20AA99]/10 to-[#2F748E]/10 border border-[#20AA99]/20 text-[#2F748E] font-medium rounded-xl hover:bg-[#F4FBFF] transition-all flex items-center gap-2"
            >
              <Brain size={16} className="text-[#20AA99]" />
              <span className="text-sm">{t('sim.voice_assistant')}</span>
            </button>

            <div className="flex bg-[#F4FBFF] border border-[#20AA99]/10 rounded-xl p-1">
              {['Doctor', 'Pharmacist'].map(role => (
                <button
                  key={role}
                  onClick={() => setFilters({ ...filters, role })}
                  className={`px-4 py-2 rounded-lg text-xs font-bold transition-all ${filters.role === role
                    ? 'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-md'
                    : 'text-[#2F748E]/60 hover:text-[#2F748E]'
                    }`}
                >
                  {t(`sim.${role.toLowerCase()}`)}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Search & Global Controls */}
      <section className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-[#20AA99]/10 shadow-lg" aria-label="Search and Filters">
        <div className="flex flex-col gap-5">
          {/* Search Bar */}
          <div className="relative group">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-[#20AA99]/50 group-focus-within:text-[#20AA99] transition-colors" size={20} />
            <input
              type="text"
              placeholder={t('sim.search_placeholder')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              className="w-full bg-[#F4FBFF] border border-[#20AA99]/20 rounded-xl py-4 pl-12 pr-32 outline-none focus:ring-2 focus:ring-[#20AA99]/20 transition-all text-sm font-medium text-[#2F748E]"
            />
            <button
              onClick={handleSearch}
              disabled={isLoading}
              className="absolute right-2 top-1/2 -translate-y-1/2 bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white px-6 py-2.5 rounded-lg font-bold shadow-md hover:shadow-lg transition-all flex items-center gap-2 disabled:opacity-50 text-xs tracking-wider"
            >
              {isLoading ? <Loader2 className="animate-spin" size={16} /> : <Brain size={16} />}
              {t('sim.analyze')}
            </button>
          </div>

          {/* Smooth Side-by-Side Filter Bar */}
          <div className="flex flex-wrap items-center gap-4 pt-4 border-t border-[#20AA99]/10">
            {/* Mode Toggle (Segmented) */}
            <div className="flex bg-[#F4FBFF] border border-[#20AA99]/10 rounded-xl p-1 shrink-0">
              {['normal', 'urgent', 'flash'].map(m => (
                <button
                  key={m}
                  onClick={() => setFilters({ ...filters, mode: m })}
                  className={`px-3 py-1.5 rounded-lg text-[10px] font-black transition-all ${filters.mode === m
                    ? 'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-sm'
                    : 'text-[#2F748E]/50 hover:text-[#2F748E]'
                    }`}
                >
                  {t(`mode.${m}`).toUpperCase()}
                </button>
              ))}
            </div>

            {/* Language Selection - REMOVED since it's now global */}

            {/* Target Selection */}
            <div className="shrink-0 w-44">
              <Select
                value={filters.target}
                onValueChange={(val) => setFilters({ ...filters, target: val })}
              >
                <SelectTrigger className="h-10 bg-[#F4FBFF] border-[#20AA99]/10 rounded-xl font-bold text-[#2F748E]">
                  <SelectValue placeholder={<div className="flex items-center gap-2"><Users size={14} className="text-[#20AA99]" /> {t('filter.population')}</div>} />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="All"><Users size={14} className="mr-2 text-[#20AA99]" /> {t('filter.all_populations')}</SelectItem>
                  <SelectItem value="Adult"><User size={14} className="mr-2 text-[#20AA99]" /> {t('filter.adult')}</SelectItem>
                  <SelectItem value="Child"><Baby size={14} className="mr-2 text-[#20AA99]" /> {t('filter.child')}</SelectItem>
                  <SelectItem value="Senior"><Accessibility size={14} className="mr-2 text-[#20AA99]" /> {t('filter.senior')}</SelectItem>
                  <SelectItem value="Pregnant"><Heart size={14} className="mr-2 text-[#20AA99]" /> {t('filter.pregnant')}</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Form Selection */}
            <div className="shrink-0 w-44">
              <Select
                value={filters.form}
                onValueChange={(val) => setFilters({ ...filters, form: val })}
              >
                <SelectTrigger className="h-10 bg-[#F4FBFF] border-[#20AA99]/10 rounded-xl font-bold text-[#2F748E]">
                  <SelectValue placeholder={<div className="flex items-center gap-2"><Grid size={14} className="text-[#20AA99]" /> {t('filter.form')}</div>} />
                </SelectTrigger>
                <SelectContent className="max-h-[300px]">
                  <SelectItem value="All"><Grid size={14} className="mr-2 text-[#20AA99]" /> {t('filter.all_forms')}</SelectItem>
                  <SelectItem value="syrup"><Droplets size={14} className="mr-2 text-[#20AA99]" /> {t('filter.syrup')}</SelectItem>
                  <SelectItem value="capsule"><Pill size={14} className="mr-2 text-[#20AA99]" /> {t('filter.capsule')}</SelectItem>
                  <SelectItem value="cream"><Wind size={14} className="mr-2 text-[#20AA99]" /> {t('filter.cream')}</SelectItem>
                  <SelectItem value="gel"><Waves size={14} className="mr-2 text-[#20AA99]" /> {t('filter.gel')}</SelectItem>
                  <SelectItem value="spray"><Cloud size={14} className="mr-2 text-[#20AA99]" /> {t('filter.spray')}</SelectItem>
                  <SelectItem value="oil"><Droplet size={14} className="mr-2 text-[#20AA99]" /> {t('filter.oil')}</SelectItem>
                  <SelectItem value="savon"><Sparkles size={14} className="mr-2 text-[#20AA99]" /> {t('filter.savon')}</SelectItem>
                  <SelectItem value="drops"><Droplets size={14} className="mr-2 text-[#20AA99]" /> {t('filter.drops')}</SelectItem>
                  <SelectItem value="sachet"><Package size={14} className="mr-2 text-[#20AA99]" /> {t('filter.sachet')}</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Budget Slider (Premium) */}
            <div className="flex items-center gap-4 bg-[#F4FBFF] px-5 py-2 rounded-xl border border-[#20AA99]/10 min-w-[220px]">
              <label className="text-[10px] font-black text-[#2F748E]/40 uppercase tracking-widest shrink-0">{t('filter.budget')}</label>
              <Slider
                value={[filters.budget]}
                onValueChange={(vals) => setFilters({ ...filters, budget: vals[0] })}
                min={0}
                max={500}
                step={10}
                className="w-24"
              />
              <span className="text-[10px] font-bold text-[#20AA99] min-w-[50px] text-right">{filters.budget} TND</span>
            </div>

            {/* Specialty (If Doctor) */}
            {filters.role === 'Doctor' && (
              <div className="shrink-0 w-44">
                <Select
                  value={filters.specialty}
                  onValueChange={(val) => setFilters({ ...filters, specialty: val })}
                >
                  <SelectTrigger className="h-10 bg-[#F4FBFF] border-[#20AA99]/10 rounded-xl font-bold text-[#2F748E]">
                    <SelectValue placeholder={<div className="flex items-center gap-2"><Stethoscope size={14} className="text-[#20AA99]" /> {t('filter.specialty')}</div>} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="All"><Stethoscope size={14} className="mr-2 text-[#20AA99]" /> {t('filter.all_specialties')}</SelectItem>
                    <SelectItem value="Cardiology"><Activity size={14} className="mr-2 text-[#20AA99]" /> {t('filter.cardiology')}</SelectItem>
                    <SelectItem value="Dermatology"><Wind size={14} className="mr-2 text-[#20AA99]" /> {t('filter.dermatology')}</SelectItem>
                    <SelectItem value="Pediatrics"><Baby size={14} className="mr-2 text-[#20AA99]" /> {t('filter.pediatrics')}</SelectItem>
                    <SelectItem value="General Practice"><Activity size={14} className="mr-2 text-[#20AA99]" /> {t('filter.general_practice')}</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            )}

            {/* Action Buttons */}
            <div className="ml-auto flex items-center gap-2">
              <button
                onClick={() => handleExportData('csv')}
                disabled={!results.length}
                className="p-2 hover:bg-[#20AA99]/10 text-[#2F748E] rounded-lg transition-all border border-[#20AA99]/10 disabled:opacity-20"
                title="CSV Export"
              >
                <FileText size={18} />
              </button>
              <button
                onClick={() => handleExportData('json')}
                disabled={!results.length}
                className="p-2 hover:bg-[#20AA99]/10 text-[#2F748E] rounded-lg transition-all border border-[#20AA99]/10 disabled:opacity-20"
                title="JSON Export"
              >
                <FileJson size={18} />
              </button>
            </div>
          </div>
        </div>
      </section>



      {/* Results Section */}
      <section className="grid grid-cols-1 md:grid-cols-4 gap-6" aria-label="Quick Stats">
        {/* Quick Stats Summary */}
        <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-[#20AA99]/10 shadow-lg flex flex-col justify-center text-center">
          <p className="text-[10px] font-black text-[#2F748E]/60 uppercase tracking-widest mb-1">{t('sim.total_searches')}</p>
          <p className="text-3xl font-bold text-[#2F748E]">{stats.total_searches}</p>
        </div>
        <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-[#20AA99]/10 shadow-lg flex flex-col justify-center text-center">
          <p className="text-[10px] font-black text-[#2F748E]/60 uppercase tracking-widest mb-1">{t('sim.top_symptom')}</p>
          <p className="text-xl font-bold text-[#20AA99] capitalize">{stats.top_symptom}</p>
        </div>
        <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-[#20AA99]/10 shadow-lg flex flex-col justify-center text-center">
          <p className="text-[10px] font-black text-[#2F748E]/60 uppercase tracking-widest mb-1">{t('sim.top_population')}</p>
          <p className="text-xl font-bold text-[#20AA99] capitalize">{stats.top_population}</p>
        </div>
        <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-[#20AA99]/10 shadow-lg flex flex-col justify-center text-center">
          <p className="text-[10px] font-black text-[#2F748E]/60 uppercase tracking-widest mb-1">{t('sim.ai_accuracy')}</p>
          <p className="text-2xl font-bold text-[#8ABFA3]">96.5%</p>
        </div>
      </section>

      {error && (
        <div className="mb-6 p-4 bg-red-50 text-red-700 border border-red-200 rounded-xl flex items-center gap-2" role="alert">
          <AlertCircle size={18} />
          {error}
        </div>
      )}

      {/* Results */}
      <section className="space-y-4" aria-live="polite" aria-label="Search Results">
        {results.length > 0 && (
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-lg font-semibold text-[#2F748E]">{t('sim.top_reco')} ({results.length})</h3>
            <button
              onClick={handleExportPDF}
              className="text-xs font-bold text-[#20AA99] flex items-center gap-1.5 bg-[#20AA99]/10 px-3 py-1.5 rounded-lg border border-[#20AA99]/20 hover:bg-[#20AA99]/20 transition-all"
            >
              <Download size={14} /> {t('sim.export_pdf')}
            </button>
          </div>
        )}

        {!isLoading && results.length === 0 && query && !error && (
          <div className="text-center py-12 text-[#2F748E]/40 bg-white/50 rounded-2xl border border-dashed border-[#20AA99]/20">
            <Pill size={48} className="mx-auto mb-4 opacity-10" />
            <p className="font-medium">{t('sim.no_matches')}</p>
          </div>
        )}

        {results.map((product, idx) => (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.1 }}
            key={product.id || idx}
            className="group relative overflow-hidden bg-white border border-[#20AA99]/10 rounded-2xl p-6 shadow-sm hover:shadow-md transition-all mb-4"
          >
            <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6">
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-3 mb-3">
                  <h4 className="text-xl font-bold text-[#2F748E]">{product.name}</h4>
                  <div className="flex items-center shadow-sm">
                    <span className={`px-3 py-1 text-white text-[11px] font-black rounded-full uppercase tracking-widest shadow-sm ${product.score >= 90 ? 'bg-[#20AA99]' :
                        product.score >= 70 ? 'bg-[#F59E0B]' :
                          'bg-[#EF4444]'
                      }`}>
                      {product.score}%
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 text-sm mb-5">
                  <span className="flex items-center gap-1.5 px-3 py-1 bg-[#F4FBFF] text-[#2F748E] rounded-full border border-[#20AA99]/10 text-xs font-bold">
                    <Pill size={14} className="text-[#20AA99]" /> {product.form || 'N/A'}
                  </span>
                  <span className="px-3 py-1 bg-white text-[#2F748E]/40 rounded-full border border-slate-100 text-xs font-medium uppercase tracking-wider">
                    {product.brand || 'VITAL'}
                  </span>
                  <div className="flex items-center gap-1.5 px-3 py-1 bg-[#20AA99]/5 text-[#20AA99] rounded-full border border-[#20AA99]/10 text-xs font-black">
                    <span className="text-[10px] opacity-60 uppercase">TND</span> {product.price || 'N/A'}
                  </div>
                </div>

                {/* AI Reasoning Box */}
                <div className="bg-[#F4FBFF] border-l-4 border-[#20AA99] p-4 rounded-r-xl mb-5">
                  <div className="flex items-center gap-2 text-[#20AA99] font-black text-[10px] uppercase tracking-widest mb-1.5">
                    <Brain size={14} /> {t('sim.ai_analysis')}
                  </div>
                  <p className="text-sm text-[#2F748E] leading-relaxed italic opacity-80">
                    "{product.explanation}"
                  </p>
                </div>

                {/* Essential Clinical Data */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                    <div className="text-[9px] font-black text-slate-400 uppercase tracking-widest mb-1 flex items-center gap-1">
                      <Users size={12} className="text-indigo-500" /> {t('sim.target_pop')}
                    </div>
                    <div className="text-xs text-[#2F748E] font-bold">
                      {Array.isArray(product.target_population) ? product.target_population.join(', ') : product.target_population || 'General'}
                    </div>
                  </div>
                  <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                    <div className="text-[9px] font-black text-slate-400 uppercase tracking-widest mb-1 flex items-center gap-1">
                      <Activity size={12} className="text-emerald-500" /> {t('sim.indications')}
                    </div>
                    <div className="text-xs text-[#2F748E] font-bold truncate">
                      {Array.isArray(product.indications) ? product.indications.join(', ') : product.indications}
                    </div>
                  </div>
                </div>
              </div>

              <div className="shrink-0 flex md:flex-col gap-2 min-w-[160px] self-center">
                <button
                  onClick={() => {
                    setSelectedProduct(product);
                    setIsDetailsOpen(true);
                  }}
                  className="flex-1 px-4 py-2.5 bg-[#20AA99] text-white font-bold rounded-xl shadow-md hover:bg-[#2F748E] transition-all text-xs tracking-wider uppercase"
                >
                  {t('sim.view_details')}
                </button>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleFeedback(product.name, true)}
                    className="flex-1 p-2.5 bg-white border border-slate-200 text-slate-400 rounded-xl hover:bg-[#20AA99]/10 hover:text-[#20AA99] transition-all"
                  >
                    <ThumbsUp size={16} />
                  </button>
                  <button
                    onClick={() => handleFeedback(product.name, false)}
                    className="flex-1 p-2.5 bg-white border border-slate-200 text-slate-400 rounded-xl hover:bg-red-50 hover:text-red-500 transition-all"
                  >
                    <ThumbsDown size={16} />
                  </button>
                </div>
                {filters.role === 'Doctor' && (
                  <button
                    onClick={() => handleDownloadPrescription(product)}
                    className="px-4 py-2 bg-white border border-[#20AA99]/20 text-[#2F748E] font-bold rounded-xl hover:bg-[#F4FBFF] transition-all text-[10px] tracking-wider uppercase flex items-center justify-center gap-2"
                  >
                    <FileText size={14} className="text-[#20AA99]" /> {t('sim.prescription')}
                  </button>
                )}
              </div>
            </div>
          </motion.div>
        ))}
      </section>

      {/* DETAILS MODAL */}
      <Dialog open={isDetailsOpen} onOpenChange={setIsDetailsOpen}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-slate-900 flex items-center gap-3">
              <Pill className="text-blue-600" />
              {selectedProduct?.name}
            </DialogTitle>
          </DialogHeader>

          <div className="space-y-6 py-4">
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">{t('modal.brand')}</div>
                <div className="text-sm font-semibold text-slate-800">{selectedProduct?.brand}</div>
              </div>
              <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">{t('modal.price')}</div>
                <div className="text-sm font-semibold text-blue-600">{selectedProduct?.price}</div>
              </div>
              <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">{t('modal.format')}</div>
                <div className="text-sm font-semibold text-slate-800">{selectedProduct?.form}</div>
              </div>
            </div>

            <div>
              <h4 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-2">
                <Activity size={16} className="text-blue-500" /> {t('modal.detailed_indications')}
              </h4>
              <div className="text-sm text-slate-600 bg-slate-50/50 p-4 rounded-xl border border-slate-100 leading-relaxed">
                {selectedProduct?.indications_detaillees?.length > 0
                  ? selectedProduct.indications_detaillees.join(', ')
                  : selectedProduct?.indications?.join(', ') || 'N/A'}
              </div>
            </div>

            <div>
              <h4 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-2">
                <BriefcaseMedical size={16} className="text-emerald-500" /> {t('modal.full_comp')}
              </h4>
              <div className="text-sm text-slate-600 bg-emerald-50/20 p-4 rounded-xl border border-emerald-100/30 grid grid-cols-1 md:grid-cols-2 gap-2">
                {selectedProduct?.compositions?.map((comp: string, i: number) => (
                  <div key={i} className="flex items-center gap-2">• {comp}</div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <h4 className="text-sm font-bold text-red-600 mb-2 flex items-center gap-2">
                  <AlertCircle size={16} /> {t('modal.contra')}
                </h4>
                <div className="text-xs text-red-700 bg-red-50/50 p-4 rounded-xl border border-red-100/50 leading-relaxed">
                  {selectedProduct?.contraindications?.length > 0
                    ? selectedProduct.contraindications.join(', ')
                    : t('modal.no_contra')}
                </div>
              </div>
              <div>
                <h4 className="text-sm font-bold text-indigo-600 mb-2 flex items-center gap-2">
                  <Sparkles size={16} /> {t('modal.benefits_advice')}
                </h4>
                <div className="text-xs text-indigo-800 bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 leading-relaxed">
                  <p className="mb-2"><span className="font-bold">{t('modal.benefits')}</span> {selectedProduct?.benefits?.join(', ') || 'Optimizes general well-being.'}</p>
                  <p><span className="font-bold">{t('modal.advice')}</span> {selectedProduct?.advice || 'Follow the product leaflet.'}</p>
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex justify-end gap-3">
              <button
                onClick={() => setIsDetailsOpen(false)}
                className="px-6 py-2 text-slate-600 font-medium hover:bg-slate-100 rounded-xl transition-colors"
              >
                {t('modal.close')}
              </button>
              {filters.role === 'Doctor' && (
                <button
                  onClick={() => handleDownloadPrescription(selectedProduct)}
                  className="px-6 py-2 bg-blue-600 text-white font-medium hover:bg-blue-700 rounded-xl shadow-lg shadow-blue-600/20 transition-all flex items-center gap-2"
                >
                  <Download size={18} /> {t('modal.download_presc')}
                </button>
              )}
            </div>
          </div>
        </DialogContent>
      </Dialog>
      <DailyRecommendation />
    </main>
  );
}

