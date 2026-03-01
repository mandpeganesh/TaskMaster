# TaskMaster

A backend API for task tracking and team collaboration, built with FastAPI, PostgreSQL, and SQLAlchemy (async), with a Streamlit frontend.

## Features

- **User Authentication** — Register, login, JWT access/refresh tokens, profile management
- **Task Management** — Full CRUD with filtering, sorting, search, and pagination
- **Team Collaboration** — Create teams, manage members with role-based access (owner/admin/member)
- **Comments & Attachments** — Add comments and upload file attachments to tasks
- **Real-time Notifications** — WebSocket-based live notifications for task assignments, updates, comments, and team invites
- **AI Integration** — OpenAI-powered task description generation and task summarization
- **Streamlit Frontend** — Full-featured web UI with dashboard, task management, teams, notifications, AI tools, and profile pages

## Tech Stack

- **Framework**: FastAPI (Python 3.12+)
- **Database**: PostgreSQL with async SQLAlchemy (asyncpg)
- **Migrations**: Alembic
- **Auth**: JWT (python-jose) + bcrypt password hashing
- **AI**: OpenAI GPT (gpt-4o-mini default)
- **Real-time**: WebSockets
- **File Storage**: Local filesystem
- **Package Manager**: uv
- **Containerization**: Docker + Docker Compose

## Project Structure

```
app/
├── main.py              # FastAPI app, middleware, exception handlers
├── config.py            # Pydantic settings (env-based config)
├── database.py          # Async SQLAlchemy engine and session
├── dependencies.py      # Shared dependencies (auth, DB session)
├── models/              # SQLAlchemy ORM models
│   ├── user.py          # User model
│   ├── task.py          # Task model + enums (status, priority)
│   ├── team.py          # Team + TeamMember models + role enum
│   ├── comment.py       # Comment + Attachment models
│   └── notification.py  # Notification model + type enum
├── schemas/             # Pydantic request/response schemas
│   ├── user.py
│   ├── task.py
│   ├── team.py
│   ├── comment.py
│   ├── notification.py
│   └── ai.py
├── services/            # Business logic layer
│   ├── auth.py          # Registration, authentication, tokens
│   ├── user.py          # Profile CRUD, password change
│   ├── task.py          # Task CRUD, filtering, authorization
│   ├── team.py          # Team CRUD, member management
│   ├── comment.py       # Comment CRUD, attachment handling
│   ├── notification.py  # Notification CRUD, WebSocket push
│   └── ai.py            # OpenAI description generation + summarization
├── routers/             # API route handlers
│   ├── auth.py          # POST register, login, refresh, logout
│   ├── users.py         # GET/PUT profile, password change
│   ├── tasks.py         # Task CRUD, assign, status update
│   ├── teams.py         # Team CRUD, member management
│   ├── comments.py      # Comments + attachments (nested under tasks)
│   ├── notifications.py # Notification list, mark read, WebSocket
│   └── ai.py            # AI generate-description, summarize-tasks
└── utils/
    ├── security.py      # bcrypt hashing, JWT encode/decode
    ├── file_handler.py  # File upload/download/validation
    ├── websocket_manager.py  # WebSocket connection manager
    └── logging.py       # Centralized logging config

frontend/                    # Streamlit web frontend
├── app.py                   # Main entry point (auth + page routing)
├── api_client.py            # HTTP client for all API endpoints
├── .streamlit/
│   └── config.toml          # Streamlit configuration
└── pages/
    ├── dashboard.py         # Dashboard with task stats and overview
    ├── tasks.py             # Task CRUD, filtering, detail view, comments, attachments
    ├── teams.py             # Team CRUD, member management, team tasks
    ├── notifications.py     # Notification list, mark read
    ├── ai_tools.py          # AI description generation + task summarization
    └── profile.py           # Profile editing, password change
```

## Getting Started

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) package manager
- PostgreSQL 16+ (or use Docker)
- OpenAI API key (for AI features)

### Local Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd TaskMaster
   ```

2. **Install dependencies**
   ```bash
   uv sync
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your database URL, JWT secret, and OpenAI API key
   ```

4. **Start PostgreSQL** (via Docker)
   ```bash
   docker compose up db -d
   ```

5. **Run database migrations**
   ```bash
   uv run alembic upgrade head
   ```

6. **Start the development server**
   ```bash
   uv run uvicorn app.main:app --reload
   ```

   The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

7. **Start the Streamlit frontend** (in a separate terminal)
   ```bash
   uv run streamlit run frontend/app.py
   ```

   The frontend will be available at `http://localhost:8501`.

### Docker Setup (Full Stack)

```bash
# Copy and configure environment variables
cp .env.example .env

# Start PostgreSQL + API
docker compose up --build

# Run migrations (in a separate terminal)
docker compose exec app uv run alembic upgrade head
```

## API Endpoints

