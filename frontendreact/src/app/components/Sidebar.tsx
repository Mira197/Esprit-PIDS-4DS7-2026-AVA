import { Link, useLocation } from 'react-router';
import {
  LayoutDashboard,
  GraduationCap,
  Briefcase,
  Sparkles,
  FileText,
  BarChart3,
  Database,
  BookOpen,
  FileSpreadsheet,
  Settings,
  Shield,
  Play,
} from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

const avaLogo = new URL('../../assets/ava_logo.png', import.meta.url).href;

export function Sidebar() {
  const location = useLocation();
  const { t } = useLanguage();

  const navigation = [
    { name: t('nav.dashboard'), href: '/', icon: LayoutDashboard },
    {
      name: t('nav.ai_modes'),
      items: [
        { name: t('nav.training'), href: '/training', icon: GraduationCap },
        { name: t('nav.start_sim'), href: '/simulation-config', icon: Play },
        { name: t('nav.commercial'), href: '/commercial', icon: Briefcase },
        { name: t('nav.marketing'), href: '/marketing', icon: Sparkles },
        { name: t('nav.bo5'), href: '/bo5', icon: FileText },
        { name: t('nav.visit'), href: '/visit-intelligence', icon: FileText },
      ],
    },
    {
      name: t('nav.analytics_reports'),
      items: [
        { name: t('nav.analytics'), href: '/analytics', icon: BarChart3 },
        { name: t('nav.reports'), href: '/reports', icon: FileSpreadsheet },
      ],
    },
    {
      name: t('nav.system'),
      items: [
        { name: t('nav.crm'), href: '/crm', icon: Database },
        { name: t('nav.knowledge'), href: '/knowledge-base', icon: BookOpen },
        { name: t('nav.settings'), href: '/settings', icon: Settings },
        { name: t('nav.admin'), href: '/admin', icon: Shield },
      ],
    },
  ];

  return (
    <aside className="w-72 glass border-r border-white/20 h-full overflow-hidden flex flex-col z-50">
      <div className="flex flex-col h-full">
        {/* Brand/Logo Header */}
        <div className="p-8">
          <div className="flex items-center gap-4 group cursor-pointer">
            <div className="relative">
              <div className="absolute -inset-1 brand-gradient rounded-xl blur opacity-25 group-hover:opacity-50 transition duration-1000"></div>
              <div className="relative w-10 h-10 rounded-xl bg-white flex items-center justify-center shadow-lg overflow-hidden">
                <img src={avaLogo} alt="AVA Logo" className="w-7 h-7 object-contain" />
              </div>
            </div>
            <div>
              <p className="font-bold text-[#2F748E] tracking-tight">AVA Systems</p>
              <div className="flex items-center gap-1">
                <div className="w-1.5 h-1.5 rounded-full bg-[#20AA99] animate-pulse"></div>
                <p className="text-[10px] font-bold text-[#20AA99] uppercase tracking-widest">Medical AI</p>
              </div>
  Calendar,
} from 'lucide-react';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  {
    name: 'AI Modes',
    items: [
      { name: 'Training & Simulation', href: '/training', icon: GraduationCap },
      { name: 'Start New Simulation', href: '/simulation-config', icon: Play },
      { name: 'Commercial Interaction', href: '/commercial', icon: Briefcase },
      { name: 'Live Visit Simulation', href: '/live-visit-simulation', icon: FileText },
      { name: 'Intelligent Calendar', href: '/intelligent-calendar', icon: Calendar },
      { name: 'Marketing AI', href: '/marketing', icon: Sparkles },
      { name: 'Visit Intelligence', href: '/visit-intelligence', icon: FileText },
    ],
  },
  {
    name: 'Analytics & Reports',
    items: [
      { name: 'Performance Analytics', href: '/analytics', icon: BarChart3 },
      { name: 'Reports', href: '/reports', icon: FileSpreadsheet },
    ],
  },
  {
    name: 'System',
    items: [
      { name: 'CRM Integration', href: '/crm', icon: Database },
      { name: 'Knowledge Base', href: '/knowledge-base', icon: BookOpen },
      { name: 'Settings', href: '/settings', icon: Settings },
      { name: 'Admin Panel', href: '/admin', icon: Shield },
    ],
  },
];

