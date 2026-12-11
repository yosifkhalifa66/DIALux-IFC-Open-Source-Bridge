import React from 'react';
import { cn } from '../utils/cn';

interface TokenCardProps extends React.HTMLAttributes<HTMLDivElement> {
  elevated?: boolean;
  padded?: boolean;
  interactive?: boolean;
  onClick?: () => void;
}

export function TokenCard({
  children,
  elevated = true,
  padded = true,
  interactive = false,
  onClick,
  className,
  ...props
}: TokenCardProps) {
  return (
    <div
      className={cn(
        'rounded-xl transition-all duration-200',
        'bg-velvet-bg-card border border-velvet-border',
        elevated && 'shadow-velvet-card hover:shadow-velvet-card-hover',
        padded && 'p-6',
        interactive && 'cursor-pointer hover:border-dialux-primary/50 hover:bg-dialux-primary/5 transition-all duration-300',
        onClick && 'cursor-pointer',
        className
      )}
      onClick={onClick}
      {...props}
    >
      {padded ? (
        <div className="w-full">{children}</div>
      ) : (
        children
      )}
    </div>
  );
}

export function TokenPanel({
  children,
  padded = true,
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { padded?: boolean }) {
  return (
    <div
      className={cn(
        'rounded-lg border border-velvet-border-subtle',
        'bg-velvet-surface',
        padded && 'p-4',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export default TokenCard;