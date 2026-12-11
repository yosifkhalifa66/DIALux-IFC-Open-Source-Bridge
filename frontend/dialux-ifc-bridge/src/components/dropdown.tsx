import React, { useState, useRef, useEffect } from 'react';
import { cn } from '../utils/cn';

interface DropdownOption {
  label: string;
  value: string;
  icon?: React.ReactNode;
}

interface DropdownProps {
  options: DropdownOption[];
  placeholder?: string;
  value?: string;
  onChange?: (value: string) => void;
  className?: string;
  disabled?: boolean;
  triggerClassName?: string;
  menuClassName?: string;
}

export function Dropdown({
  options,
  placeholder = 'Select...',
  value,
  onChange,
  className,
  disabled = false,
  triggerClassName,
  menuClassName,
}: DropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (triggerRef.current && !triggerRef.current.contains(event.target as Node) &&
          menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const selectedOption = options.find(opt => opt.value === value);

  return (
    <div className={cn('relative inline-block', className)}>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        onClick={() => !disabled && setIsOpen(!isOpen)}
        className={cn(
          'inline-flex items-center justify-between gap-2',
          'px-3 py-2',
          'bg-velvet-surface border border-velvet-border rounded-lg',
          'text-velvet-text placeholder-velvet-text-muted',
          'hover:bg-velvet-surface-hover focus:outline-none focus:ring-2 focus:ring-dialux-primary/20 focus:border-dialux-primary',
          'disabled:opacity-50 disabled:cursor-not-allowed',
          'transition-colors duration-200',
          triggerClassName
        )}
        aria-haspopup="listbox"
        aria-expanded={!disabled && true}
      >
        <span className="truncate flex-1 text-left">
          {selectedOption?.label || placeholder}
        </span>
        <svg className="w-4 h-4 text-velvet-text-muted flex-shrink-0 ml-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {isOpen && (
        <div
          ref={menuRef}
          className={cn(
            'absolute z-50 mt-1 min-w-full max-h-60 overflow-auto',
            'bg-velvet-bg-card border border-velvet-border rounded-lg shadow-velvet-3',
            'py-1',
            menuClassName
          )}
          role="listbox"
        >
          {options.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => {
                if (onChange) onChange(option.value);
              }}
              className={cn(
                'w-full px-3 py-2 text-left',
                'text-velvet-text hover:bg-velvet-surface-hover',
                'focus:outline-none focus:bg-velvet-surface-hover',
                'disabled:opacity-50 disabled:cursor-not-allowed'
              )}
              role="option"
              aria-selected={value === option.value}
              disabled={disabled}
            >
              <div className="flex items-center gap-2">
                {option.icon && <span className="flex-shrink-0">{option.icon}</span>}
                <span className="truncate">{option.label}</span>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default Dropdown;