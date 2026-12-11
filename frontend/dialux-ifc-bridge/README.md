# DIALux IFC Bridge v3.0

**Professional engineering tool for converting IFC building models and 2D CAD floor plans into native DIALux evo projects.**

## 🌟 Features

- **IFC Import**: Full IFC2x3/IFC4 support with semantic space extraction
- **CAD Fallback**: DWG/DXF import with guided 3-step review workflow
- **Native DIALux Export**: Creates `.evo` projects with native carriers (FloorSlab, SuspendedCeiling, Column, Beam, Stair, Ramp)
- **Multi-DIALux Support**: Capability probing for versions 5.12+ with graceful degradation
- **Velvet Dark Theme**: Professional UI inspired by Super Productivity
- **Drag & Drop**: Native Windows Explorer integration
- **Multi-Storey Support**: Full building hierarchy with per-room height overrides

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Tauri 2 + React 18 Frontend              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Header    │  │  Workspace  │  │  Properties Panel   │  │
│  │  Pipeline   │  │  (Drop Zone)│  │  (Settings/Log)    │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Tauri IPC / HTTP Bridge                  │
├─────────────────────────────────────────────────────────────┤
│                  Python Backend (FastAPI)                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐  │
│  │ IFC      │ │ CAD      │ │ SIM      │ │ Native Export │  │
│  │ Parser   │ │ Importer │ │ Builder  │ │ (v2)          │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- **Node.js** 18+ and npm
- **Rust** 1.70+ (for Tauri)
- **Python** 3.10+ (for backend)
- **.NET 8.0 SDK** (for native host)
- **DIALux evo 14+** (for native export)

### Development Setup

```bash
# Clone repository
git clone https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge.git
cd DIALux-IFC-Open-Source-Bridge/frontend/dialux-ifc-bridge

# Install frontend dependencies
npm install

# Install Python backend dependencies
cd ../..
pip install -r requirements.txt
pip install -e .

# Start development servers
npm run dev          # Frontend (Vite + Tauri dev)
python src/tauri/python_bridge.py  # Backend API server
```

### Building

```bash
# Build everything
python build.py

# Or build individual components
python build.py --frontend-only
python build.py --python-only
python build.py --native-only
```

## 📁 Project Structure

```
DialuxIFCBridge/
├── frontend/dialux-ifc-bridge/     # Tauri + React frontend
│   ├── src/                        # React + TypeScript source
│   │   ├── components/             # Reusable UI components
│   │   ├── store/                  # Zustand state management
│   │   ├── api/                    # Backend API client
│   │   ├── components/             # Reusable UI components
│   │   └── App.tsx                 # Main application
│   ├── src-tauri/                  # Tauri Rust backend
│   │   ├── src/                    # Rust source
│   │   │   ├── main.rs            # Tauri entry point
│   │   │   └── python_bridge.py   # Python backend server
│   │   └── Cargo.toml
│   └── package.json
├── src/dialux_ifc_bridge/          # Python backend
│   ├── app.py                     # Original CustomTkinter app (legacy)
│   ├── ifc_parser.py              # IFC parsing
│   ├── dwg_importer.py            # CAD import
│   ├── native_exporter_v2.py      # Native DIALux export v2
│   ├── architecture_inventory.py  # Architecture inventory
│   └── dialux_bridge.py           # DIALux communication
├── native/                         # .NET Native Host
│   ├── DialuxIfcNativeHost.csproj
│   └── Program.cs
├── resources/                      # Assets & tokens
│   ├── tokens/                    # Design tokens (Velvet theme)
│   └── bridge.ico
├── tests/                         # Test suite (103 tests)
├── docs/                          # Documentation
└── scripts/                       # Build & utility scripts
```

## 🎨 Design System (Velvet Dark Theme)

Inspired by [Super Productivity](https://github.com/johannesjo/super-productivity)'s Velvet theme:

| Token | Dark Value | Purpose |
|-------|------------|---------|
| `--velvet-bg` | `#131013` | Primary background |
| `--velvet-bg-elev` | `#1a171a` | Elevated surfaces |
| `--velvet-surface` | `#2a272a` | Input surfaces |
| `--velvet-fg` | `#e6e6e6` | Primary text |
| `--velvet-fg-muted` | `#858184` | Muted text |
| `--accent` | `#06b6d4` | Primary accent (cyan) |
| `--accent-hover` | `#22d3ee` | Accent hover |
| `--radius-md` | `8px` | Default radius |
| `--radius-lg` | `12px` | Card radius |
| `--transition-fast` | `130ms` | Fast transitions |

## 🔧 Configuration

### Environment Variables
```bash
DIALUX_INSTALL_DIR=C:\Program Files\DIAL GmbH\DIALux
PYTHONPATH=/path/to/project/src
RUST_LOG=info
```

### Configuration File (`config.json`)
```json
{
  "include_curtainwalls": true,
  "include_spaces": true,
  "auto_rooms": true,
  "preserve_names": true,
  "merge_by_storey": true
}
```

## 🧪 Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Frontend tests
cd frontend/dialux-ifc-bridge
npm run test

# Linting
npm run lint
python -m ruff check src/
```

## 📦 Building & Distribution

### Development Build
```bash
python build.py
```

### Release Build
```bash
# Create release on GitHub - triggers CI/CD
git tag v3.0.0
git push origin v3.0.0
```

### Output Artifacts
- `dist/DialuxIFCBridge-Setup-v3.0.0.exe` - Windows installer
- `dist/DialuxIFCBridge-v3.0.0-portable.zip` - Portable version
- `dist/*.whl` - Python wheel

## 📚 Documentation

- [User Guide](docs/user-guide.md)
- [Developer Guide](docs/developer-guide.md)
- [Architecture](docs/architecture.md)
- [Compatibility](docs/compatibility.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Migration Guide](docs/releases/MIGRATION_2.6_to_3.0.md)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `python -m pytest tests/ -v && npm run test`
3. Submit a Pull Request

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- **Super Productivity** - Velvet theme inspiration
- **IfcOpenShell** - IFC parsing
- **ezdxf** - DXF/DWG parsing
- **Tauri** - Desktop framework
- **Radix UI** - Accessible components
- **DIALux GmbH** - DIALux evo platform

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yosifkhalifa66/DIALux-IFC-Open-Source-Bridge/discussions)
- **Email**: yosif.khalifa@example.com

---

**DIALux IFC Bridge** - Bridging BIM and Lighting Design since 2024