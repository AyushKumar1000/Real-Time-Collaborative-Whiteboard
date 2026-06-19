# 🎨 Real-Time Collaboration Whiteboard

A production-ready, real-time collaborative whiteboard application built with **FastAPI**, **WebSockets**, **MongoDB**, and **HTML5 Canvas**.

Multiple users can simultaneously draw on a shared canvas with live cursor tracking, conflict-free synchronization via CRDT vector clocks, and persistent event sourcing.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🖌️ **Multi-tool Drawing** | Freehand, rectangle, circle, line, and text tools |
| 👥 **Real-time Collaboration** | WebSocket-based live sync between all participants |
| 🔄 **CRDT Conflict Resolution** | Vector clock-based last-write-wins for concurrent edits |
| 📜 **Event Sourcing** | Full event log with replay capability |
| ↩️ **Undo/Redo** | Per-user undo/redo stacks with Ctrl+Z/Y shortcuts |
| 🔐 **JWT Authentication** | Register, login, or continue as guest |
| 🎯 **Live Cursors** | See other users' cursor positions in real-time |
| 🌗 **Dark/Light Theme** | Toggle between sleek dark and clean light themes |
| 📥 **Export** | Export canvas as PNG image or JSON data |
| 🔗 **Room Sharing** | Share room codes to invite collaborators |
| 📱 **Responsive** | Touch support for mobile/tablet devices |
| 🐳 **Docker Ready** | One-command deployment with Docker Compose |

---

## 🗂️ Project Structure

```
realtime_whiteboard/
├── backend/
│   ├── __init__.py
│   ├── config.py              # Pydantic Settings (env vars)
│   ├── database.py            # Motor async MongoDB client
│   ├── main.py                # FastAPI app entry point + WS endpoint
│   ├── models/
│   │   ├── user.py            # User Pydantic models
│   │   ├── room.py            # Room models
│   │   ├── canvas_element.py  # Canvas element models + ElementType enum
│   │   └── event.py           # Draw event models (event sourcing)
│   ├── services/
│   │   ├── auth_service.py    # JWT, bcrypt, user CRUD
│   │   ├── room_service.py    # Room CRUD + member management
│   │   ├── canvas_service.py  # Canvas element persistence
│   │   ├── crdt_service.py    # Vector clock merge + LWW resolution
│   │   └── event_service.py   # Event append, replay, undo/redo
│   ├── routers/
│   │   ├── auth.py            # POST /register, /login, /guest, GET /me
│   │   ├── rooms.py           # CRUD + /join endpoint
│   │   ├── canvas.py          # GET canvas state, POST snapshot
│   │   └── export.py          # GET export as PNG or JSON
│   ├── websocket/
│   │   ├── connection_manager.py  # Room → connections lifecycle
│   │   ├── event_handler.py       # Route WS events to handlers
│   │   └── broadcaster.py        # Broadcast to room participants
│   └── utils/
│       ├── logger.py          # Structured JSON logging
│       └── helpers.py         # UUID, timestamp, ObjectId helpers
├── frontend/
│   ├── index.html             # Auth + Dashboard page
│   ├── whiteboard.html        # Full-screen whiteboard page
│   ├── css/
│   │   ├── main.css           # Global styles, themes, components
│   │   ├── toolbar.css        # Drawing toolbar styles
│   │   └── sidebar.css        # User sidebar styles
│   └── js/
│       ├── api.js             # REST API fetch wrappers
│       ├── auth.js            # Login/register/guest session management
│       ├── canvas.js          # Canvas 2D rendering engine
│       ├── toolbar.js         # Tool selection + style controls
│       ├── websocket_client.js # WS connection + message routing
│       ├── crdt_client.js     # Client-side vector clock
│       ├── cursor_tracker.js  # Remote cursor rendering
│       └── undo_redo.js       # Per-user undo/redo stack
├── tests/
│   ├── test_auth.py           # Auth endpoint tests
│   ├── test_rooms.py          # Room CRUD tests
│   ├── test_canvas.py         # Canvas + export tests
│   ├── test_websocket.py      # WebSocket connection tests
│   └── test_crdt.py           # CRDT unit tests
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── .dockerignore
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **MongoDB 6.0+** (or use Docker)
- **pip** (Python package manager)

### Option 1: Docker Compose (Recommended)

```bash
cd realtime_whiteboard/docker
docker-compose up --build
```

The app will be available at **http://localhost:8000**

### Option 2: Manual Setup

```bash
# 1. Clone and enter the project
cd realtime_whiteboard

