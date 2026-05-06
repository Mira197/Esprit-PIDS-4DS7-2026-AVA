import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, CloudRain, Activity, X, ChevronRight, Bell, Info, Thermometer } from 'lucide-react';
import { apiService } from '../services/api';
import { useLanguage } from '../contexts/LanguageContext';

export function DailyRecommendation() {
  const { language, t } = useLanguage();
  const [reco, setReco] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isExpanded, setIsExpanded] = useState(false);
  const [translatedReco, setTranslatedReco] = useState<any>(null);

  useEffect(() => {
    apiService.getDailyReco('fr') // Always fetch in FR to ensure it works if AR backend is missing
      .then(data => {
        if (!data.message && data.product_name) {
          setReco(data);
        }
        setLoading(false);
      })
      .catch(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (reco) {
      if (language === 'AR') {
        const translate = async () => {
          try {
            // Translate the parts, but if product name contains brand, keep brand.
            // Since we don't have brand in reco, we just translate product name entirely or let AI handle it.
            const city = await apiService.translate(reco.city, 'AR');
            const explanation = await apiService.translate(reco.explanation, 'AR');
            // Assuming "except la gamme" applies here too, if brand is known. 
            // We'll just translate the explanation and city. For product name, translate it too.
            const product_name = await apiService.translate(reco.product_name, 'AR');
            
            setTranslatedReco({
              ...reco,
              city: city.translated_text || reco.city,
              explanation: explanation.translated_text || reco.explanation,
              product_name: product_name.translated_text || reco.product_name
            });
          } catch (e) {
            setTranslatedReco(reco);
          }
        };
        translate();
      } else {
        setTranslatedReco(reco);
      }
    }
  }, [reco, language]);

  if (loading || !reco || !translatedReco) return null;

  const isHighPollen = translatedReco.pollen_level >= 4;

  return (
    <div className={`fixed bottom-8 ${language === 'AR' ? 'left-8' : 'right-8'} z-[100]`}>
      <AnimatePresence>
        {!isExpanded ? (
          <motion.button
            key="collapsed"
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0, opacity: 0 }}
            onClick={() => setIsExpanded(true)}
            className="group relative flex items-center gap-3 bg-white border border-[#20AA99]/20 p-2 pl-4 rounded-full shadow-2xl hover:shadow-[#20AA99]/20 transition-all duration-500 overflow-hidden"
          >
            {/* Pulse Effect */}
            <div className="absolute inset-0 bg-[#20AA99]/5 animate-pulse" />
            
            <div className="flex flex-col items-start pr-2 border-r border-[#20AA99]/10 relative z-10">
              <span className="text-[9px] font-black text-[#20AA99] uppercase tracking-tighter leading-none">Clinical</span>
              <span className="text-[11px] font-bold text-[#2F748E] leading-tight">{t('daily.insight')}</span>
            </div>

            <div className={`w-10 h-10 rounded-full flex items-center justify-center relative z-10 ${
              isHighPollen ? 'bg-gradient-to-br from-amber-400 to-orange-500 shadow-amber-200' : 'bg-gradient-to-br from-[#20AA99] to-[#2F748E] shadow-[#20AA99]/30'
            } shadow-lg group-hover:scale-110 transition-transform`}>
              {isHighPollen ? <CloudRain size={20} className="text-white" /> : <Sparkles size={20} className="text-white" />}
              
              {/* Notification Badge */}
              <div className="absolute -top-1 -right-1 w-4 h-4 bg-red-500 border-2 border-white rounded-full flex items-center justify-center">
                <div className="w-1.5 h-1.5 bg-white rounded-full animate-ping" />
              </div>
            </div>
          </motion.button>
        ) : (
          <motion.div
            key="expanded"
            initial={{ opacity: 0, scale: 0.9, y: 20, x: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0, x: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20, x: 20 }}
            className="w-80 bg-white/95 backdrop-blur-2xl border border-[#20AA99]/20 rounded-3xl shadow-2xl overflow-hidden shadow-[#2F748E]/20"
          >
            {/* Header Area */}
            <div className={`p-4 ${isHighPollen ? 'bg-gradient-to-r from-amber-400 to-orange-500' : 'bg-gradient-to-r from-[#20AA99] to-[#2F748E]'} text-white`}>
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <div className="bg-white/20 p-1.5 rounded-lg backdrop-blur-sm">
                    {isHighPollen ? <Activity size={18} /> : <Sparkles size={18} />}
                  </div>
                  <span className="text-[10px] font-black uppercase tracking-widest opacity-90">{t('daily.assistant')}</span>
                </div>
                <button 
                  onClick={() => setIsExpanded(false)}
                  className="hover:bg-white/20 p-1 rounded-lg transition-colors"
                >
                  <X size={18} />
                </button>
              </div>
              <h3 className="text-lg font-bold leading-tight">{t('daily.recommendation')}</h3>
              <div className="flex items-center gap-2 mt-1 opacity-80 text-[10px] font-bold">
                <span className="bg-white/20 px-2 py-0.5 rounded uppercase">{translatedReco.city}</span>
                <span>•</span>
                <span>{translatedReco.date}</span>
              </div>
            </div>

            {/* Content Area */}
            <div className="p-5 space-y-4">
              <div className="flex items-start gap-4">
                <div className="flex-1">
                  <p className="text-[10px] font-black text-[#20AA99] uppercase tracking-widest mb-1">{t('daily.product')}</p>
                  <h4 className="text-base font-black text-[#2F748E] leading-tight" dir={language === 'AR' ? 'rtl' : 'ltr'}>{translatedReco.product_name}</h4>
                </div>
              </div>

              {isHighPollen && (
                <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex items-center gap-3">
                  <div className="bg-amber-100 p-2 rounded-lg text-amber-600">
                    <Thermometer size={16} />
                  </div>
                  <div>
                    <div className="text-[9px] font-black text-amber-700 uppercase leading-none">{t('daily.alert')}</div>
                    <div className="text-[11px] font-bold text-amber-900">{t('daily.pollen')}: {translatedReco.pollen_level}</div>
                  </div>
                </div>
              )}

              <div className="relative">
                <div className="absolute left-0 top-0 w-1 h-full bg-[#20AA99]/20 rounded-full" />
                <p className="pl-4 text-xs text-slate-600 font-medium italic leading-relaxed" dir={language === 'AR' ? 'rtl' : 'ltr'}>
                  "{translatedReco.explanation}"
                </p>
              </div>

              <div className="pt-4 border-t border-[#20AA99]/10 flex items-center justify-between">
                <div className="flex flex-col">
                  <span className="text-[9px] font-black text-slate-400 uppercase">{t('daily.last_update')}</span>
                  <span className="text-[10px] font-bold text-slate-500">{translatedReco.last_updated}</span>
                </div>
                <div className="flex items-center gap-1 text-[10px] font-bold text-[#20AA99] bg-[#20AA99]/5 px-2 py-1 rounded-lg">
                   <Info size={12} />
                   {t('daily.source')}
                </div>
              </div>

            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}