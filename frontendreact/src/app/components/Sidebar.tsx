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
  Brain,
} from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

const avaLogo = new URL('../../assets/ava_logo.png', import.meta.url).href;
// Use local doctor image if present, otherwise fallback to external placeholder
const doctorImage = (() => {
  try {
    return new URL('../../assets/profile2.jpg', import.meta.url).href;
  } catch (e) {
    return 'https://i.pravatar.cc/150?img=47';
  }
})();

export function Sidebar() {
  const location = useLocation();
  const { t } = useLanguage();

  const navigation = [
    { name: t('nav.dashboard'), href: '/dashboard', icon: LayoutDashboard },
    {
      name: t('nav.ai_modes'),
      items: [
        { name: 'Targeted Training ', href: '/bo1/training', icon: GraduationCap },
        { name: 'Start Simulation', href: '/bo1/simulation-config', icon: Play },
        { name: 'Recommendation Engine', href: '/bo3/recommendation-engine', icon: Brain },
        { name: t('nav.live_visit_simulation'), href: '/live-visit-simulation', icon: Play },
        { name: t('nav.intelligent_calendar'), href: '/intelligent-calendar', icon: Play },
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

  const isActivePath = (href: string) => {
    if (href === '/') return location.pathname === '/';
    return location.pathname === href || location.pathname.startsWith(`${href}/`);
  };

  return (
    <aside className="w-72 glass border-r border-white/20 h-full overflow-hidden flex flex-col z-50">
      <div className="flex flex-col h-full">
        {/* Doctor Profile Header */}
        <div className="p-6">
          <div className="flex items-center gap-4">
            <div className="relative">
              <div className="relative w-14 h-14 rounded-full bg-white flex items-center justify-center shadow-lg overflow-hidden">
                <img src={doctorImage} alt="Dr. Sarah Martinez" className="w-full h-full object-cover rounded-full" />
              </div>
              {/* online status */}
              <span className="absolute bottom-0 right-0 w-3.5 h-3.5 rounded-full bg-green-400 ring-2 ring-white shadow-sm" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="font-semibold text-[#0f5060] truncate">Dr. Sarah Martinez</p>
              <p className="text-[11px] text-[#20AA99] font-medium mt-0.5">Cardiologist</p>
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
                      const isActive = isActivePath(item.href);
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
                  to={section.href || '/'}
                  className={`
                    group relative flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-300
                    ${
                      section.href && isActivePath(section.href)
                        ? 'bg-[#20AA99] text-white shadow-xl shadow-[#20AA99]/20'
                        : 'text-[#2F748E]/60 hover:bg-white/50 hover:text-[#20AA99] hover:shadow-sm'
                    }
                  `}
                >
                  {section.icon ? <section.icon className={`w-5 h-5 shrink-0 transition-transform duration-300 ${section.href && isActivePath(section.href) ? 'scale-110' : 'group-hover:scale-110'}`} /> : null}
                  <span className={`text-sm font-bold whitespace-nowrap overflow-hidden text-ellipsis ${section.href && isActivePath(section.href) ? '' : 'font-medium'}`}>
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
              <div className="text-xs font-bold text-[#2F748E] flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-[#20AA99]"></div>
                {t('nav.help')}
              </div>
              <div className="text-[10px] font-bold text-[#20AA99] uppercase tracking-wider">{t('nav.support')}</div>
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}
