import React from 'react';
import { cn } from '../utils/cn';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  icon?: React.ReactNode;
  iconPosition?: 'left' | 'right';
  fullWidth?: boolean;
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  icon,
  iconPosition = 'left',
  fullWidth = false,
  className,
  disabled,
  ...props
}: ButtonProps) {
  const baseStyles = 'inline-flex items-center justify-center font-medium transition-all duration-200 rounded-lg font-medium focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-velvet-bg-deep disabled:opacity-50 disabled:cursor-not-allowed';

  const variantStyles = {
    primary: 'bg-dialux-primary text-velvet-text-inverse hover:bg-dialux-primary-hover active:bg-dialux-primary-pressed shadow-sm',
    secondary: 'bg-velvet-surface border border-velvet-border text-velvet-text hover:bg-velvet-surface-hover',
    ghost: 'bg-transparent hover:bg-velvet-surface-hover text-velvet-text',
    danger: 'bg-error text-error-text hover:bg-error/90',
    outline: 'border border-velvet-border bg-transparent hover:bg-velvet-surface-hover text-velvet-text',
  };

  const sizeStyles = {
    sm: 'px-3 py-1.5 text-xs gap-1.5',
    md: 'px-4 py-2 text-sm gap-2',
    lg: 'px-6 py-3 text-base gap-2.5',
  };

  const widthStyles = fullWidth ? 'w-full' : '';

  return (
    <button
      className={cn(
        baseStyles,
        variantStyles[variant],
        sizeStyles[size],
        widthStyles,
        className
      )}
      disabled={disabled || loading}
      aria-busy={loading}
      aria-disabled={disabled || loading}
      {...props}
    >
      {loading && (
        <svg
          className="animate-spin h-4 w-4"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
          />
        </svg>
      )}
      {icon && iconPosition === 'left' && !loading && (
        <span className="flex-shrink-0" aria-hidden="true">{icon}</span>
      )}
      <span className="truncate">{children}</span>
      {icon && iconPosition === 'right' && !loading && (
        <span className="flex-shrink-0 ml-1" aria-hidden="true">{icon}</span>
      )}
    </button>
  );
}

export interface PrimaryButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
  icon?: React.ReactNode;
  fullWidth?: boolean;
}

export function PrimaryButton({
  children,
  size = 'md',
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: PrimaryButtonProps) {
  return (
    <Button
      variant="primary"
      size={size}
      loading={loading}
      icon={icon}
      className={cn('shadow-sm')}
      disabled={disabled}
      {...props}
    >
      {children}
    </Button>
  );
}

export function SecondaryButton({
  children,
  size = 'md',
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: PrimaryButtonProps) {
  return (
    <Button
      variant="secondary"
      size={size}
      loading={loading}
      icon={icon}
      className={cn()}
      disabled={disabled}
      {...props}
    >
      {children}
    </Button>
  );
}

export function GhostButton({
  children,
  size = 'md',
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: PrimaryButtonProps) {
  return (
    <Button
      variant="ghost"
      size={size}
      loading={loading}
      icon={icon}
      className={cn()}
      disabled={disabled}
      {...props}
    >
      {children}
    </Button>
  );
}

export function DangerButton({
  children,
  size = 'md',
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: PrimaryButtonProps) {
  return (
    <Button
      variant="danger"
      size={size}
      loading={loading}
      icon={icon}
      className={cn()}
      disabled={disabled}
      {...props}
    >
      {children}
    </Button>
  );
}

export function OutlineButton({
  children,
  size = 'md',
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: PrimaryButtonProps) {
  return (
    <Button
      variant="outline"
      size={size}
      loading={loading}
      icon={icon}
      className={cn()}
      disabled={disabled}
      {...props}
    >
      {children}
    </Button>
  );
}

export default Button;