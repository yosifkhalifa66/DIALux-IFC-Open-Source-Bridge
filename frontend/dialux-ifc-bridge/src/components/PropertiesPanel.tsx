import { useState } from 'react';
import { ChevronLeftIcon, SettingsIcon, SlidersHorizontalIcon, XIcon } from 'lucide-react';
import { cn } from '../utils/cn';
import { TokenCard } from './TokenCard';

interface PropertiesPanelProps {
  collapsed: boolean;
  onToggle: () => void;
}

export function PropertiesPanel({ collapsed, onToggle }: PropertiesPanelProps) {
  const [activeTab, setActiveTab] = useState<'properties' | 'settings' | 'log'>('properties');

  return (
    <aside
      className={cn(
        'flex flex-col bg-velvet-bg-elevate border-l border-velvet-border transition-all duration-300 ease-in-out',
        collapsed ? 'w-14' : 'w-80'
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between h-12 px-3 border-b border-velvet-border">
        {!collapsed && (
          <h3 className="text-sm font-semibold text-velvet-text-muted">Properties</h3>
        )}
        <button
          onClick={onToggle}
          className="p-1.5 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
          aria-label={collapsed ? 'Expand properties' : 'Collapse properties'}
        >
          <ChevronLeftIcon className="w-5 h-5" />
        </button>
      </div>

      {/* Tabs */}
      {!collapsed && (
        <div className="flex border-b border-velvet-border px-2">
          {(['properties', 'settings', 'log'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={cn(
                'flex-1 py-2 px-3 text-sm font-medium rounded-t-lg transition-colors',
                'border-b-2 border-transparent',
                'hover:bg-velvet-surface-hover',
                'text-velvet-text-muted hover:text-velvet-text',
                'border-b-2',
                activeTab === tab && 'border-dialux-primary text-dialux-primary'
              )}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>
      )}

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-3">
        {activeTab === 'properties' && !collapsed && (
          <div className="space-y-4">
            <TokenCard>
              <h4 className="font-medium text-velvet-text mb-3">File Information</h4>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-velvet-text-muted">File</dt>
                  <dd className="font-mono text-velvet-text">no file loaded</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-velvet-text-muted">Size</dt>
                  <dd className="font-mono text-velvet-text">-</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-velvet-text-muted">Type</dt>
                  <dd className="font-mono text-velvet-text">-</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-velvet-text-muted">Modified</dt>
                  <dd className="font-mono text-velvet-text">-</dd>
                </div>
              </dl>
            </TokenCard>

            <TokenCard>
              <h4 className="font-medium text-velvet-text mb-3">Processing Options</h4>
              <div className="space-y-3">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Auto-open result in DIALux</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Copy OBJ/MTL to clipboard after export</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Show processing log</span>
                </label>
              </div>
            </TokenCard>
          </div>
        )}

        {activeTab === 'settings' && !collapsed && (
          <div className="space-y-4">
            <TokenCard>
              <h4 className="font-medium text-velvet-text mb-3">DIALux Configuration</h4>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm text-velvet-text-muted mb-1">DIALux Installation Path</label>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      className="flex-1 px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg text-sm text-velvet-text placeholder-velvet-text-muted focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary"
                      placeholder="C:\Program Files\DIAL GmbH\DIALux"
                      readOnly
                    />
                    <button className="px-3 py-2 bg-velvet-surface hover:bg-velvet-surface-hover border border-velvet-border rounded-lg text-sm text-velvet-text-muted hover:text-velvet-text transition-colors">
                      Browse
                    </button>
                  </div>
                </div>
                <div>
                  <label className="block text-sm text-velvet-text-muted mb-1">Default Output Folder</label>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      className="flex-1 px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg text-sm text-velvet-text placeholder-velvet-text-muted focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary"
                      placeholder="C:\Users\...\Documents\DIALuxExports"
                      readOnly
                    />
                    <button className="px-3 py-2 bg-velvet-surface hover:bg-velvet-surface-hover border border-velvet-border rounded-lg text-sm text-velvet-text-muted hover:text-velvet-text transition-colors">
                      Browse
                    </button>
                  </div>
                </div>
              </div>
            </TokenCard>

            <TokenCard>
              <h4 className="font-medium text-velvet-text mb-3">Application Settings</h4>
              <div className="space-y-4">
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Auto-open result in DIALux after export</span>
                </label>
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Copy OBJ/MTL to clipboard after export</span>
                </label>
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Show processing log in output panel</span>
                </label>
                <label className="flex items-center gap-3 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-velvet-border bg-velvet-surface text-dialux-primary focus:ring-2 focus:ring-dialux-primary" />
                  <span className="text-sm text-velvet-text">Enable animations</span>
                </label>
              </div>
            </TokenCard>
          </div>
        )}

        {activeTab === 'log' && !collapsed && (
          <div className="space-y-2">
            <TokenCard className="p-0 overflow-hidden">
              <div className="px-3 py-2 border-b border-velvet-border flex items-center justify-between">
                <h4 className="font-medium text-velvet-text">Processing Log</h4>
                <button className="p-1 rounded hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text">
                  <XIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="p-3 font-mono text-xs text-velvet-text-secondary bg-velvet-bg-deep max-h-64 overflow-y-auto font-mono">
                <div className="text-velvet-text-muted">[Ready] No operations logged yet.</div>
              </div>
            </TokenCard>
          </div>
        )}

        {collapsed && (
          <div className="flex flex-col items-center gap-4 p-3">
            <button className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text" title="Properties">
              <SettingsIcon className="w-5 h-5" />
            </button>
            <button className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text" title="Settings">
              <SlidersHorizontalIcon className="w-5 h-5" />
            </button>
            <button className="p-2 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text" title="Log">
              <SettingsIcon className="w-5 h-5" />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}

export default PropertiesPanel;