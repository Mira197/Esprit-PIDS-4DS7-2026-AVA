import React, { createContext, useContext, useState, useEffect } from 'react';
import { apiService } from '../services/api';

/**
 * AVA UNIVERSAL HYBRID TRANSLATION ENGINE
 * Standardized for all team pages.
 * 
 * Features: 
 * 1. Full UI Registry: Comprehensive mapping for all interface elements.
 * 2. Smart AI Proxy (t_ai): Real-time translation for arbitrary clinical content.
 * 3. Dot-notation Access: Scalable and clean.
 */

type Language = 'EN' | 'FR' | 'AR';

const UI_REGISTRY: Record<Language, any> = {
  EN: {
    nav: {
      dashboard: 'Dashboard',
      training: 'Training & Simulation',
      start_sim: 'Start New Simulation',
      commercial: 'Commercial Interaction',
      marketing: 'Marketing AI',
      bo5: ' Reporting',
      visit: 'Visit Intelligence',
      live_visit_simulation: 'Live Visit Simulation',
      intelligent_calendar: 'Intelligent Calendar',
      analytics: 'Performance Analytics',
      crm: 'CRM Integration',
      reports: 'Reports',
      knowledge: 'Knowledge Base',
      settings: 'Settings',
      admin: 'Admin Panel',
      help: 'Need help?',
      support: 'Contact support',
      ai_modes: 'AI Modes',
      analytics_reports: 'Analytics & Reports',
      system: 'System',
    },
    header: {
      title: 'AVA',
      subtitle: 'AI Medical Excellence Platform',
      search: 'Search...',
      manager: 'Medical Manager',
    },
    sim: {
      analyze: 'ANALYZE',
      trending_symptom: 'Trending Symptom',
      trending_product: 'Trending Product',
      ai_accuracy: 'AI Accuracy',
      medical_engine: 'Medical Recommendation Engine',
      total_searches: 'Total Searches',
      top_reco: 'Top Recommendations',
      export_pdf: 'EXPORT PDF',
      ai_analysis: 'AI Analysis',
      target_pop: 'Target Population',
      indications: 'Clinical Indications',
      view_details: 'View Details',
      prescription: 'Prescription',
      greeting: 'Hello, I am AVA, your clinical assistant. How can I help you today?',
      voice_assistant: 'Voice Assistant',
      doctor: 'Doctor',
      pharmacist: 'Pharmacist',
      search_placeholder: 'Search symptoms, pathology, or product name...',
      mode: 'Response Mode',
      voice_processing: 'Processing your search...',
      voice_results: 'Analysis complete. Found {n} clinical matches.',
      voice_no_results: 'No clinical matches found.',
      exit: 'Exit Simulation',
      visual_stream: 'Visual Stream',
      ava_interface: 'AVA INTERFACE',
      active: 'Active',
      matches_found: 'Matches Found',
      show_results: 'Show Results',
      speak_to_ava: 'Speak to AVA',
      thinking: 'AVA is thinking...',
      stop: 'Stop',
    },
    mode: {
      normal: 'Normal',
      urgent: 'Urgent',
      flash: 'Flash',
    },
    filter: {
      population: 'Population',
      all_populations: 'All Populations',
      adult: 'Adult',
      child: 'Child',
      senior: 'Senior',
      pregnant: 'Pregnant',
      form: 'Form',
      all_forms: 'All Forms',
      syrup: 'Syrup',
      capsule: 'Capsule',
      cream: 'Cream',
      gel: 'Gel',
      spray: 'Spray',
      oil: 'Oil',
      savon: 'Savon',
      drops: 'Drops',
      sachet: 'Sachet',
      budget: 'Budget',
    },
    daily: {
      assistant: 'Clinical Assistant',
      insight: 'Insight',
      recommendation: 'Daily Recommendation',
      product: 'Recommended Product',
      alert: 'Environmental Alert',
      pollen: 'High Pollen',
      last_update: 'Last update',
      source: 'Source: Open-Meteo',
    },
    access: {
      title: 'Accessibility',
      high_contrast: 'High Contrast',
      text_size: 'Text Size',
      normal: 'Normal',
      large: 'Large',
      xlarge: 'Extra Large',
      read_hover: 'Read on Hover',
    },
    modal: {
      brand: 'Brand',
      price: 'Price',
      format: 'Format',
      detailed_indications: 'Detailed Indications',
      full_comp: 'Full Composition',
      contra: 'Contraindications',
      no_contra: 'No known contraindications.',
      benefits_advice: 'Benefits & Advice',
      benefits: 'Clinical Benefits',
      advice: 'Usage Advice',
      close: 'Close',
    }
  },
  FR: {
    nav: {
      dashboard: 'Tableau de bord',
      training: 'Entraînement & Simulation',
      start_sim: 'Démarrer Simulation',
      commercial: 'Interaction Commerciale',
      marketing: 'IA Marketing',
      bo5: 'Rapports',
      visit: 'Intelligence de Visite',
      live_visit_simulation: 'Simulation de Visite',
      intelligent_calendar: 'Calendrier Intelligent',
      analytics: 'Analytique de Performance',
      crm: 'Intégration CRM',
      reports: 'Rapports',
      knowledge: 'Base de Connaissances',
      settings: 'Paramètres',
      admin: 'Panneau Admin',
      help: 'Besoin d\'aide ?',
      support: 'Contacter le support',
      ai_modes: 'Modes IA',
      analytics_reports: 'Analytique & Rapports',
      system: 'Système',
    },
    header: {
      title: 'AVA',
      subtitle: 'Plateforme d\'Excellence Médicale IA',
      search: 'Rechercher...',
      manager: 'Gestionnaire Médical',
    },
    sim: {
      analyze: 'ANALYSER',
      trending_symptom: 'Symptôme Tendance',
      trending_product: 'Produit Tendance',
      ai_accuracy: 'Précision IA',
      medical_engine: 'Mode Intelligence Marketing',
      total_searches: 'Recherches Totales',
      top_reco: 'Top Recommandations',
      export_pdf: 'EXPORTER PDF',
      ai_analysis: 'Analyse IA',
      target_pop: 'Population Cible',
      indications: 'Indications Cliniques',
      view_details: 'Voir Détails',
      prescription: 'Ordonnance',
      greeting: 'Bonjour, je suis AVA, votre assistante clinique. Comment puis-je vous aider aujourd\'hui ?',
      voice_assistant: 'Assistant Vocal',
      doctor: 'Médecin',
      pharmacist: 'Pharmacien',
      search_placeholder: 'Rechercher des symptômes, une pathologie ou un nom de produit...',
      mode: 'Mode de Réponse',
      voice_processing: 'Traitement de votre recherche...',
      voice_results: 'Analyse terminée. {n} correspondances cliniques trouvées.',
      voice_no_results: 'Aucune correspondance clinique trouvée.',
      exit: 'Quitter la Simulation',
      visual_stream: 'Flux Visuel',
      ava_interface: 'INTERFACE AVA',
      active: 'Actif',
      matches_found: 'Correspondances Trouvées',
      show_results: 'Afficher les Résultats',
      speak_to_ava: 'Parler à AVA',
      thinking: 'AVA réfléchit...',
      stop: 'Arrêter',
    },
    mode: {
      normal: 'Normal',
      urgent: 'Urgent',
      flash: 'Flash',
    },
    filter: {
      population: 'Population',
      all_populations: 'Toutes les Populations',
      adult: 'Adulte',
      child: 'Enfant',
      senior: 'Senior',
      pregnant: 'Enceinte',
      form: 'Forme',
      all_forms: 'Toutes les Formes',
      syrup: 'Sirop',
      capsule: 'Gélule',
      cream: 'Crème',
      gel: 'Gel',
      spray: 'Spray',
      oil: 'Huile',
      savon: 'Savon',
      drops: 'Gouttes',
      sachet: 'Sachet',
      budget: 'Budget',
    },
    daily: {
      title: 'Recommandation Quotidienne',
      assistant: 'Assistant Clinique',
      insight: 'Insight',
      recommendation: 'Recommandation du jour',
      product: 'Produit Recommandé',
      alert: 'Alerte Environnementale',
      pollen: 'Pollen Élevé',
      last_update: 'Dernière mise à jour',
      source: 'Source: Open-Meteo',
    },
    access: {
      title: 'Accessibilité',
      high_contrast: 'Contraste Élevé',
      text_size: 'Taille du Texte',
      normal: 'Normal',
      large: 'Grand',
      xlarge: 'Très Grand',
      read_hover: 'Lire au Survol',
    },
    modal: {
      brand: 'Marque',
      price: 'Prix',
      format: 'Format',
      detailed_indications: 'Indications Détaillées',
      full_comp: 'Composition Complète',
      contra: 'Contre-indications',
      no_contra: 'Aucune contre-indication connue.',
      benefits_advice: 'Bénéfices & Conseils',
      benefits: 'Bénéfices Cliniques',
      advice: 'Conseils d\'Utilisation',
      close: 'Fermer',
    }
  },
  AR: {
    nav: {
      dashboard: 'لوحة القيادة',
      training: 'التدريب والمحاكاة',
      start_sim: 'بدء محاكاة جديدة',
      commercial: 'التفاعل التجاري',
      marketing: 'ذكاء التسويق',
      bo5: ' التقارير',
      visit: 'ذكاء الزيارة',
      live_visit_simulation: 'محاكاة الزيارة المباشرة',
      intelligent_calendar: 'التقويم الذكي',
      analytics: 'تحليلات الأداء',
      crm: 'تكامل CRM',
      reports: 'التقارير',
      knowledge: 'قاعدة المعرفة',
      settings: 'الإعدادات',
      admin: 'لوحة الإدارة',
      help: 'هل تحتاج إلى مساعدة؟',
      support: 'اتصل بالدعم',
      ai_modes: 'أوضاع الذكاء الاصطناعي',
      analytics_reports: 'التحليلات والتقارير',
      system: 'النظام',
    },
    header: {
      title: 'AVA',
      subtitle: 'منصة التميز الطبي بالذكاء الاصطناعي',
      search: 'بحث...',
      manager: 'مدير طبي',
    },
    sim: {
      analyze: 'تحليل',
      trending_symptom: 'الأعراض الشائعة',
      trending_product: 'المنتج الشائع',
      ai_accuracy: 'دقة الذكاء الاصطناعي',
      medical_engine: 'وضع ذكاء التسويق',
      total_searches: 'إجمالي عمليات البحث',
      top_reco: 'أهم التوصيات',
      export_pdf: 'تصدير PDF',
      ai_analysis: 'تحليل الذكاء الاصطناعي',
      target_pop: 'الفئة المستهدفة',
      indications: 'دواعي الاستعمال',
      view_details: 'عرض التفاصيل',
      prescription: 'وصفة طبية',
      greeting: 'مرحباً، أنا AVA، مساعدتك السريرية. كيف يمكنني مساعدتك اليوم؟',
      voice_assistant: 'المساعد الصوتي',
      doctor: 'طبيب',
      pharmacist: 'صيدلي',
      search_placeholder: 'ابحث عن الأعراض أو الأمراض أو اسم المنتج...',
      mode: 'وضع الاستجابة',
      voice_processing: 'جاري معالجة بحثك...',
      voice_results: 'اكتمل التحليل. تم العثور على {n} من التطابقات السريرية.',
      voice_no_results: 'لم يتم العثور على تطابقات سريرية.',
      exit: 'الخروج من المحاكاة',
      visual_stream: 'البث المرئي',
      ava_interface: 'واجهة AVA',
      active: 'نشط',
      matches_found: 'تطابقات وجدت',
      show_results: 'عرض النتائج',
      speak_to_ava: 'تحدث إلى AVA',
      thinking: 'AVA تفكر...',
      stop: 'إيقاف',
    },
    mode: {
      normal: 'عادي',
      urgent: 'عاجل',
      flash: 'سريع',
    },
    filter: {
      population: 'الفئة',
      all_populations: 'جميع الفئات',
      adult: 'بالغ',
      child: 'طفل',
      senior: 'كبار السن',
      pregnant: 'حامل',
      form: 'الشكل',
      all_forms: 'جميع الأشكال',
      syrup: 'شراب',
      capsule: 'كبسولة',
      cream: 'كريم',
      gel: 'جل',
      spray: 'بخاخ',
      oil: 'زيت',
      savon: 'صابون',
      drops: 'قطرات',
      sachet: 'كيس',
      budget: 'الميزانية',
    },
    daily: {
      title: 'توصية اليوم',
      assistant: 'مساعد سريري',
      insight: 'رؤية',
      recommendation: 'توصية اليوم',
      product: 'المنتج الموصى به',
      alert: 'تنبيه بيئي',
      pollen: 'لقاح مرتفع',
      last_update: 'آخر تحديث',
      source: 'المصدر: Open-Meteo',
    },
    access: {
      title: 'سهولة الوصول',
      high_contrast: 'تباين عالٍ',
      text_size: 'حجم النص',
      normal: 'عادي',
      large: 'كبير',
      xlarge: 'كبير جداً',
      read_hover: 'القراءة عند التمرير',
    },
    modal: {
      brand: 'العلامة التجارية',
      price: 'السعر',
      format: 'الشكل',
      detailed_indications: 'دواعي الاستعمال التفصيلية',
      full_comp: 'التركيبة الكاملة',
      contra: 'موانع الاستعمال',
      no_contra: 'لا توجد موانع استعمال معروفة.',
      benefits_advice: 'الفوائد والنصائح',
      benefits: 'الفوائد السريرية',
      advice: 'نصائح الاستخدام',
      close: 'إغلاق',
    }
  },
};

