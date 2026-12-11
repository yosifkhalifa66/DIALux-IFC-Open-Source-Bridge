import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface FileInfo {
  path: string;
  name: string;
  type: 'ifc' | 'dwg' | 'dxf' | 'evo';
  size: number;
}

export interface ProcessingStage {
  id: string;
  label: string;
  status: 'pending' | 'current' | 'completed' | 'error';
  progress?: number;
}

export interface ProcessingResult {
  success: boolean;
  outputPath?: string;
  error?: string;
  warnings?: string[];
  nativeResult?: any;
}

export interface AppState {
  // UI State
  sidebarCollapsed: boolean;
  propsCollapsed: boolean;
  theme: 'dark' | 'light';

  // File State
  selectedFile: FileInfo | null;
  workflowMode: 'ifc' | 'cad' | null;

  // Processing State
  isProcessing: boolean;
  currentStage: string;
  stages: ProcessingStage[];
  progress: number;
  currentOperation: string;
  cancelRequested: boolean;

  // Results
  lastResult: ProcessingResult | null;

  // Settings
  settings: {
    autoOpenResult: boolean;
    showTooltips: boolean;
    enableAnimations: boolean;
    logLevel: 'debug' | 'info' | 'warn' | 'error';
  };

  // Actions
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleSidebar: () => void;
  setPropsCollapsed: (collapsed: boolean) => void;
  toggleProps: () => void;
  setTheme: (theme: 'dark' | 'light') => void;
  toggleTheme: () => void;
  setSelectedFile: (file: FileInfo | null) => void;
  setWorkflowMode: (mode: 'ifc' | 'cad' | null) => void;
  startProcessing: (stages: ProcessingStage[]) => void;
  updateStage: (stageId: string, status: ProcessingStage['status'], progress?: number) => void;
  setProgress: (progress: number) => void;
  setCurrentOperation: (operation: string) => void;
  setCancelRequested: (cancelled: boolean) => void;
  finishProcessing: (result: ProcessingResult) => void;
  resetProcessing: () => void;
  updateSettings: (settings: Partial<AppState['settings']>) => void;
}

const initialStages: ProcessingStage[] = [
  { id: 'ifc', label: 'IFC', status: 'pending' },
  { id: 'sim', label: 'SIM', status: 'pending' },
  { id: 'native', label: 'NATIVE', status: 'pending' },
  { id: 'lighting', label: 'LIGHTING', status: 'pending' },
  { id: 'results', label: 'RESULTS', status: 'pending' },
];

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      // UI State
      sidebarCollapsed: false,
      propsCollapsed: false,
      theme: 'dark',

      // File State
      selectedFile: null,
      workflowMode: null,

      // Processing State
      isProcessing: false,
      currentStage: '',
      stages: initialStages,
      progress: 0,
      currentOperation: '',
      cancelRequested: false,

      // Results
      lastResult: null,

      // Settings
      settings: {
        autoOpenResult: true,
        showTooltips: true,
        enableAnimations: true,
        logLevel: 'info',
      },

      // Actions
      setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),
      toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
      setPropsCollapsed: (collapsed) => set({ propsCollapsed: collapsed }),
      toggleProps: () => set((state) => ({ propsCollapsed: !state.propsCollapsed })),
      setTheme: (theme) => {
        document.documentElement.classList.toggle('dark', theme === 'dark');
        set({ theme });
      },
      toggleTheme: () => set((state) => {
        const newTheme = state.theme === 'dark' ? 'light' : 'dark';
        document.documentElement.classList.toggle('dark', newTheme === 'dark');
        return { theme: newTheme };
      }),

      setSelectedFile: (file) => set({ selectedFile: file }),
      setWorkflowMode: (mode) => set({ workflowMode: mode }),

      startProcessing: (stages) =>
        set({
          isProcessing: true,
          stages: stages.map((s, i) => ({ ...s, status: i === 0 ? 'current' : 'pending' })),
          currentStage: stages[0]?.id || '',
          progress: 0,
          currentOperation: 'Initializing...',
          cancelRequested: false,
        }),

      updateStage: (stageId, status, progress) =>
        set((state) => {
          const stages = state.stages.map((s) =>
            s.id === stageId ? { ...s, status, progress } : s
          );
          const currentIndex = stages.findIndex((s) => s.id === stageId);
          return {
            stages,
            currentStage: status === 'current' ? stageId : state.currentStage,
            progress: status === 'completed'
              ? ((currentIndex + 1) / state.stages.length) * 100
              : state.progress,
          };
        }),

      setProgress: (progress) => set({ progress }),
      setCurrentOperation: (operation) => set({ currentOperation: operation }),
      setCancelRequested: (cancelled) => set({ cancelRequested: cancelled }),

      finishProcessing: (result) =>
        set({
          isProcessing: false,
          lastResult: result,
          progress: result.success ? 100 : 0,
          stages: get().stages.map((s) => ({ ...s, status: result.success ? 'completed' : s.status === 'current' ? 'error' : s.status })),
        }),

      resetProcessing: () =>
        set({
          isProcessing: false,
          currentStage: '',
          stages: initialStages,
          progress: 0,
          currentOperation: '',
          cancelRequested: false,
        }),

      updateSettings: (settings) =>
        set((state) => ({
          settings: { ...state.settings, ...settings },
        })),
    }),
    {
      name: 'dialux-ifc-bridge-settings',
      partialize: (state) => ({
        sidebarCollapsed: state.sidebarCollapsed,
        propsCollapsed: state.propsCollapsed,
        theme: state.theme,
        settings: state.settings,
      }),
    }
  )
);