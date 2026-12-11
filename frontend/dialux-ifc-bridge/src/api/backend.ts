export interface FileInfo {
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

export interface IFCSummary {
  projectName: string;
  authoringApp: string;
  schema: string;
  detectedUnit: string;
  unitScaleToMeters: number;
  totalElements: number;
  rooms: number;
  storeys: number;
  categoryCounts: Record<string, number>;
  storeyDetails: Array<{
    name: string;
    elevation: number;
    elevationDefined: boolean;
  }>;
}

export interface ProcessingStages {
  stages: Array<{
    id: string;
    label: string;
    status: 'pending' | 'current' | 'completed' | 'error';
    progress?: number;
  }>;
  currentStage: string;
  progress: number;
  currentOperation: string;
}

class BackendAPI {
  private baseUrl: string;

  constructor() {
    this.baseUrl = (import.meta as any).env?.DEV ? 'http://localhost:8765' : 'tauri://local';
  }

  async checkHealth(): Promise<boolean> {
    try {
      const response = await fetch(`${this.baseUrl}/health`);
      return response.ok;
    } catch {
      return false;
    }
  }

  async startPythonBackend(): Promise<boolean> {
    try {
      if (typeof window !== 'undefined' && (window as any).__TAURI__) {
        const { invoke } = await import('@tauri-apps/api/core');
        return await invoke('start_python_backend');
      }
      return true;
    } catch {
      return false;
    }
  }

  async loadIFC(filePath: string): Promise<IFCSummary> {
    const response = await fetch(`${this.baseUrl}/api/ifc/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filePath }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to load IFC');
    }
    return response.json();
  }

  async loadCAD(filePath: string, options: {
    sourceUnit: string;
    roomHeight: number;
    workplane: number;
    layerProfile: string;
    useImprovedDetector: boolean;
    overrideUnit?: string;
  }): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/cad/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filePath, options }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to load CAD');
    }
    return response.json();
  }

  async loadEVO(filePath: string): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/evo/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filePath }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to load EVO');
    }
    return response.json();
  }

  async exportIFC(options: {
    filePath: string;
    outputDir: string;
    categories: string[];
    storeys: string[];
    outputUnit: string;
    grouping: string;
    includeSpaces: boolean;
    includeCurtainWalls: boolean;
    includeNativeGeometry: boolean;
    preserveNames: boolean;
    rebaseOrigin: boolean;
    roomDefaults: Record<string, number>;
  }): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/ifc/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(options),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to export IFC');
    }
    return response.json();
  }

  async exportCAD(options: {
    filePath: string;
    outputPath: string;
    categories: string[];
    storeys: string[];
    targetUnit: string;
    coordinateTransform?: any;
  }): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/cad/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(options),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to export CAD');
    }
    return response.json();
  }

  async exportDXF(options: {
    filePath: string;
    outputPath: string;
    categories: string[];
    storeys: string[];
    targetUnit: string;
    coordinateTransform?: any;
  }): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/dxf/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(options),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Failed to export DXF');
    }
    return response.json();
  }

  async checkEnvironment(): Promise<{
    dialuxAvailable: boolean;
    dialuxPath?: string;
    pythonAvailable: boolean;
    pythonVersion?: string;
    ifcopenshellAvailable: boolean;
  }> {
    try {
      const response = await fetch(`${this.baseUrl}/api/env/check`);
      return response.json();
    } catch {
      return {
        dialuxAvailable: false,
        pythonAvailable: false,
        ifcopenshellAvailable: false,
      };
    }
  }

  async getDALUXStatus(): Promise<{
    connected: boolean;
    running: boolean;
    installed: boolean;
    installPath?: string;
    version?: string;
  }> {
    try {
      const response = await fetch(`${this.baseUrl}/api/dialux/status`);
      return response.json();
    } catch {
      return { connected: false, running: false, installed: false };
    }
  }

  async pickFile(_types: string[]): Promise<string | null> {
    try {
      if (typeof window !== 'undefined' && (window as any).__TAURI__) {
        const { open } = await import('@tauri-apps/plugin-dialog');
        const result = await open({
          multiple: false,
          filters: [{ name: 'Supported Files', extensions: ['ifc', 'dwg', 'dxf', 'evo'] }],
        });
        return result || null;
      }
      return null;
    } catch {
      return null;
    }
  }

  async pickDirectory(): Promise<string | null> {
    try {
      if (typeof window !== 'undefined' && (window as any).__TAURI__) {
        const { open } = await import('@tauri-apps/plugin-dialog');
        const result = await open({ directory: true });
        return result || null;
      }
      return null;
    } catch {
      return null;
    }
  }

  async openFolder(path: string): Promise<void> {
    if (typeof window !== 'undefined' && (window as any).__TAURI__) {
      try {
        const openerModule = await import('@tauri-apps/plugin-opener').catch(() => null);
        if (openerModule) {
          const opener = openerModule as any;
          if (typeof opener.open === 'function') {
            await opener.open(path);
          } else if (typeof opener.default === 'function') {
            await opener.default(path);
          }
        }
      } catch {
        // Plugin not available or API changed
      }
    }
  }

  async copyToClipboard(paths: string[]): Promise<void> {
    try {
      if (typeof window !== 'undefined' && (window as any).__TAURI__) {
        try {
          // Dynamic import with error handling for optional plugin
          // Using Function constructor to avoid TypeScript module resolution
          const importFunc = new Function('return import("@tauri-apps/plugin-clipboard-manager")');
          const clipboardModule = await importFunc().catch(() => null);
          if (clipboardModule) {
            const clipboard = clipboardModule as any;
            if (typeof clipboard.copy === 'function') {
              await clipboard.copy({ files: paths });
            }
          }
        } catch {
          // Plugin not available
        }
      } else {
        // Web fallback - create ClipboardItems from files
        const items: ClipboardItem[] = [];
        for (const filePath of paths) {
          try {
            const response = await fetch(filePath);
            const blob = await response.blob();
            items.push(new ClipboardItem({ [blob.type]: Promise.resolve(blob) }));
          } catch {
            // Skip files that can't be fetched
          }
        }
        if (items.length > 0) {
          await navigator.clipboard.write(items);
        }
      }
    } catch (error) {
      console.error('Failed to copy to clipboard:', error);
    }
  }

  async getSettings(): Promise<any> {
    const response = await fetch(`${this.baseUrl}/api/settings`);
    return response.json();
  }

  async saveSettings(settings: any): Promise<void> {
    await fetch(`${this.baseUrl}/api/settings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings),
    });
  }

  async getLogs(limit = 100): Promise<string[]> {
    const response = await fetch(`${this.baseUrl}/api/logs?limit=${limit}`);
    return response.json();
  }

  async exportDebugInfo(filePath?: string): Promise<string> {
    const response = await fetch(`${this.baseUrl}/api/debug/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filePath }),
    });
    return response.json();
  }
}

export const backendAPI = new BackendAPI();
export default backendAPI;