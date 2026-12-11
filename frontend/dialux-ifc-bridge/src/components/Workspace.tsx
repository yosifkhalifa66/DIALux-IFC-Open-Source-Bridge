interface WorkspaceProps {
  onFileDrop: (file: File) => void;
  selectedFile: any;
  workflowMode: string;
  isProcessing: boolean;
  currentStage: string;
  stages: any[];
  progress: number;
  currentOperation: string;
  lastResult: any;
  onRunCalculation: () => void;
  onOpenFolder: () => void;
  onCopyToClipboard: () => void;
}

export function Workspace(_props: WorkspaceProps) {
  return (
    <div className="flex-1 flex flex-col p-8">
      <div className="text-center mb-8">
        <h1 className="text-3xl font-bold text-velvet-text mb-2">
          Import IFC or CAD File
        </h1>
        <p className="text-velvet-text-secondary text-lg">
          Drag &amp; drop an IFC, DWG, DXF, or EVO file here
        </p>
      </div>
      <div className="flex-1 flex items-center justify-center">
        <div className="rounded-xl border-2 border-velvet-border bg-velvet-surface p-8 max-w-2xl w-full">
          <div className="text-center">
            <svg className="mx-auto mb-4 w-12 h-12 text-velvet-text-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a5 5 0 0110 0v2a3 3 0 01-10 0v-2z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9-5-9-5-9 5 9 5z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9 5-9 5-9-5 9-5z" />
            </svg>
            <p className="text-velvet-text-secondary text-lg mb-2">Drag &amp; drop files here, or click to browse</p>
            <p className="text-velvet-text-muted text-sm">Supported: .ifc, .dwg, .dxf, .evo</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Workspace;