export function Sidebar() {
  const location = useLocation();

  return (
    <aside className="w-64 bg-white/80 backdrop-blur-xl border-r border-[#20AA99]/10 shadow-lg">
      <div className="h-full flex flex-col">
        {/* Logo */}
        <div className="p-6 border-b border-[#20AA99]/10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center shadow-lg">
              <span className="text-white font-bold text-lg">A</span>
            </div>
            <div>
              <h1 className="font-semibold text-[#2F748E]">AVA</h1>
              <p className="text-xs text-[#20AA99]">Medical Excellence</p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-4 space-y-8 overflow-y-auto scrollbar-hide py-4">
          {navigation.map((section, index) => (
            <div key={index} className="space-y-3">
              {section.items ? (
                <div>
                  <p className="text-[10px] font-bold text-[#2F748E]/40 mb-4 px-4 uppercase tracking-[0.2em]">
                    {section.name}
                  </p>
                  <div className="space-y-1">
                    {section.items.map((item) => {
                      const isActive = location.pathname === item.href;
                      return (
                        <Link
                          key={item.name}
                          to={item.href}
                          className={`
                            group relative flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-300
                            ${
                              isActive
                                ? 'bg-[#20AA99] text-white shadow-xl shadow-[#20AA99]/20'
                                : 'text-[#2F748E]/60 hover:bg-white/50 hover:text-[#20AA99] hover:shadow-sm'
                            }
                          `}
                        >
                          <item.icon className={`w-5 h-5 shrink-0 transition-transform duration-300 ${isActive ? 'scale-110' : 'group-hover:scale-110'}`} />
                          <span className={`text-sm font-bold whitespace-nowrap overflow-hidden text-ellipsis ${isActive ? '' : 'font-medium'}`}>
                            {item.name}
                          </span>
                          {isActive && (
                            <div className="absolute right-2 w-1.5 h-1.5 rounded-full bg-white/50"></div>
                          )}
                        </Link>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <Link
                  to={section.href}
                  className={`
                    group relative flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-300
                    ${
                      location.pathname === section.href
                        ? 'bg-[#20AA99] text-white shadow-xl shadow-[#20AA99]/20'
                        : 'text-[#2F748E]/60 hover:bg-white/50 hover:text-[#20AA99] hover:shadow-sm'
                    }
                  `}
                >
                  <section.icon className={`w-5 h-5 shrink-0 transition-transform duration-300 ${location.pathname === section.href ? 'scale-110' : 'group-hover:scale-110'}`} />
                  <span className={`text-sm font-bold whitespace-nowrap overflow-hidden text-ellipsis ${location.pathname === section.href ? '' : 'font-medium'}`}>
                    {section.name}
                  </span>
                </Link>
              )}
            </div>
          ))}
        </nav>

        {/* Bottom Support Section */}
        <div className="p-6">
          <div className="relative group cursor-pointer overflow-hidden p-5 rounded-2xl bg-gradient-to-br from-[#20AA99]/5 to-[#2F748E]/5 border border-white/20 hover:border-[#20AA99]/30 transition-all duration-500">
            <div className="absolute top-0 right-0 w-24 h-24 brand-gradient opacity-[0.03] rounded-full blur-2xl -mr-12 -mt-12 group-hover:opacity-[0.08] transition-opacity"></div>
            <div className="relative z-10 flex flex-col gap-1">
              <p className="text-xs font-bold text-[#2F748E] flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-[#20AA99]"></div>
                {t('nav.help')}
              </p>
              <p className="text-[10px] font-bold text-[#20AA99] uppercase tracking-wider">{t('nav.support')}</p>
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}
