import { cn } from '../utils/cn';

interface StatusBadgeProps {
  status: 'success' | 'warning' | 'error' | 'info' | 'assumed' | 'derived' | 'measured' | 'pending' | 'running' | 'idle';
  text?: string;
  size?: 'sm' | 'md';
  className?: string;
}

const statusLabels: Record<string, string> = {
  success: 'Success',
  warning: 'Warning',
  error: 'Error',
  info: 'Info',
  assumed: 'Assumed',
  derived: 'Derived',
  measured: 'Measured',
  pending: 'Pending',
  running: 'Running',
  idle: 'Idle',
};

const statusStyles: Record<string, string> = {
  success: 'bg-success-subtle text-success-text border-success/20',
  warning: 'bg-warning-subtle text-warning-text border-warning/20',
  error: 'bg-error-subtle text-error-text border-error/20',
  info: 'bg-info-subtle text-info-text border-info/20',
  assumed: 'bg-assumed-subtle text-assumed-text border-assumed/20',
  derived: 'bg-derived-subtle text-derived-text border-derived/20',
  measured: 'bg-measured-subtle text-measured-text border-measured/20',
  pending: 'bg-velvet-surface text-velvet-text-muted border-velvet-border',
  running: 'bg-dialux-primary/10 text-dialux-primary border-dialux-primary/20',
  idle: 'bg-velvet-surface text-velvet-text-muted border-velvet-border',
};

export function StatusBadge({ status, text, size = 'md', className }: StatusBadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold uppercase tracking-wider transition-all duration-200 border',
        statusStyles[status],
        size === 'sm' && 'px-2 py-0.5 text-[10px]',
        size === 'md' && 'px-3 py-1 text-xs',
        className
      )}
    >
      <span>{text || statusLabels[status]}</span>
    </span>
  );
}

export default StatusBadge;