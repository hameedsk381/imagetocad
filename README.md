# Plan2CAD AI

An AI-powered web application that converts floor plan images and PDFs into CAD-ready DXF vector files.

![Plan2CAD AI](https://via.placeholder.com/800x400?text=Plan2CAD+AI)

## Features

- **AI-Powered Extraction**: Automatically detect walls, doors, windows, stairs, text labels, and dimensions
- **Agentic Pipeline**: Multi-step workflow with validation, retry loops, and intelligent decision making
- **Clean CAD Output**: Properly layered DXF files (A-WALL, A-DOOR, A-WINDOW, A-TEXT, A-DIM)
- **Quality Assurance**: Automatic QA checks with auto-repair for common issues
- **Scale Calibration**: Auto-detect scale from dimensions or manual two-point calibration
- **Real-time Progress**: Live pipeline status and logs
- **Manual Editing**: Basic tools to delete, merge, and redraw geometry

## Tech Stack

### Frontend
- **Next.js 14** (App Router)
- **TypeScript**
- **Tailwind CSS** with custom design system
- **Canvas-based** geometry viewer

### Backend
- **Python 3.11+**
- **FastAPI** for REST API
- **OpenCV** + scikit-image for image processing
- **ezdxf** for DXF generation
- **Groq** for agent orchestration (optional)

## Quick Start

### Prerequisites
- Node.js 18+
- Python 3.11+
- (Optional) Groq API key for agent mode

### 1. Clone the Repository
```bash
git clone https://github.com/yourusername/plan2cad-ai.git
cd plan2cad-ai
```

### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment config
cp .env.example .env
# Edit .env to add your Groq API key (optional)

# Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

### 4. Open the App
Visit [http://localhost:3000](http://localhost:3000)

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/upload` | Upload floor plan image/PDF |
| POST | `/api/pipeline/run` | Start conversion pipeline |
| POST | `/api/pipeline/scale` | Submit scale calibration |
| GET | `/api/status/{jobId}` | Get job status and progress |
| GET | `/api/status/{jobId}/geometry` | Get extracted geometry |
| GET | `/api/download/{jobId}?format=dxf` | Download DXF file |
| GET | `/api/preview/{jobId}` | Get preview image |
| POST | `/api/edit/delete` | Delete geometry element |
| POST | `/api/edit/merge-walls` | Merge wall segments |
| POST | `/api/edit/regenerate-cad/{jobId}` | Regenerate CAD after edits |

## Pipeline Steps

1. **Preprocess** - Deskew, denoise, enhance contrast, binarize, crop whitespace
2. **Extract** - Detect walls, doors, windows, text, dimensions, stairs
3. **Vectorize** - Clean geometry with orthogonal snapping, merge collinear segments
4. **Scale** - Auto-detect from dimensions or request user calibration
5. **Build CAD** - Generate DXF with proper layers
6. **QA & Repair** - Validate and auto-fix issues (up to 3 iterations)
7. **Finalize** - Generate conversion report

## CAD Layers

| Layer | Color | Description |
|-------|-------|-------------|
| A-WALL | White | Wall polylines |
| A-DOOR | Red | Door symbols |
| A-WINDOW | Blue | Window symbols |
| A-TEXT | Yellow | Text labels |
| A-DIM | Green | Dimension annotations |
| A-STAIR | Magenta | Staircase elements |

## Configuration

### Backend (.env)
```env
# Groq API (optional - enables AI agent)
GROQ_API_KEY=gsk-...
GROQ_MODEL=llama-3.3-70b-versatile

# File storage
UPLOAD_DIR=./storage/uploads
OUTPUT_DIR=./storage/outputs
MAX_FILE_SIZE_MB=50

# Processing
MAX_QA_ITERATIONS=3
GAP_TOLERANCE_PX=5.0
ORTHOGONAL_SNAP_DEGREES=5.0
```

### AI Agent Mode vs Deterministic Mode

- **With Groq API key**: The agent uses Llama-3 to intelligently orchestrate the pipeline, deciding when to retry, what to fix, and when to ask for user input.
- **Without Groq API key**: Falls back to deterministic mode with predefined step order.

## Project Structure

```
imgtocad/
├── frontend/                    # Next.js frontend
│   ├── src/
│   │   ├── app/                # App Router pages
│   │   └── lib/                # API client
│   └── package.json
│
├── backend/                     # FastAPI backend
│   ├── app/
│   │   ├── api/routes/         # API endpoints
│   │   ├── agent/              # AI agent runner
│   │   ├── services/           # Processing services
│   │   ├── models/             # Pydantic models
│   │   └── core/               # Config and storage
│   └── requirements.txt
│
└── README.md
```

## Development

### Running Tests
```bash
# Backend
cd backend
pytest

# Frontend
cd frontend
npm test
```

### Building for Production
```bash
# Frontend
cd frontend
npm run build

# Backend (Docker)
docker build -t plan2cad-backend ./backend
```

## Troubleshooting

### "No walls detected"
- Ensure the image has clear, dark lines on a light background
- Try increasing contrast in the original image
- Check that the image is not too low resolution

### "Scale calibration required"
- Click two points on a known dimension in the image
- Enter the real-world distance between those points

### "QA checks failed"
- The system will auto-repair up to 3 times
- If issues persist, download the best-effort DXF and manually review

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- [ezdxf](https://github.com/mozman/ezdxf) for DXF generation
- [OpenCV](https://opencv.org/) for image processing
- [Groq](https://groq.com/) for agent orchestration
