import React from 'react';
import { cn } from '../utils/cn';

interface TokenEntryProps extends React.InputHTMLAttributes<HTMLInputElement> {
  placeholder?: string;
}

export function TokenEntry({
  placeholder,
  className,
  ...props
}: TokenEntryProps) {
  return (
    <input
      className={cn(
        'w-full px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg',
        'text-velvet-text placeholder-velvet-text-muted',
        'focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        placeholder && 'placeholder-velvet-text-muted'
      )}
      placeholder={placeholder}
      {...props}
    />
  );
}

interface TokenComboBoxProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  placeholder?: string;
  options: Array<{ value: string; label: string }>;
}

export function TokenComboBox({
  placeholder,
  options,
  className,
  ...props
}: TokenComboBoxProps) {
  return (
    <select
      className={cn(
        'w-full px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg',
        'text-velvet-text placeholder-velvet-text-muted',
        'focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary',
        'disabled:opacity-50 disabled:cursor-not-allowed'
      )}
      {...props}
    >
      {placeholder && <option value="" disabled>{placeholder}</option>}
      {options.map((opt) => (
        <option key={opt.value} value={opt.value}>
          {opt.label}
        </option>
      ))}
    </select>
  );
}

export interface TokenTextAreaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  placeholder?: string;
}

export function TokenTextArea({
  placeholder,
  className,
  ...props
}: TokenTextAreaProps) {
  return (
    <textarea
      className={cn(
        'w-full px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg',
        'text-velvet-text placeholder-velvet-text-muted',
        'focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        'resize-y min-h-[80px]'
      )}
      placeholder={placeholder}
      {...props}
    />
  );
}

interface TokenSpinboxProps {
  min?: number;
  max?: number;
  step?: number;
  value: number;
  onChange: (value: number) => void;
  className?: string;
}

export function TokenSpinbox({
  min = 0,
  max = 100,
  step = 1,
  value,
  onChange,
  className,
}: TokenSpinboxProps) {
  return (
    <div className={cn('flex items-center gap-2', className)}>
      <button
        onClick={() => onChange(Math.max(min, value - 1))}
        className="w-8 h-8 rounded-lg bg-velvet-surface hover:bg-velvet-surface-hover border border-velvet-border flex items-center justify-center text-velvet-text"
        aria-label="Decrease"
      >
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 12H4" />
        </svg>
      </button>
      <input
        type="number"
        value={value}
        onChange={(e) => onChange(Math.max(min, Math.min(max, parseFloat(e.target.value) || 0)))}
        className="w-24 px-3 py-2 bg-velvet-surface border border-velvet-border rounded-lg text-velvet-text text-center focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary"
        min={min}
        max={max}
        step={step}
      />
      <button
        onClick={() => onChange(Math.min(max, value + 1))}
        className="w-8 h-8 rounded-lg bg-velvet-surface hover:bg-velvet-surface-hover border border-velvet-border flex items-center justify-center text-velvet-text"
        aria-label="Increase"
      >
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
        </svg>
      </button>
    </div>
  );
}