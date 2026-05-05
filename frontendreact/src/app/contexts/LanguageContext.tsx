import React, { createContext, useContext, useState, useEffect } from 'react';

type Language = 'en' | 'fr' | 'ar';

interface Translations {
  [key: string]: {
    en: string;
    fr: string;
    ar: string;
  };
}

const translations: Translations = {
  // Navigation
  'nav.home': { en: 'Home', fr: 'Accueil', ar: 'الرئيسية' },
  'nav.search': { en: 'Search', fr: 'Recherche', ar: 'بحث' },
  'nav.settings': { en: 'Settings', fr: 'Paramètres', ar: 'الإعدادات' },
  'nav.language': { en: 'Language', fr: 'Langue', ar: 'اللغة' },
  'nav.accessibility': { en: 'Accessibility', fr: 'Accessibilité', ar: 'إمكانية الوصول' },

  // Accessibility
  'a11y.highContrast': { en: 'High Contrast', fr: 'Contraste élevé', ar: 'تباين عالي' },
  'a11y.fontSize': { en: 'Font Size', fr: 'Taille de police', ar: 'حجم الخط' },
  'a11y.hoverReader': { en: 'Hover Reader', fr: 'Lecteur au survol', ar: 'قارئ عند التمرير' },
  'a11y.normal': { en: 'Normal', fr: 'Normal', ar: 'عادي' },
  'a11y.large': { en: 'Large', fr: 'Grand', ar: 'كبير' },
  'a11y.xlarge': { en: 'Extra Large', fr: 'Très grand', ar: 'كبير جداً' },

  // Common
  'common.loading': { en: 'Loading...', fr: 'Chargement...', ar: 'جاري التحميل...' },
  'common.error': { en: 'Error', fr: 'Erreur', ar: 'خطأ' },
  'common.success': { en: 'Success', fr: 'Succès', ar: 'نجاح' },
  'common.cancel': { en: 'Cancel', fr: 'Annuler', ar: 'إلغاء' },
  'common.save': { en: 'Save', fr: 'Enregistrer', ar: 'حفظ' },
  'common.delete': { en: 'Delete', fr: 'Supprimer', ar: 'حذف' },

  // Header
  'header.title': { en: 'AVA Medical Assistant', fr: 'Assistante Médicale AVA', ar: 'مساعدة طبية AVA' },
  'header.subtitle': { en: 'Clinical Decision Support', fr: 'Support de Décision Clinique', ar: 'دعم القرار السريري' },
  'header.search': { en: 'Search', fr: 'Recherche', ar: 'بحث' },
  'header.manager': { en: 'Manager', fr: 'Gestionnaire', ar: 'مدير' },

  // Access
  'access.title': { en: 'Access', fr: 'Accès', ar: 'الوصول' },
};

interface LanguageContextType {
  language: Language;
  setLanguage: (lang: Language) => void;
  t: (key: string) => string;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<Language>(() => {
    // Try to get from localStorage
    const stored = localStorage.getItem('language') as Language | null;
    if (stored && ['en', 'fr', 'ar'].includes(stored)) {
      return stored;
    }
    // Try to detect browser language
    const browserLang = navigator.language.split('-')[0].toLowerCase();
    if (browserLang === 'fr') return 'fr';
    if (browserLang === 'ar') return 'ar';
    return 'en';
  });

  const setLanguage = (lang: Language) => {
    setLanguageState(lang);
    localStorage.setItem('language', lang);
    // Update document direction for RTL languages
    if (lang === 'ar') {
      document.documentElement.dir = 'rtl';
      document.documentElement.lang = 'ar';
    } else {
      document.documentElement.dir = 'ltr';
      document.documentElement.lang = lang;
    }
  };

  const t = (key: string): string => {
    const translation = translations[key];
    if (!translation) {
      console.warn(`Translation key not found: ${key}`);
      return key;
    }
    return translation[language] || translation.en;
  };

  // Set initial direction on mount
  useEffect(() => {
    if (language === 'ar') {
      document.documentElement.dir = 'rtl';
      document.documentElement.lang = 'ar';
    } else {
      document.documentElement.dir = 'ltr';
      document.documentElement.lang = language;
    }
  }, []);

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage(): LanguageContextType {
  const context = useContext(LanguageContext);
  if (context === undefined) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
}