# 2. Create a virtual environment
python -m venv venv
source venv/bin/activate  # macOS/Linux
# or: venv\Scripts\activate  # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your MongoDB connection string

# 5. Start MongoDB (if not already running)
mongod --dbpath /path/to/data

# 6. Run the application
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** in your browser.

---

## 🔑 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MONGODB_URL` | `mongodb://localhost:27017` | MongoDB connection URI |
| `MONGODB_DB_NAME` | `whiteboard_db` | Database name |
| `SECRET_KEY` | `change-me-...` | JWT signing secret |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Token expiry (24h) |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Allowed CORS origins |

---

## 🧪 Running Tests

```bash
cd realtime_whiteboard

# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_crdt.py -v

# Run with coverage
pytest tests/ -v --cov=backend
```

---

## 🌐 API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/auth/register` | Register a new user |
| `POST` | `/api/v1/auth/login` | Login with credentials |
| `POST` | `/api/v1/auth/guest` | Guest session |
| `GET` | `/api/v1/auth/me` | Current user profile |

### Rooms
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/rooms` | Create a room |
| `GET` | `/api/v1/rooms` | List user's rooms |
| `GET` | `/api/v1/rooms/{id}` | Get room details |
| `PUT` | `/api/v1/rooms/{id}` | Update room |
| `DELETE` | `/api/v1/rooms/{id}` | Delete room |
| `POST` | `/api/v1/rooms/{id}/join` | Join a room |

### Canvas & Export
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/canvas/{room_id}` | Get canvas state |
| `POST` | `/api/v1/canvas/{room_id}/snapshot` | Submit snapshot |
| `GET` | `/api/v1/export/{room_id}?format=png` | Export as PNG |
| `GET` | `/api/v1/export/{room_id}?format=json` | Export as JSON |

### WebSocket
| Endpoint | Description |
|----------|-------------|
| `ws://host/ws/{room_id}?token={jwt}` | Real-time collaboration |

---

## 🔧 WebSocket Events

### Client → Server
| Event Type | Payload | Description |
|------------|---------|-------------|
| `draw.add` | `{element_id, type, data}` | Add a new element |
| `draw.update` | `{element_id, data}` | Update an element |
| `draw.delete` | `{element_id}` | Soft-delete an element |
| `draw.clear` | `{}` | Clear all elements |
| `cursor.move` | `{x, y}` | Update cursor position |
| `undo` | `{}` | Undo last action |
| `redo` | `{}` | Redo last undo |

### Server → Client
| Event Type | Payload | Description |
|------------|---------|-------------|
| `canvas.sync` | `{elements: [...]}` | Full canvas state on connect |
| `draw.add` | `{element_id, type, data}` | Broadcast: new element |
| `draw.update` | `{element_id, data}` | Broadcast: element updated |
| `draw.delete` | `{element_id}` | Broadcast: element deleted |
| `draw.clear` | `{cleared_count}` | Broadcast: canvas cleared |
| `cursor.move` | `{user_id, username, color, x, y}` | Remote cursor position |
| `user.join` | `{user_id, username, color}` | User joined the room |
| `user.leave` | `{user_id, username}` | User left the room |

---

## 🏗️ Architecture

```
┌─────────────┐    HTTP/WS    ┌──────────────────┐    Motor    ┌─────────┐
│   Browser    │ ◄──────────► │  FastAPI Server   │ ◄────────► │ MongoDB │
│  (Canvas +   │              │                   │            │         │
│  Vanilla JS) │              │  ┌─────────────┐  │            │ users   │
│              │              │  │  WS Manager  │  │            │ rooms   │
│  ┌────────┐  │              │  │  Event Hdlr  │  │            │ canvas  │
│  │ CRDT   │  │              │  │  Broadcaster │  │            │ events  │
│  │ Client │  │              │  └─────────────┘  │            │ sessions│
│  └────────┘  │              │                   │            └─────────┘
└─────────────┘              │  ┌─────────────┐  │
                              │  │ CRDT Service │  │
                              │  │ Event Sourcing│ │
                              │  └─────────────┘  │
                              └──────────────────┘
```

---

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

---

Built with ❤️ using FastAPI, Motor, and HTML5 Canvas.
