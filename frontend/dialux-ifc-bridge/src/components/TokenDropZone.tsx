import { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';

interface TokenDropZoneProps {
  onDrop: (file: File) => void;
  acceptedTypes?: string[];
  placeholder?: string;
  className?: string;
  fileInfo?: { name: string; size: number; type: string } | null;
  onRemove?: () => void;
}

export function TokenDropZone({
  onDrop,
}: TokenDropZoneProps) {
  const handleDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      onDrop(acceptedFiles[0]);
    }
  }, [onDrop]);

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop: handleDrop,
    accept: {
      '.ifc': ['.ifc'],
      '.dwg': ['.dwg'],
      '.dxf': ['.dxf'],
      '.evo': ['.evo'],
    },
    multiple: false,
    noClick: false,
    noKeyboard: false,
  });

  return (
    <div
      {...getRootProps()}
      className={
        'rounded-xl border-2 transition-all duration-300 ' +
        'bg-velvet-surface border-velvet-border ' +
        'p-6 md:p-8 ' +
        'text-center ' +
        'cursor-pointer ' +
        'relative ' +
        'overflow-hidden ' +
        'bg-velvet-surface border-velvet-border ' +
        (isDragActive && !isDragReject ? 'border-dialux-primary bg-dialux-primary/5' : '') +
        (isDragReject ? 'border-error bg-error/10' : '')
      }
    >
      <input {...getInputProps()} />
      <div className="relative z-10">
        {!isDragActive ? (
          <>
            <svg className="mx-auto mb-4 w-12 h-12 text-velvet-text-muted" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a5 5 0 0110 0v2a3 3 0 01-10 0v-2z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9-5-9-5-9 5 9 5z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9 5-9 5-9-5 9-5z" />
            </svg>
            <p className="text-velvet-text-secondary text-lg mb-2">Drag & drop files here, or click to browse</p>
            <p className="text-velvet-text-muted text-sm">Supported: .ifc, .dwg, .dxf, .evo</p>
          </>
        ) : (
          <div className="animate-pulse">
            <svg className="mx-auto mb-4 w-12 h-12 text-dialux-primary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a5 5 0 0110 0v2a3 3 0 01-10 0v-2z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9-5-9-5-9 5 9 5z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 14l9 5-9 5-9-5 9-5z" />
            </svg>
            <p className="text-dialux-primary text-lg mb-2">Drop files here...</p>
            <p className="text-velvet-text-muted text-sm">Release to upload</p>
          </div>
        )}
      </div>
    </div>
  );
}

export default TokenDropZone;