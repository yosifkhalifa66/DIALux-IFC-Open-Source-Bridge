export function StatusBar() {

  return (
    <footer className="h-8 bg-velvet-bg-elevate border-t border-velvet-border flex items-center px-4">
      <div className="flex items-center gap-4 flex-1 min-w-0">
        <span className="text-xs text-velvet-text-muted truncate">
          Ready
        </span>
      </div>

      <div className="flex items-center gap-3 flex-shrink-0">
        {/* Environment Status */}
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-success" />
            <span className="text-xs text-velvet-text-muted">DIALux</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-success" />
            <span className="text-xs text-velvet-text-muted">Python</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-success" />
            <span className="text-xs text-velvet-text-muted">IfcOpenShell</span>
          </div>
        </div>

        {/* Divider */}
        <div className="w-px h-4 bg-velvet-border" />

        {/* Version */}
        <span className="text-xs text-velvet-text-muted font-mono">v3.0.0</span>
      </div>
    </footer>
  );
}

export default StatusBar;