import { useState, useMemo } from 'react';
import { cn } from '../utils/cn';

interface TokenTableProps {
  columns: Array<{
    key: string;
    label: string;
    width?: number;
    sortable?: boolean;
    anchor?: 'left' | 'center' | 'right';
  }>;
  data: Array<Record<string, any>>;
  onSelect?: (row: Record<string, any>) => void;
  onDoubleClick?: (row: Record<string, any>) => void;
  sortable?: boolean;
  selectable?: boolean;
  className?: string;
}

export function TokenTable({
  columns = [],
  data = [],
  onSelect,
  onDoubleClick,
  sortable = true,
  selectable = true,
  className,
}: TokenTableProps) {
  const [sortColumn, setSortColumn] = useState<string | null>(null);
  const [sortAscending, setSortAscending] = useState(true);

  const handleSort = (columnKey: string) => {
    if (!sortable) return;
    if (sortColumn === columnKey) {
      setSortAscending(!sortAscending);
    } else {
      setSortColumn(columnKey);
      setSortAscending(true);
    }
  };

  const handleSelect = (row: Record<string, any>) => {
    if (!selectable) return;
    if (onSelect) onSelect(row);
  };

  const handleDoubleClick = (row: Record<string, any>) => {
    if (onDoubleClick) onDoubleClick(row);
  };

  // Sort data
  const sortedData = useMemo(() => {
    if (!sortColumn) return data;
    return [...data].sort((a, b) => {
      const aVal = a[sortColumn];
      const bVal = b[sortColumn];
      if (aVal === bVal) return 0;
      const comparison = aVal < bVal ? -1 : 1;
      return sortAscending ? comparison : -comparison;
    });
  }, [data, sortColumn, sortAscending]);

  return (
    <div className={cn('overflow-hidden', className)}>
      {/* Header */}
      <div className="bg-velvet-surface border-b border-velvet-border">
        {columns.map((col) => (
          <div
            key={col.key}
            className={cn(
              'px-4 py-3 font-semibold text-velvet-text-secondary text-sm',
              'truncate',
              sortable && col.sortable && 'cursor-pointer hover:text-velvet-text',
              col.anchor === 'center' && 'text-center',
              col.anchor === 'right' && 'text-right'
            )}
            style={{ width: col.width ? `${col.width}px` : 'auto', minWidth: col.width ? `${col.width}px` : 'auto' }}
            onClick={() => col.sortable && handleSort(col.key)}
          >
            <span className="flex items-center gap-1">
              {col.label}
              {sortable && col.sortable && (
                <span className="ml-1">
                  {sortColumn === col.key ? (sortAscending ? '▲' : '▼') : '↕'}
                </span>
              )}
            </span>
          </div>
        ))}
      </div>
      {/* Body */}
      <div className="overflow-y-auto max-h-[400px]">
        {sortedData.map((row, rowIndex) => (
          <div
            key={row.id || rowIndex}
            className="border-b border-velvet-border/50 last:border-0 hover:bg-velvet-surface-hover transition-colors cursor-pointer"
            onClick={() => handleSelect(row)}
            onDoubleClick={() => handleDoubleClick(row)}
          >
            {columns.map((col) => (
              <div
                key={col.key}
                className="px-4 py-3 truncate"
                style={{ width: col.width ? `${col.width}px` : 'auto', minWidth: col.width ? `${col.width}px` : 'auto' }}
              >
                {(() => {
                  const value = row[col.key];
                  if (value === undefined || value === null) return '-';
                  if (typeof value === 'number') return value.toLocaleString();
                  return String(value);
                })()}
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export default TokenTable;