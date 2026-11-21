
"""MEM-OS Retrieval Evaluation Dataset.

Contains 30 synthetic memories and 10 queries
with manually labelled relevant memory IDs.
"""

MEMORIES = [
    # Backend and database
    {"id": "M01", "type": "decision", "content": "The backend uses FastAPI to expose REST endpoints."},
    {"id": "M02", "type": "decision", "content": "SQLite is the database for local development and memory storage."},
    {"id": "M03", "type": "requirement", "content": "Authentication endpoints must use JWT access tokens."},
    {"id": "M04", "type": "task", "content": "Implement refresh token support for user authentication."},
    {"id": "M05", "type": "error", "content": "A circular import between auth and user modules caused pytest to fail."},
    {"id": "M06", "type": "state_note", "content": "The login endpoint currently accepts email and password."},
    {"id": "M07", "type": "decision", "content": "PostgreSQL will replace SQLite in production deployment."},

    # Pagination
    {"id": "M08", "type": "requirement", "content": "The tasks API must support pagination using limit and offset."},
    {"id": "M09", "type": "task", "content": "Add pagination parameters to the GET tasks endpoint."},
    {"id": "M10", "type": "error", "content": "The pagination test failed because the response omitted the total count."},
    {"id": "M11", "type": "state_note", "content": "The tasks endpoint currently returns all tasks in one response."},
    {"id": "M12", "type": "decision", "content": "Use Redis to cache frequently accessed task records."},

    # Password security
    {"id": "M13", "type": "requirement", "content": "Passwords must be hashed before being stored in the database."},
    {"id": "M14", "type": "task", "content": "Replace plain password storage with bcrypt hashing."},
    {"id": "M15", "type": "error", "content": "The database rejected a user record because the password field was null."},
    {"id": "M16", "type": "state_note", "content": "Password hashing is implemented using bcrypt."},

    # Frontend and authentication
    {"id": "M17", "type": "decision", "content": "The frontend uses React with TypeScript."},
    {"id": "M18", "type": "requirement", "content": "The login form must display validation errors for invalid credentials."},
    {"id": "M19", "type": "task", "content": "Create a protected route that redirects unauthenticated users to login."},
    {"id": "M20", "type": "error", "content": "The protected route test failed due to an incorrect redirect path."},
    {"id": "M21", "type": "state_note", "content": "The frontend currently has a login form and a dashboard page."},

    # Testing
    {"id": "M22", "type": "decision", "content": "Use pytest for backend automated testing."},
    {"id": "M23", "type": "requirement", "content": "All API changes must have automated tests."},
    {"id": "M24", "type": "task", "content": "Write tests for the refresh token endpoint."},
    {"id": "M25", "type": "error", "content": "Refresh token tests failed because the token expired too early."},
    {"id": "M26", "type": "state_note", "content": "The backend test suite has 24 passing tests."},

    # Docker and deployment
    {"id": "M27", "type": "decision", "content": "Docker Compose is used to run the backend and database locally."},
    {"id": "M28", "type": "requirement", "content": "Environment variables must be used for database credentials."},
    {"id": "M29", "type": "task", "content": "Add a health check endpoint to verify database connectivity."},
    {"id": "M30", "type": "error", "content": "Docker service failed because the database container was not ready when the backend started."},
]


QUERIES = [
    {
        "query": "How does the backend expose its API?",
        "relevant_ids": ["M01"],
    },
    {
        "query": "What database is used locally and what is planned for production?",
        "relevant_ids": ["M02", "M07"],
    },
    {
        "query": "How are user authentication tokens handled, including refresh tokens?",
        "relevant_ids": ["M03", "M04", "M24", "M25"],
    },
    {
        "query": "What was the problem with imports that caused tests to fail?",
        "relevant_ids": ["M05"],
    },
    {
        "query": "How will the tasks endpoint return data in smaller pages?",
        "relevant_ids": ["M08", "M09", "M10", "M11"],
    },
    {
        "query": "How are user passwords secured?",
        "relevant_ids": ["M13", "M14", "M15", "M16"],
    },
    {
        "query": "What frontend framework is used and what pages exist?",
        "relevant_ids": ["M17", "M21"],
    },
    {
        "query": "How does the application protect pages from unauthenticated users?",
        "relevant_ids": ["M18", "M19", "M20"],
    },
    {
        "query": "What is the backend testing strategy and current test status?",
        "relevant_ids": ["M22", "M23", "M26"],
    },
    {
        "query": "How is the application run locally and how is database connectivity checked?",
        "relevant_ids": ["M27", "M28", "M29", "M30"],
    },
]
