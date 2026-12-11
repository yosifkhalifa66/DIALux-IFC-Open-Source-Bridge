import { useState, useEffect } from 'react';
import { Header } from './components/Header';
import { Sidebar } from './components/Sidebar';
import { Workspace } from './components/Workspace';
import { PropertiesPanel } from './components/PropertiesPanel';
import { StatusBar } from './components/StatusBar';
import { useAppStore } from './store/useAppStore';
import { initializeTheme } from './utils/theme';

function App() {
  const {
    sidebarCollapsed,
    toggleSidebar,
    propsCollapsed,
    toggleProps,
    selectedFile,
    workflowMode,
    isProcessing,
    currentStage,
    stages,
    progress,
    currentOperation,
    lastResult,
  } = useAppStore();
  const [isInitialized, setIsInitialized] = useState(false);

  useEffect(() => {
    initializeTheme('dark');
    setIsInitialized(true);
  }, []);

  if (!isInitialized) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-velvet-bg">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 rounded-full border-4 border-dialux-primary border-t-transparent animate-spin" />
          <p className="text-velvet-text-secondary">Initializing DIALux IFC Bridge...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-velvet-bg text-velvet-text font-ui antialiased">
      <Header onToggleSidebar={toggleSidebar} sidebarCollapsed={sidebarCollapsed} />
      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          collapsed={sidebarCollapsed}
          onToggle={toggleSidebar}
        />
        <main className="flex-1 flex flex-col overflow-hidden">
          <Workspace
            onFileDrop={() => {}}
            selectedFile={selectedFile}
            workflowMode={workflowMode || 'ifc'}
            isProcessing={isProcessing}
            currentStage={currentStage}
            stages={stages}
            progress={progress}
            currentOperation={currentOperation}
            lastResult={lastResult}
            onRunCalculation={() => {}}
            onOpenFolder={() => {}}
            onCopyToClipboard={() => {}}
          />
        </main>
        <PropertiesPanel
          collapsed={propsCollapsed}
          onToggle={toggleProps}
        />
      </div>
      <StatusBar />
    </div>
  );
}

export default App;