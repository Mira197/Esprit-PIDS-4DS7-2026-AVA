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
    <aside className="w-64 bg-white/80 backdrop-blur-xl border-r border-[#20AA99]/10 shadow-lg h-full overflow-hidden flex flex-col">
      <div className="flex flex-col h-full">
        {/* Logo */}
        <div className="p-6 border-b border-[#20AA99]/10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white border border-[#20AA99]/10 flex items-center justify-center shadow-md overflow-hidden">
              <img src={avaLogo} alt="AVA Logo" className="w-8 h-8 object-contain" />
            </div>
            <div>
              <h1 className="font-semibold text-[#2F748E]">{t('header.title')}</h1>
              <p className="text-xs text-[#20AA99]">Medical Excellence</p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-4 space-y-6 overflow-y-auto">
          {navigation.map((section, index) => (
            <div key={index}>
              {section.items ? (
                <div>
                  <p className="text-xs font-semibold text-[#2F748E]/60 mb-2 px-4 uppercase tracking-wider">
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
                            flex items-center gap-3 px-4 py-3 rounded-lg transition-all duration-200
                            ${
                              isActive
                                ? 'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg shadow-[#20AA99]/30'
                                : 'text-[#2F748E]/70 hover:bg-[#F4FBFF] hover:text-[#20AA99]'
                            }
                          `}
                        >
                          <item.icon className="w-5 h-5 shrink-0" />
                          <span className="text-sm font-medium whitespace-nowrap overflow-hidden text-ellipsis">{item.name}</span>
                        </Link>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <Link
                  to={section.href}
                  className={`
                    flex items-center gap-3 px-4 py-3 rounded-lg transition-all duration-200
                    ${
                      location.pathname === section.href
                        ? 'bg-gradient-to-r from-[#20AA99] to-[#2F748E] text-white shadow-lg shadow-[#20AA99]/30'
                        : 'text-[#2F748E]/70 hover:bg-[#F4FBFF] hover:text-[#20AA99]'
                    }
                  `}
                >
                  <section.icon className="w-5 h-5 shrink-0" />
                  <span className="text-sm font-medium whitespace-nowrap overflow-hidden text-ellipsis">{section.name}</span>
                </Link>
              )}
            </div>
          ))}
        </nav>

        {/* Bottom section */}
        <div className="p-4 border-t border-[#20AA99]/10">
          <div className="p-4 rounded-lg bg-gradient-to-br from-[#20AA99]/10 to-[#8ABFA3]/10 border border-[#20AA99]/20">
            <p className="text-xs font-medium text-[#2F748E] mb-1">{t('nav.help')}</p>
            <p className="text-xs text-[#20AA99]">{t('nav.support')}</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
