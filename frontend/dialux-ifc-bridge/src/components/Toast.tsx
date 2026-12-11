import { useState, useEffect } from 'react';

interface Toast {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message?: string;
  duration?: number;
}

const toasts: Map<string, Toast> = new Map();
let listeners: Set<() => void> = new Set();
let container: HTMLDivElement | null = null;

function notifyListeners() {
  listeners.forEach(listener => listener());
}

function createToast(type: Toast['type'], title: string, message?: string, duration = 4000): string {
  const id = Math.random().toString(36).substring(2, 9);
  const toast: Toast = { id, type, title, message, duration };
  toasts.set(id, { ...toast, duration });
  notifyListeners();

  if (duration > 0) {
    setTimeout(() => {
      dismiss(id);
    }, duration);
  }
  return id;
}

function dismiss(id: string) {
  toasts.delete(id);
  notifyListeners();
}

export function initializeToasts() {
  if (container) return;
  container = document.createElement('div');
  container.style.cssText = `
    position: fixed;
    bottom: 24px;
    right: 24px;
    z-index: 9999;
    display: flex;
    flex-direction: column;
    gap: 8px;
    pointer-events: none;
    max-width: 400px;
  `;
  container.style.setProperty('position', 'fixed', 'important');
  document.body.appendChild(container);
}

export const toastManager = {
  success: (title: string, message?: string, duration?: number) =>
    createToast('success', title, message, duration),
  error: (title: string, message?: string, duration?: number) =>
    createToast('error', title, message, duration),
  warning: (title: string, message?: string, duration?: number) =>
    createToast('warning', title, message, duration),
  info: (title: string, message?: string, duration?: number) =>
    createToast('info', title, message, duration),
  dismiss,
};

function ToastItem({ toast }: { toast: Toast }) {
  const icons = {
    success: (
      <svg className="w-5 h-5 text-success-text" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
      </svg>
    ),
    error: (
      <svg className="w-5 h-5 text-error-text" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
      </svg>
    ),
    warning: (
      <svg className="w-5 h-5 text-warning-text" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
      </svg>
    ),
    info: (
      <svg className="w-5 h-5 text-info-text" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  };

  return (
    <div
      className={
        'flex items-start gap-3 p-4 rounded-xl border transition-all duration-300 animate-in slide-in-from-right duration-300 ' +
        {
          success: 'bg-success-subtle border-success/20 text-success-text',
          error: 'bg-error-subtle border-error/20 text-error-text',
          warning: 'bg-warning-subtle border-warning/20 text-warning-text',
          info: 'bg-info-subtle border-info/20 text-info-text',
        }[toast.type]
      }
      style={{ pointerEvents: 'auto' }}
    >
      <div className="flex-shrink-0 mt-0.5">
        {icons[toast.type]}
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-medium text-velvet-text">{toast.title}</p>
        {toast.message && (
          <p className="text-velvet-text-secondary text-sm mt-1">{toast.message}</p>
        )}
      </div>
      <button
        onClick={() => dismiss(toast.id)}
        className="flex-shrink-0 p-1 rounded-lg hover:bg-velvet-surface-hover transition-colors text-velvet-text-muted hover:text-velvet-text"
        aria-label="Dismiss"
      >
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>
  );
}

export function ToastContainer() {
  const [toastsMap, setToastsMap] = useState<Map<string, Toast>>(new Map());

  useEffect(() => {
    const interval = setInterval(() => {
      setToastsMap(new Map(toasts));
    }, 100);
    return () => clearInterval(interval);
  }, []);

  return (
    <div
      className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 max-w-sm pointer-events-none"
      style={{ pointerEvents: 'none' }}
    >
      {Array.from(toastsMap.values()).map(toast => (
        <div key={toast.id} style={{ pointerEvents: 'auto' }}>
          <ToastItem toast={toast} />
        </div>
      ))}
    </div>
  );
}

export function getToastManager() {
  return toastManager;
}

export { toastManager as ToastManager };