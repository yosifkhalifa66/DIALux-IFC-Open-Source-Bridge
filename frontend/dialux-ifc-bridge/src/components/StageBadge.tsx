import React from 'react';
import { cn } from '../utils/cn';

interface StageBadgeProps {
  stage: 'ifc' | 'sim' | 'native' | 'lighting' | 'results' | 'idle';
  icon?: React.ReactNode;
  className?: string;
}

const stageConfig = {
  ifc: { label: 'IFC', color: 'dialux-primary', icon: 'BOX' },
  sim: { label: 'SIM', color: 'dialux-primary', icon: 'LINK' },
  native: { label: 'NATIVE', color: 'dialux-primary', icon: 'BUILDING' },
  lighting: { label: 'LIGHTING', color: 'warning', icon: 'SUN' },
  results: { label: 'RESULTS', color: 'success', icon: 'CHART' },
  idle: { label: 'IDLE', color: 'assumed', icon: 'PAUSE' },
} as const;

interface StageBadgeProps {
  stage: 'ifc' | 'sim' | 'native' | 'lighting' | 'results' | 'idle';
  icon?: React.ReactNode;
  className?: string;
}

export function StageBadge({ stage, icon, className }: StageBadgeProps) {
  const config = stageConfig[stage];
  const colorClasses = {
    'dialux-primary': 'bg-dialux-primary/10 text-dialux-primary border-dialux-primary/20',
    success: 'bg-success-subtle text-success-text border-success/20',
    warning: 'bg-warning-subtle text-warning-text border-warning/20',
    error: 'bg-error-subtle text-error-text border-error/20',
    info: 'bg-info-subtle text-info-text border-info/20',
    assumed: 'bg-assumed-subtle text-assumed-text border-assumed/20',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold uppercase tracking-wider transition-all duration-200',
        colorClasses[config.color],
        'border',
        className
      )}
    >
      {icon || <span aria-hidden="true">[BOX]</span>}
      <span>{config.label}</span>
    </span>
  );
}

export default StageBadge;