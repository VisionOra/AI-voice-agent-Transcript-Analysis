# HumanTruths Interview Analytics

This is the backend system for HumanTruths Interview Analytics. It receives voice interview webhooks, extracts structured answers from conversational transcripts, and provides queryable analytics.

## Features

- **Webhooks**: Receives data from external voice interview platforms.
- **Analytics**: Provides insights and data analysis on interview results.
- **Surveys**: Manages survey definitions and structures.
- **Calls**: Handles call data and processing.

## Tech Stack

- **Framework**: FastAPI
- **Database**: SQLAlchemy (SQLite by default)
- **Server**: Uvicorn

## Setup and Installation

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd assignment
    ```

2.  **Create a virtual environment:**
    ```bash
    python3 -m venv assignenv
    source assignenv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

## Running the Application

To start the server, run the `run.py` script:

```bash
python run.py
```

The server will start at `http://0.0.0.0:8000`.

## API Documentation

Once the server is running, you can access the interactive API documentation at:

- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

## Testing

To run the tests, use `pytest`:

```bash
pytest
```

## Project Structure

- `app/`: Main application source code.
    - `main.py`: Application entry point and configuration.
    - `routers/`: API route definitions.
    - `models.py`: Database models.
    - `schemas.py`: Pydantic schemas.
    - `services.py`: Business logic services.
    - `repository.py`: Database access layer.
- `tests/`: Test suite.
- `run.py`: Script to launch the application.
- `requirements.txt`: Python dependencies.

## Database

The application uses SQLite (`humantruths.db`) by default. The database is initialized and seeded with default survey definitions on startup.
