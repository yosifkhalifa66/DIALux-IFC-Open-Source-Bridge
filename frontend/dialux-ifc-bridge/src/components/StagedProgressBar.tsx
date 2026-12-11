import React from 'react';
import { cn } from '../utils/cn';

interface StagedProgressBarProps {
  stages: Array<{
    id: string;
    label: string;
    icon?: React.ReactNode;
  }>;
  currentStage: string;
  progress: number;
  currentOperation?: string;
  className?: string;
}

const stageColors = {
  pending: {
    bg: 'bg-velvet-surface',
    text: 'text-velvet-text-muted',
    border: 'border-velvet-border',
  },
  current: {
    bg: 'bg-dialux-primary/10',
    text: 'text-dialux-primary',
    border: 'border-dialux-primary/20',
  },
  completed: {
    bg: 'bg-success-subtle',
    text: 'text-success-text',
    border: 'border-success/20',
  },
  error: {
    bg: 'bg-error-subtle',
    text: 'text-error-text',
    border: 'border-error/20',
  },
};

export function StagedProgressBar({
  stages,
  currentStage,
  progress,
  currentOperation,
  className,
}: StagedProgressBarProps) {
  const currentStageIndex = stages.findIndex((s) => s.id === currentStage);

  return (
    <div className={cn('w-full', className)}>
      {/* Stage Indicators */}
      <div className="flex items-center gap-2 mb-3">
        {stages.map((stage, index) => {
          const isCurrent = stage.id === currentStage;
          const isCompleted = currentStageIndex > index;
          const status = isCompleted ? 'completed' : isCurrent ? 'current' : 'pending';

          return (
            <div key={stage.id} className="flex flex-col items-center gap-1 flex-1">
              <div
                className={cn(
                  'flex items-center justify-center w-8 h-8 rounded-full border-2 transition-all duration-300',
                  stageColors[status].bg,
                  stageColors[status].text,
                  stageColors[status].border
                )}
              >
                {stage.icon || <span className="text-xs font-semibold">{stage.label.charAt(0)}</span>}
              </div>
              <span className={cn(
                'text-xs font-medium transition-colors',
                stageColors[status].text
              )}>
                {stage.label}
              </span>
            </div>
          );
        })}
      </div>

      {/* Progress Bar */}
      <div className="relative h-2 bg-velvet-surface rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-dialux-primary to-dialux-primary-hover rounded-full transition-all duration-300 ease-out"
          style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
        />
      </div>

      {/* Progress Text */}
      <div className="flex justify-between mt-2 text-xs text-velvet-text-muted">
        <span>{Math.round(progress)}%</span>
        <span>{currentOperation || 'Processing...'}</span>
      </div>
    </div>
  );
}

export default StagedProgressBar;