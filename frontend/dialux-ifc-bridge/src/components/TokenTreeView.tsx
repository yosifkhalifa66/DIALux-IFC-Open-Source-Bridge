import { useState } from 'react';
import { ChevronRightIcon, ChevronDownIcon, FileIcon } from 'lucide-react';

interface TokenTreeViewProps {
  columns?: Array<{
    key: string;
    label: string;
    width?: number;
  }>;
  data?: Array<Record<string, any>>;
  onSelect?: (item: Record<string, any>) => void;
  onExpand?: (item: Record<string, any>) => void;
  showIcons?: boolean;
}

export function TokenTreeView({
  columns = [{ key: 'name', label: 'Element', width: 220 }],
  data = [],
  onSelect,
  onExpand,
  showIcons = true,
}: TokenTreeViewProps) {
  const [expandedItems, setExpandedItems] = useState<Set<string>>(new Set());
  const [selectedItem, setSelectedItem] = useState<string | null>(null);

  const toggleExpand = (itemId: string) => {
    setExpandedItems(prev => {
      const next = new Set(prev);
      if (next.has(itemId)) next.delete(itemId);
      else next.add(itemId);
      return next;
    });
    if (onExpand) onExpand({ id: itemId, expanded: !expandedItems.has(itemId) });
  };

  const handleSelect = (item: Record<string, any>) => {
    setSelectedItem(item.id || item.name);
    if (onSelect) onSelect(item);
  };

  const renderItem = (item: Record<string, any>, level: number = 0) => {
    const itemId = item.id || item.name;
    const isExpanded = expandedItems.has(itemId);
    const hasChildren = item.children && item.children.length > 0;

    return (
      <div key={itemId}>
        <div
          className="flex items-center"
          style={{ paddingLeft: `${level * 20 + 8}px` }}
          onClick={() => handleSelect({ ...item, children: undefined })}
        >
          {showIcons && (
            <span className="w-5 flex-shrink-0 flex items-center justify-center">
              {item.icon || (hasChildren ? (isExpanded ? <ChevronDownIcon className="w-4 h-4 text-velvet-text-muted" /> : <ChevronRightIcon className="w-4 h-4 text-velvet-text-muted" />) : <FileIcon className="w-4 h-4 text-velvet-text-muted" />)}
            </span>
          )}
          <div
            className={`flex-1 flex items-center gap-2 px-2 py-1 rounded transition-colors ${
              selectedItem === item.id ? 'bg-dialux-primary/10 text-dialux-primary' : 'hover:bg-velvet-surface-hover'
            }`}
            onClick={(e) => {
              e.stopPropagation();
            }}
          >
            {item.icon && <span className="flex-shrink-0">{item.icon}</span>}
            <span className="truncate flex-1 text-sm">{item.name}</span>
            {columns.slice(1).map((col) => (
              <span key={col.key} className="text-velvet-text-muted text-xs truncate" style={{ width: col.width ? `${col.width}px` : 'auto' }}>
                {item[col.key] ?? '-'}
              </span>
            ))}
          </div>
          {hasChildren && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                toggleExpand(itemId);
              }}
              className="p-1 rounded hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
              aria-label={isExpanded ? 'Collapse' : 'Expand'}
            >
              {isExpanded ? <ChevronDownIcon className="w-4 h-4" /> : <ChevronRightIcon className="w-4 h-4" />}
            </button>
          )}
        </div>
        {isExpanded && hasChildren && (
          <div className="ml-4 border-l border-velvet-border/50 pl-2">
            {item.children.map((child: Record<string, any>) => renderItem(child, level + 1))}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="overflow-y-auto">
      {data?.map(item => renderItem(item))}
    </div>
  );
}

export default TokenTreeView;