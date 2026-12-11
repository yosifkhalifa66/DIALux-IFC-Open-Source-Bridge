import { useState } from 'react';
import { ChevronLeftIcon, SearchIcon } from 'lucide-react';
import { cn } from '../utils/cn';
import { TokenTreeView } from './TokenTreeView';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const [filter, setFilter] = useState('');

  return (
    <aside
      className={cn(
        'flex flex-col bg-velvet-bg-elev border-r border-velvet-border transition-all duration-300 ease-in-out',
        collapsed ? 'w-14' : 'w-72'
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between h-12 px-3 border-b border-velvet-border">
        {!collapsed && (
          <h3 className="text-sm font-semibold text-velvet-text-muted">Project</h3>
        )}
        <button
          onClick={onToggle}
          className="p-1.5 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <ChevronLeftIcon className="w-5 h-5" />
        </button>
      </div>

      {/* Search */}
      {!collapsed && (
        <div className="p-3 border-b border-velvet-border">
          <div className="relative">
            <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-velvet-text-muted" />
            <input
              type="text"
              placeholder="Filter elements..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="w-full pl-9 pr-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg text-sm text-velvet-text placeholder-velvet-text-muted focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary"
            />
          </div>
        </div>
      )}

      {/* Tree View */}
      <div className="flex-1 overflow-y-auto p-2">
        <TokenTreeView />
      </div>

      {/* Footer */}
      <div className="p-3 border-t border-velvet-border">
        <div className="flex items-center justify-between text-xs text-velvet-text-muted">
          <span>0 elements</span>
          <span>0 selected</span>
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;