interface LanguageContextType {
  language: Language;
  setLanguage: (lang: Language) => void;
  t: (path: string) => string;
  t_ai: (text: string) => Promise<string>;
  searchHistory: { query: string; resultsCount: number; timestamp: number }[];
  addToSearchHistory: (query: string, resultsCount: number) => void;
  clearHistory: () => void;
  ttsSpeed: number;
  setTtsSpeed: (speed: number) => void;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguage] = useState<Language>(() => {
    return (localStorage.getItem('ava-language') as Language) || 'EN';
  });

  const [translationCache, setTranslationCache] = useState<Record<string, string>>({});
  
  const [searchHistory, setSearchHistory] = useState<{ query: string; resultsCount: number; timestamp: number }[]>(() => {
    const saved = localStorage.getItem('ava-search-history');
    return saved ? JSON.parse(saved) : [];
  });

  const [ttsSpeed, setTtsSpeed] = useState<number>(() => {
    const saved = localStorage.getItem('ava-tts-speed');
    return saved ? parseFloat(saved) : 1;
  });

  useEffect(() => {
    localStorage.setItem('ava-language', language);
    document.documentElement.lang = language.toLowerCase();
    document.documentElement.dir = language === 'AR' ? 'rtl' : 'ltr';
  }, [language]);

  useEffect(() => {
    localStorage.setItem('ava-search-history', JSON.stringify(searchHistory));
  }, [searchHistory]);

  useEffect(() => {
    localStorage.setItem('ava-tts-speed', ttsSpeed.toString());
  }, [ttsSpeed]);

  const addToSearchHistory = (query: string, resultsCount: number) => {
    if (!query) return;
    setSearchHistory(prev => {
      const filtered = prev.filter(h => h.query.toLowerCase() !== query.toLowerCase());
      return [{ query, resultsCount, timestamp: Date.now() }, ...filtered].slice(0, 15);
    });
  };

  const clearHistory = () => setSearchHistory([]);

  const t = (path: string): string => {
    const keys = path.split('.');
    let result = UI_REGISTRY[language];
    for (const key of keys) {
      if (result && result[key]) result = result[key];
      else return path; 
    }
    return typeof result === 'string' ? result : path;
  };

  // Global queue to prevent concurrent rate-limiting from translation API
  const t_ai = async (text: string): Promise<string> => {
    if (!text || language === 'EN') return text;
    const cacheKey = `${language}:${text}`;
    if (translationCache[cacheKey]) return translationCache[cacheKey];

    return new Promise((resolve) => {
      (window as any)._translationQueue = ((window as any)._translationQueue || Promise.resolve()).then(async () => {
        try {
          const response = await apiService.translate(text, language);
          const translatedText = response.translated_text || text;
          setTranslationCache(prev => ({ ...prev, [cacheKey]: translatedText }));
          resolve(translatedText);
        } catch (err) {
          console.warn("AI Translation failed", err);
          resolve(text);
        }
        // Small delay to respect rate limits
        await new Promise(r => setTimeout(r, 250));
      });
    });
  };

  return (
    <LanguageContext.Provider value={{ 
      language, 
      setLanguage, 
      t, 
      t_ai, 
      searchHistory, 
      addToSearchHistory, 
      clearHistory, 
      ttsSpeed: isFinite(ttsSpeed) ? ttsSpeed : 1, 
      setTtsSpeed 
    }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useLanguage = () => {
  const context = useContext(LanguageContext);
  if (!context) throw new Error('useLanguage must be used within LanguageProvider');
  return context;
};