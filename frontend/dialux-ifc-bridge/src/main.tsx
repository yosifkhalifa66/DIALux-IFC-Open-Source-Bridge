import React from 'react';
import ReactDOM from 'react-dom/client';
import { Toaster } from 'react-hot-toast';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
    <Toaster
      position="bottom-right"
      toastOptions={{
        duration: 4000,
        style: {
          background: 'var(--velvet-pane-5)',
          color: 'var(--velvet-fg)',
          border: '1px solid var(--velvet-fill-3)',
          borderRadius: 'var(--radius-lg)',
          boxShadow: '0 8px 24px rgba(0, 0, 0, 0.4)',
          padding: '12px 16px',
        },
        success: {
          iconTheme: {
            primary: '#10b981',
            secondary: '#0a080a',
          },
        },
        error: {
          iconTheme: {
            primary: '#ef4444',
            secondary: '#0a080a',
          },
        },
        loading: {
          iconTheme: {
            primary: '#06b6d4',
            secondary: '#0a080a',
          },
        },
      }}
    />
  </React.StrictMode>
);