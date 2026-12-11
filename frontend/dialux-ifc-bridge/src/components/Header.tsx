import { BoxIcon, GitBranchIcon, SunIcon, BarChart2Icon, SettingsIcon, MoonIcon, MenuIcon } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { StageBadge } from './StageBadge';

interface HeaderProps {
  onToggleSidebar: () => void;
  sidebarCollapsed: boolean;
}

export function Header({ onToggleSidebar, sidebarCollapsed }: HeaderProps) {
  const { toggleTheme } = useAppStore();

  const stages = [
    { id: 'ifc', label: 'IFC', icon: BoxIcon },
    { id: 'sim', label: 'SIM', icon: GitBranchIcon },
    { id: 'native', label: 'NATIVE', icon: BoxIcon },
    { id: 'lighting', label: 'LIGHTING', icon: SunIcon },
    { id: 'results', label: 'RESULTS', icon: BarChart2Icon },
  ];

  return (
    <header className="h-12 bg-velvet-bg-elev border-b border-velvet-border flex items-center px-4">
      <div className="flex items-center gap-4 flex-1 min-w-0">
        {/* Sidebar Toggle */}
        <button
          onClick={onToggleSidebar}
          className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
          aria-label="Toggle sidebar"
          aria-expanded={!sidebarCollapsed}
        >
          <MenuIcon className="w-5 h-5" />
        </button>

        {/* Logo & Title */}
        <div className="flex items-center gap-3 flex-shrink-0">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-dialux-primary to-dialux-primary-hover flex items-center justify-center">
            <BoxIcon className="w-5 h-5 text-velvet-text-inverse" />
          </div>
          <div className="hidden sm:block">
            <h1 className="text-lg font-semibold text-velvet-text">DIALux IFC Bridge</h1>
            <p className="text-xs text-velvet-text-muted">v3.0.0 - Engineering Tool</p>
          </div>
        </div>
      </div>

      {/* Pipeline Stages */}
      <div className="flex items-center gap-2 flex-shrink-0">
        {stages.map((stage) => (
          <StageBadge
            key={stage.id}
            stage={stage.id as any}
            icon={<stage.icon className="w-3.5 h-3.5" />}
          />
        ))}
      </div>

      {/* Right Side Actions */}
      <div className="flex items-center gap-2 ml-auto flex-shrink-0">
        {/* Theme Toggle */}
        <button
          onClick={toggleTheme}
          className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
          aria-label="Toggle theme"
        >
          <MoonIcon className="w-5 h-5" />
        </button>

        {/* Settings */}
        <button
          className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
          aria-label="Settings"
        >
          <SettingsIcon className="w-5 h-5" />
        </button>
      </div>
    </header>
  );
}

export default Header;