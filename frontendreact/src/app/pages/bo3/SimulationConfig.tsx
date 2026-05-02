import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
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
  Loader2
} from 'lucide-react';
import { apiService, SearchFilters } from '../../services/api';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "../../components/ui/dialog";

export function SimulationConfig() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [selectedProduct, setSelectedProduct] = useState<any>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const [filters, setFilters] = useState<SearchFilters>({
    role: 'Pharmacist',
    specialty: 'All',
    budget: 100,
    form: 'All',
    target: 'All',
    rating: 'All'
  });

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

  const handleSearch = async () => {
    if (!query.trim()) return;
    setIsLoading(true);
    setError('');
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

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col md:flex-row">
      {/* Sidebar Filters */}
      <div className="w-full md:w-72 bg-white border-r border-slate-200 p-6 flex flex-col h-screen sticky top-0 overflow-y-auto shadow-[10px_0_30px_rgba(0,0,0,0.02)] z-10">
        <div className="mb-8">
          <h2 className="text-xl font-bold text-slate-800">Filters</h2>
          <p className="text-sm text-slate-500">Customize recommendation engine</p>
        </div>

        <div className="space-y-6 flex-1">
          {/* Role */}
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Your Role</label>
            <div className="grid grid-cols-2 gap-2">
              {['Doctor', 'Pharmacist'].map(role => (
                <button
                  key={role}
                  onClick={() => setFilters({ ...filters, role })}
                  className={`py-2 px-3 rounded-lg text-sm font-medium flex items-center justify-center gap-2 transition-all ${filters.role === role
                      ? 'bg-blue-600 text-white shadow-md'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                >
                  {role === 'Doctor' ? <Stethoscope size={14} /> : <BriefcaseMedical size={14} />}
                  {role}
                </button>
              ))}
            </div>
          </div>

          {/* Specialty (only for Doctor) */}
          {filters.role === 'Doctor' && (
            <div>
              <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Specialty</label>
              <select
                value={filters.specialty}
                onChange={(e) => setFilters({ ...filters, specialty: e.target.value })}
                className="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-all"
              >
                <option>All</option>
                <option>Cardiology</option>
                <option>Dermatology</option>
                <option>Pediatrics</option>
                <option>General Practice</option>
              </select>
            </div>
          )}

          {/* Budget */}
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
              Max Budget: {filters.budget} TND
            </label>
            <input
              type="range"
              min="0"
              max="500"
              step="10"
              value={filters.budget}
              onChange={(e) => setFilters({ ...filters, budget: parseInt(e.target.value) })}
              className="w-full accent-blue-600"
            />
          </div>

          {/* Form */}
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Form</label>
            <select
              value={filters.form}
              onChange={(e) => setFilters({ ...filters, form: e.target.value })}
              className="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-blue-500 transition-all"
            >
              <option>All</option>
              <option>capsule</option>
              <option>syrup</option>
              <option>cream</option>
              <option>gel</option>
                
            </select>
          </div>

          {/* Target */}
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Target Population</label>
            <select
              value={filters.target}
              onChange={(e) => setFilters({ ...filters, target: e.target.value })}
              className="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-blue-500 transition-all"
            >
              <option>All</option>
              <option>Adult</option>
              <option>Child</option>
              <option>Senior</option>
              <option>Pregnant</option>
            </select>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 p-8 overflow-y-auto">
        <header className="mb-8 flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Recommendation Engine</h1>
            <p className="text-slate-500 mt-1">AI-powered medical product search</p>
          </div>

          <button
            onClick={() => navigate('/live-simulation')}
            className="px-5 py-2.5 bg-gradient-to-r from-teal-500 to-emerald-500 text-white font-medium rounded-xl shadow-lg shadow-teal-500/25 hover:shadow-xl hover:-translate-y-0.5 transition-all flex items-center gap-2"
          >
            <Brain size={18} />
            Switch to Voice Assistant
          </button>
        </header>

        {/* KPIs */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition-all">
            <div className="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-br from-blue-600 to-teal-400">{stats.total_searches}</div>
            <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mt-2">Searches</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition-all">
            <div className="text-3xl font-extrabold text-slate-800 capitalize">{stats.top_symptom}</div>
            <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mt-2">Top Symptom</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition-all">
            <div className="text-3xl font-extrabold text-slate-800 capitalize">{stats.top_population}</div>
            <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mt-2">Top Population</div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:shadow-md transition-all">
            <div className="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-br from-emerald-500 to-teal-400">96.5%</div>
            <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mt-2">AI Accuracy</div>
          </div>
        </div>

        {/* Search Bar */}
        <div className="mb-8 relative">
          <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
            <Search className="text-slate-400" size={20} />
          </div>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            placeholder="Describe symptoms, products, or conditions (e.g., 'fatigue and iron deficiency')"
            className="w-full pl-12 pr-32 py-4 bg-white border border-slate-200 text-slate-800 rounded-2xl shadow-sm focus:ring-4 focus:ring-blue-500/10 focus:border-blue-500 outline-none transition-all text-lg"
          />
          <button
            onClick={handleSearch}
            disabled={isLoading || !query.trim()}
            className="absolute inset-y-2 right-2 px-6 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white font-medium rounded-xl transition-colors flex items-center gap-2"
          >
            {isLoading ? <Loader2 className="animate-spin" size={18} /> : 'Analyze'}
          </button>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-50 text-red-700 border border-red-200 rounded-xl flex items-center gap-2">
            <AlertCircle size={18} />
            {error}
          </div>
        )}

        {/* Results */}
        <div className="space-y-4">
          {results.length > 0 && (
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-slate-800">Top Recommendations ({results.length})</h3>
              <button
                onClick={handleExportPDF}
                className="text-sm font-medium text-blue-600 hover:text-blue-700 flex items-center gap-1.5 bg-blue-50 px-3 py-1.5 rounded-lg transition-colors"
              >
                <Download size={14} /> Export PDF
              </button>
            </div>
          )}

          {!isLoading && results.length === 0 && query && !error && (
            <div className="text-center py-12 text-slate-500">
              <Pill size={48} className="mx-auto mb-4 opacity-20" />
              <p>No products found matching your criteria.</p>
            </div>
          )}

          {results.map((product, idx) => (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.1 }}
              key={product.id || idx}
              className="bg-white border-l-4 border-blue-600 border-y border-r border-slate-200 rounded-xl p-5 shadow-sm hover:shadow-md transition-all relative group"
            >
              <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2">
                    <h4 className="text-xl font-bold text-slate-900">{product.name}</h4>
                    <span className="px-2.5 py-1 bg-emerald-100 text-emerald-700 text-xs font-bold rounded-full border border-emerald-200">
                      Score: {product.score}%
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-sm text-slate-600 mb-4">
                    <span className="flex items-center gap-1 capitalize"><Pill size={14} /> {product.form || 'N/A'}</span>
                    <span className="text-slate-300">•</span>
                    <span className="font-medium text-slate-700 capitalize">{product.brand || 'VITAL'}</span>
                    <span className="text-slate-300">•</span>
                    <span className="font-semibold text-blue-700">{product.price || 'N/A'}</span>
                  </div>

                  {/* ROLE-SPECIFIC DISPLAY */}
                  {filters.role === 'Pharmacist' ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
                      <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                        <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">👤 For Whom?</div>
                        <div className="text-sm text-slate-800 font-medium">
                          {Array.isArray(product.target_population) ? product.target_population.join(', ') : product.target_population || 'General'}
                        </div>
                      </div>
                      <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                        <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">🩺 For What?</div>
                        <div className="text-sm text-slate-800 font-medium">
                          {Array.isArray(product.indications) ? product.indications.join(', ') : product.indications}
                        </div>
                      </div>
                      <div className="bg-blue-50/30 p-3 rounded-lg border border-blue-100/50">
                        <div className="text-[10px] font-bold text-blue-400 uppercase mb-1">✨ Benefits</div>
                        <div className="text-sm text-blue-900">
                          {Array.isArray(product.benefits) ? product.benefits.join(', ') : product.benefits || 'Améliore le bien-être'}
                        </div>
                      </div>
                      <div className="bg-emerald-50/30 p-3 rounded-lg border border-emerald-100/50">
                        <div className="text-[10px] font-bold text-emerald-500 uppercase mb-1">💡 How to Take?</div>
                        <div className="text-sm text-emerald-900">
                          {product.advice || 'Voir notice'}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3 mb-4">
                      <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                        <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">🩺 Clinical Indications</div>
                        <div className="text-sm text-slate-800">
                          {Array.isArray(product.indications) ? product.indications.join(', ') : product.indications}
                        </div>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div className="bg-blue-50/30 p-3 rounded-lg border border-blue-100/50">
                          <div className="text-[10px] font-bold text-blue-500 uppercase mb-1">🧪 Composition</div>
                          <div className="text-xs text-blue-900 leading-relaxed">
                            {Array.isArray(product.compositions) ? product.compositions.slice(0, 5).join(', ') : product.compositions}
                          </div>
                        </div>
                        <div className="bg-red-50/30 p-3 rounded-lg border border-red-100/50">
                          <div className="text-[10px] font-bold text-red-500 uppercase mb-1">⚠️ Contraindications</div>
                          <div className="text-xs text-red-900 font-medium">
                            {Array.isArray(product.contraindications) ? product.contraindications.join(', ') : product.contraindications || 'Aucune connue'}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {product.explanation && (
                    <div className="flex items-start gap-2 text-xs text-slate-500 italic mt-2 opacity-75">
                      <Brain size={14} className="shrink-0 mt-0.5" />
                      <p>AI Logic: {product.explanation}</p>
                    </div>
                  )}
                </div>

                <div className="shrink-0 flex md:flex-col gap-2">
                  <button 
                    onClick={() => {
                      setSelectedProduct(product);
                      setIsDetailsOpen(true);
                    }}
                    className="flex-1 md:flex-none px-4 py-2 bg-slate-900 text-white hover:bg-slate-800 font-medium rounded-lg transition-colors text-sm text-center"
                  >
                    View Details
                  </button>
                  {filters.role === 'Doctor' && (
                    <button 
                      onClick={() => handleDownloadPrescription(product)}
                      className="flex-1 md:flex-none px-4 py-2 bg-blue-100 text-blue-700 hover:bg-blue-200 font-medium rounded-lg transition-colors text-sm text-center flex items-center justify-center gap-2"
                    >
                      <Download size={14} /> Download Ordonnance
                    </button>
                  )}
                </div>
              </div>
            </motion.div>
          ))}
        </div>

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
                  <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">Brand</div>
                  <div className="text-sm font-semibold text-slate-800">{selectedProduct?.brand}</div>
                </div>
                <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                  <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">Price</div>
                  <div className="text-sm font-semibold text-blue-600">{selectedProduct?.price}</div>
                </div>
                <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                  <div className="text-[10px] font-bold text-slate-400 uppercase mb-1">Format</div>
                  <div className="text-sm font-semibold text-slate-800">{selectedProduct?.form}</div>
                </div>
              </div>

              <div>
                <h4 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-2">
                  <Activity size={16} className="text-blue-500" /> Indications Détaillées
                </h4>
                <div className="text-sm text-slate-600 bg-slate-50/50 p-4 rounded-xl border border-slate-100 leading-relaxed">
                  {selectedProduct?.indications_detaillees?.length > 0 
                    ? selectedProduct.indications_detaillees.join(', ')
                    : selectedProduct?.indications?.join(', ') || 'N/A'}
                </div>
              </div>

              <div>
                <h4 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-2">
                  <BriefcaseMedical size={16} className="text-emerald-500" /> Composition Complète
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
                    <AlertCircle size={16} /> Contre-indications
                  </h4>
                  <div className="text-xs text-red-700 bg-red-50/50 p-4 rounded-xl border border-red-100/50">
                    {selectedProduct?.contraindications?.length > 0 
                      ? selectedProduct.contraindications.join(', ')
                      : 'Aucune contre-indication majeure connue.'}
                  </div>
                </div>
                <div>
                  <h4 className="text-sm font-bold text-blue-600 mb-2 flex items-center gap-2">
                    <Activity size={16} /> Posologie
                  </h4>
                  <div className="text-xs text-blue-800 bg-blue-50/50 p-4 rounded-xl border border-blue-100/50">
                    {selectedProduct?.posology?.length > 0 
                      ? selectedProduct.posology.join(' | ')
                      : 'Suivre la notice du produit.'}
                  </div>
                </div>
              </div>
              
              <div className="pt-4 border-t border-slate-100 flex justify-end gap-3">
                <button 
                  onClick={() => setIsDetailsOpen(false)}
                  className="px-6 py-2 text-slate-600 font-medium hover:bg-slate-100 rounded-xl transition-colors"
                >
                  Close
                </button>
                {filters.role === 'Doctor' && (
                  <button 
                    onClick={() => handleDownloadPrescription(selectedProduct)}
                    className="px-6 py-2 bg-blue-600 text-white font-medium hover:bg-blue-700 rounded-xl shadow-lg shadow-blue-600/20 transition-all flex items-center gap-2"
                  >
                    <Download size={18} /> Download Ordonnance
                  </button>
                )}
              </div>
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </div>
  );
}