### Authentication (`/api/v1/auth`)
| Method | Endpoint    | Description           |
|--------|-------------|-----------------------|
| POST   | `/register` | Create a new account  |
| POST   | `/login`    | Login and get tokens  |
| POST   | `/refresh`  | Refresh access token  |
| POST   | `/logout`   | Logout (client-side)  |

### Users (`/api/v1/users`)
| Method | Endpoint       | Description            |
|--------|----------------|------------------------|
| GET    | `/me`          | Get current user       |
| PUT    | `/me`          | Update profile         |
| PUT    | `/me/password` | Change password        |
| GET    | `/{user_id}`   | Get user public info   |

### Tasks (`/api/v1/tasks`)
| Method | Endpoint            | Description                        |
|--------|---------------------|------------------------------------|
| POST   | `/`                 | Create a task                      |
| GET    | `/`                 | List tasks (filter/sort/search)    |
| GET    | `/{task_id}`        | Get task details                   |
| PUT    | `/{task_id}`        | Update a task (creator only)       |
| DELETE | `/{task_id}`        | Delete a task (creator only)       |
| PATCH  | `/{task_id}/assign` | Assign task to a user              |
| PATCH  | `/{task_id}/status` | Update task status                 |

### Teams (`/api/v1/teams`)
| Method | Endpoint                         | Description                  |
|--------|----------------------------------|------------------------------|
| POST   | `/`                              | Create a team                |
| GET    | `/`                              | List user's teams            |
| GET    | `/{team_id}`                     | Get team details + members   |
| PUT    | `/{team_id}`                     | Update team (owner/admin)    |
| DELETE | `/{team_id}`                     | Delete team (owner only)     |
| POST   | `/{team_id}/members`             | Add a team member            |
| DELETE | `/{team_id}/members/{user_id}`   | Remove a team member         |
| GET    | `/{team_id}/tasks`               | List team tasks              |

### Comments & Attachments (`/api/v1/tasks/{task_id}/...`)
| Method | Endpoint                         | Description               |
|--------|----------------------------------|---------------------------|
| POST   | `/comments`                      | Add a comment             |
| GET    | `/comments`                      | List task comments        |
| PUT    | `/comments/{comment_id}`         | Update comment (author)   |
| DELETE | `/comments/{comment_id}`         | Delete comment (author)   |
| POST   | `/attachments`                   | Upload attachment         |
| GET    | `/attachments`                   | List task attachments     |
| DELETE | `/attachments/{attachment_id}`   | Delete attachment         |

### Notifications (`/api/v1/notifications`)
| Method | Endpoint        | Description                        |
|--------|-----------------|------------------------------------|
| GET    | `/`             | List user notifications            |
| PATCH  | `/{id}/read`    | Mark notification as read          |
| POST   | `/read-all`     | Mark all notifications as read     |
| WS     | `/ws`           | WebSocket for real-time updates    |

### AI (`/api/v1/ai`)
| Method | Endpoint                | Description                          |
|--------|-------------------------|--------------------------------------|
| POST   | `/generate-description` | Generate task description from title |
| POST   | `/summarize-tasks`      | Summarize a list of tasks            |

### Health
| Method | Endpoint  | Description    |
|--------|-----------|----------------|
| GET    | `/health` | Health check   |

## Running Tests

Tests use an in-memory SQLite database and mock external services (OpenAI, file uploads).

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run a specific test file
uv run pytest tests/test_tasks.py

# Run with coverage (if pytest-cov is installed)
uv run pytest --cov=app
```

## Environment Variables

| Variable                        | Default                          | Description                      |
|---------------------------------|----------------------------------|----------------------------------|
| `APP_NAME`                      | TaskMaster                       | Application name                 |
| `DEBUG`                         | false                            | Enable debug logging             |
| `DATABASE_URL`                  | postgresql+asyncpg://...         | PostgreSQL connection URL        |
| `JWT_SECRET_KEY`                | (change in production)           | Secret key for JWT signing       |
| `JWT_ALGORITHM`                 | HS256                            | JWT signing algorithm            |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`| 30                              | Access token TTL (minutes)       |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | 7                               | Refresh token TTL (days)         |
| `OPENAI_API_KEY`                | (required for AI features)       | OpenAI API key                   |
| `OPENAI_MODEL`                  | gpt-4o-mini                      | OpenAI model to use              |
| `UPLOAD_DIR`                    | uploads                          | Directory for file uploads       |
| `MAX_UPLOAD_SIZE_MB`            | 10                               | Max upload file size (MB)        |
| `CORS_ORIGINS`                  | ["http://localhost:3000", ...]   | Allowed CORS origins             |

## Database Migrations

Migrations are managed with Alembic:

```bash
# Apply all migrations
uv run alembic upgrade head

# Rollback last migration
uv run alembic downgrade -1

# View migration history
uv run alembic history
```
