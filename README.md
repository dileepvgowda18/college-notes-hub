# College Notes Hub

College Notes Hub is an open-source study-resource sharing application built for college students. It brings course notes, previous-year question papers, and assignments together so students can find, download, and contribute learning materials.

## Overview

The project has a React single-page frontend and a Python Flask REST API. The API stores application data in PostgreSQL and handles file operations through Supabase Storage. The frontend is designed for Vercel and the backend for Render.

## Features

- Browse, search, sort, and filter study notes by academic details.
- Browse and filter assignments and question papers, then view or download PDFs.
- Upload notes, assignments, and question papers as PDFs.
- Register, sign in, reset a forgotten password, and view or update an academic profile.
- Save notes to favorites, rate and comment on notes, and see view/download activity.
- Explore trending notes ranked using views, downloads, ratings, and favorites.
- Switch between light and dark themes.
- Browse college information, including a searchable college selector.

The homepage also contains sample category counts and latest-note cards that are currently static frontend content; they are not populated from the API.

## Technology stack

| Area | Technologies |
| --- | --- |
| Frontend | React 19, JavaScript, Vite 8, React Router, HTML, CSS |
| Visuals | Three.js, React Three Fiber, and Drei |
| Backend | Python, Flask, Flask-CORS, psycopg2, python-dotenv |
| Database | PostgreSQL, hosted by Supabase |
| File storage | Supabase Storage, accessed by the Flask backend |
| Deployment targets | Vercel (frontend), Render (backend) |

## Architecture

```text
Browser
  └── React + Vite frontend (Vercel)
        └── HTTP requests to Flask REST API (Render / local)
              ├── PostgreSQL database (Supabase)
              └── Supabase Storage (PDFs and configured profile bucket)
```

The frontend reads the backend origin from `VITE_API_BASE_URL` in most places. Supabase database and storage credentials are backend-only settings; they do not belong in frontend environment variables.

## Repository structure

```text
.
├── backend/
│   ├── app.py                       # Flask application and REST routes
│   ├── requirements.txt             # Python dependencies
│   ├── .env.example                 # SMTP and password-reset examples
│   └── migrate_sqlite_to_postgres.py # Optional existing-data migration helper
├── frontend/
│   ├── package.json                 # Frontend scripts and dependencies
│   ├── package-lock.json
│   ├── index.html
│   ├── vite.config.js
│   ├── public/                      # Public static assets
│   └── src/
│       ├── App.jsx                  # Client-side routes
│       ├── components/              # Shared UI
│       ├── context/                 # Authentication and theme state
│       ├── pages/                   # Application pages
│       ├── styles/                  # Page styles
│       └── assets/                  # Images and other imported assets
├── .gitignore
├── LICENSE
└── README.md
```

Local environment files, virtual environments, databases, uploaded files, and frontend build output are ignored and are not part of the repository.

## Prerequisites

- Git
- Node.js compatible with Vite 8 (Node.js 20.19+ or 22.12+) and npm
- Python 3.9 or later and `venv`
- A Supabase project with PostgreSQL and Storage configured
- For password-reset email outside local development: an SMTP account

## Local development

### 1. Get the code

```powershell
git clone https://github.com/dileepvgowda18/college-notes-hub.git
cd college-notes-hub
```

### 2. Configure and run the backend

In PowerShell:

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` and add the required database and Supabase settings described in [Environment variables](#environment-variables). The checked-in example contains SMTP and password-reset examples; it does not contain every setting required by the application.

Start the Flask API:

```powershell
python app.py
```

The local API listens on `http://127.0.0.1:5000`. The app checks its PostgreSQL connection and the existence of the `users` table during startup; it does not create the database schema.

### 3. Configure and run the frontend

Open a second PowerShell terminal at the repository root:

```powershell
cd frontend
npm ci
```

Create `frontend\.env.local` with the local API base URL:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:5000
```

Start the Vite development server:

```powershell
npm run dev
```

Open the local URL printed by Vite (by default, `http://localhost:5173`). Keep both the Flask API and Vite development server running.

### Frontend commands

Run these commands from `frontend\`:

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Create the production build in `frontend\dist\` |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Run Oxlint |

### Backend commands

Run these commands from `backend\` with the virtual environment activated:

| Command | Purpose |
| --- | --- |
| `python app.py` | Start the Flask development server |
| `gunicorn app:app` | Start the WSGI server (used for Linux deployment) |
| `python migrate_sqlite_to_postgres.py` | Copy data from an existing `backend\notes.db` to a prepared PostgreSQL schema |

There is no backend test command or test suite configured in this repository.

## Environment variables

Create local environment files yourself; never copy or publish an existing `.env` file. The root `.gitignore` excludes `backend/.env`, and the frontend ignore rules exclude `frontend/.env.local`.

### Backend (`backend/.env`)

Use placeholders in your local file and substitute values from your own services:

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes | PostgreSQL connection URI from Supabase. Use the connection string appropriate for your network/runtime and enable SSL as required by Supabase. |
| `SUPABASE_URL` | For file storage | Supabase project URL, for example `https://<project-ref>.supabase.co`. |
| `SUPABASE_SERVICE_ROLE_KEY` | For file storage | Supabase service-role key. **Backend only; never put this value in React code, `VITE_*` variables, or a public repository.** |
| `SUPABASE_DOCUMENTS_BUCKET` | Optional | Bucket for documents; defaults to `documents`. |
| `SUPABASE_PROFILES_BUCKET` | Optional | Bucket for profile-path objects; defaults to `profiles`. |
| `FRONTEND_URL` | Optional | Frontend origin used to construct password-reset links; defaults to `http://localhost:5173`. Set this to the deployed frontend origin in production. |
| `MAIL_SERVER` | For production password-reset email | SMTP server hostname. |
| `MAIL_PORT` | Optional | SMTP port; defaults to `587`. |
| `MAIL_USE_TLS` | Optional | Whether to use STARTTLS; defaults to `true`. |
| `MAIL_USERNAME` | For production password-reset email | SMTP username. |
| `MAIL_PASSWORD` | For production password-reset email | SMTP password or provider-specific credential. Keep it secret. |
| `MAIL_FROM` | Optional | Sender address; defaults to `MAIL_USERNAME`. |
| `RESET_TOKEN_MINUTES` | Optional | Reset-link lifetime in minutes; defaults to `45`. |
| `RESET_RATE_LIMIT_SECONDS` | Optional | Per-IP/email request cooldown in seconds; defaults to `60`. |
| `RESET_PASSWORD_DEV_MODE` | Optional | Set to `true` only for local development without SMTP. Never enable in production. |

Example placeholder values (not real credentials):

```dotenv
DATABASE_URL=<your-supabase-postgresql-connection-uri>
SUPABASE_URL=https://<your-project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<your-backend-only-service-role-key>
SUPABASE_DOCUMENTS_BUCKET=documents
SUPABASE_PROFILES_BUCKET=profiles
FRONTEND_URL=http://localhost:5173
MAIL_SERVER=<your-smtp-host>
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=<your-smtp-username>
MAIL_PASSWORD=<your-smtp-password>
MAIL_FROM=<your-sender-address>
RESET_TOKEN_MINUTES=45
RESET_RATE_LIMIT_SECONDS=60
RESET_PASSWORD_DEV_MODE=false
```

Do not commit real database URIs, passwords, SMTP credentials, or Supabase keys. Vite exposes `VITE_*` values to browser code, so only put the non-secret API base URL in the frontend environment file.

### Frontend (`frontend/.env.local`)

| Variable | Description |
| --- | --- |
| `VITE_API_BASE_URL` | Flask API origin, with no trailing slash; use `http://127.0.0.1:5000` locally. |

## Supabase, database, and storage setup

1. Create a Supabase project.
2. Obtain its PostgreSQL connection URI and project URL from the Supabase dashboard. Put them in the backend environment as `DATABASE_URL` and `SUPABASE_URL`.
3. Keep the Supabase service-role key exclusively in the backend environment as `SUPABASE_SERVICE_ROLE_KEY`. Never expose it to the frontend or commit it.
4. Prepare the PostgreSQL schema before starting the API. The application uses the `users`, `colleges`, `notes`, `question_papers`, `assignments`, `favorites`, `ratings`, and `comments` tables. **This repository does not include SQL schema creation files or versioned database migrations**, and application startup does not create these tables. A fresh Supabase database therefore needs its schema provisioned separately to match the SQL used in `backend/app.py`.
5. In Supabase Storage, create buckets named `documents` and `profiles`, or set `SUPABASE_DOCUMENTS_BUCKET` and `SUPABASE_PROFILES_BUCKET` to your chosen bucket names. The defaults are `documents` and `profiles`. The current upload flows put PDFs in the documents bucket; backend storage access uses the service-role key, so keep that key server-side. The profiles bucket is recognized by the backend storage helper, though the current API does not expose a profile-image upload route.
6. If password-reset emails are needed, configure the SMTP variables and set `FRONTEND_URL` to the correct frontend origin. For local-only testing without SMTP, `RESET_PASSWORD_DEV_MODE=true` can return a development reset URL; do not use that mode in production.

### Optional SQLite data transfer

`backend/migrate_sqlite_to_postgres.py` is a data-transfer helper, not a schema migration. It reads an existing `backend/notes.db` file and copies matching columns for the tables it knows about into tables that must already exist in PostgreSQL. That SQLite database is not included in the repository. Set `DATABASE_URL`, prepare the destination schema first, then run `python migrate_sqlite_to_postgres.py` from `backend\`. Review and back up your data before using it; it does not create tables or transfer files from local uploads into Supabase Storage.

## API reference

All API routes below are implemented by `backend/app.py`. Unless otherwise stated, request data is JSON; the three upload routes use `multipart/form-data` with a `pdf` file field. The `uploader_email`, `user_id`, and similar parameters shown are ordinary request fields/parameters used by the current API.

| Method | Path | Purpose / inputs |
| --- | --- | --- |
| `GET` | `/` | Backend connectivity message. |
| `GET` | `/api/storage-config` | Reports whether storage settings are configured and the bucket names (does not return the key). |
| `GET` | `/api/stats` | Returns student, note, subject, and college counts. |
| `GET` | `/api/colleges` | Lists colleges; optional `search` and `district` query parameters. |
| `GET` | `/api/notes` | Lists notes; optional `uploader_email` query parameter. |
| `GET` | `/api/trending` | Returns the top trending notes. |
| `GET` | `/api/question-papers` | Lists question papers; optional `uploader_email` query parameter. |
| `GET` | `/api/assignments` | Lists assignments; optional `uploader_email` query parameter. |
| `POST` | `/api/upload-note` | Upload a note PDF and its academic metadata. |
| `POST` | `/api/upload-question-paper` | Upload a question-paper PDF and its academic metadata, including year. |
| `POST` | `/api/upload-assignment` | Upload an assignment PDF and its academic metadata, including year and uploader email. |
| `PUT`, `DELETE` | `/api/notes/<note_id>` | Edit note metadata or delete a note. |
| `POST` | `/api/notes/<note_id>/view` | Increment a note's view count. |
| `POST` | `/api/notes/<note_id>/download` | Increment a note's download count. |
| `PUT`, `DELETE` | `/api/question-papers/<paper_id>` | Edit question-paper metadata or delete a paper. |
| `POST` | `/api/question-papers/<paper_id>/view` | Increment a question paper's view count. |
| `POST` | `/api/question-papers/<paper_id>/download` | Increment a question paper's download count. |
| `PUT`, `DELETE` | `/api/assignments/<assignment_id>` | Edit assignment metadata or delete an assignment. |
| `POST` | `/api/assignments/<assignment_id>/view` | Increment an assignment's view count. |
| `POST` | `/api/assignments/<assignment_id>/download` | Increment an assignment's download count. |
| `POST` | `/api/register` | Register with name, email, password, and optional academic information. |
| `POST` | `/api/login` | Sign in with email and password. |
| `POST` | `/api/forgot-password` | Request a password-reset link by email. |
| `POST` | `/api/reset-password` | Set a new password using a reset token. |
| `GET`, `PUT` | `/api/profile` | Read or update a profile; identify the user with the `email` query parameter. |
| `GET`, `PUT` | `/api/profile/<email>` | Read or update a profile for the specified email. |
| `POST`, `GET` | `/api/favorites` | Add a favorite (JSON `user_id`, `note_id`) or list favorites (query `user_id`). |
| `DELETE` | `/api/favorites/<note_id>` | Remove a favorite; provide `user_id` as a query parameter or JSON field. |
| `POST` | `/api/ratings` | Create or update a rating with `user_id`, `note_id`, and a 1–5 `rating`. |
| `GET` | `/api/ratings/<note_id>` | Get a note's average rating and rating count. |
| `GET` | `/api/my-ratings` | List a user's ratings; requires the `user_id` query parameter. |
| `POST` | `/api/comments` | Add a comment with `note_id`, `user_email`, `user_name`, and `comment`. |
| `GET` | `/api/comments/<note_id>` | List comments for a note. |
| `DELETE` | `/api/comments/<comment_id>` | Delete a comment; provide `user_email` as a query parameter or JSON field. |
| `GET` | `/uploads/<path:filename>` | Read a stored file through the backend. |
| `GET` | `/uploads/<path:filename>/download` | Download a stored file through the backend. |

`<note_id>`, `<paper_id>`, `<assignment_id>`, and `<comment_id>` are integer path parameters. Uploaded files are PDFs. The current API identifies users through request values rather than a bearer-token API.

## Deployment

### Render (backend)

1. Create a Render Web Service connected to this repository and set its root directory to `backend`.
2. Use `pip install -r requirements.txt` as the build command.
3. Use `gunicorn app:app` as the start command.
4. Add the backend environment variables from the table above in Render's environment settings. Do not commit them.
5. Configure the Supabase schema and storage buckets before the service starts. The app checks its database on startup.
6. Set `FRONTEND_URL` to the deployed Vercel site origin. Configure the SMTP values if production password-reset email is required.

### Vercel (frontend)

1. Import the repository in Vercel and set the project root directory to `frontend`.
2. Let Vercel install dependencies from `package-lock.json` (or set the install command to `npm ci`).
3. Set the build command to `npm run build` and the output directory to `dist`.
4. Add `VITE_API_BASE_URL` as a Vercel environment variable with the Render service origin, for example `https://<your-render-service>.onrender.com`. This is a public API URL, not a secret.
5. Deploy the frontend.

**Deployment note:** `CollegeSelect.jsx` and `EditNoteModal.jsx` currently contain hard-coded `http://127.0.0.1:5000` API origins instead of using `VITE_API_BASE_URL`. As a result, the college selector and note-edit requests will still target the visitor's own computer in a deployed frontend. Update those references to use the configured API base URL before expecting those features to work on Vercel. This README-only change does not modify application code.

## Screenshots

Add current screenshots to the repository and replace these placeholders before publication:

- **Home page:** `[Add homepage screenshot]`
- **Browse notes:** `[Add notes page screenshot]`
- **Upload resources:** `[Add upload page screenshot]`

## Contributing

Contributions are welcome.

1. Open an issue to report a bug or discuss a substantial change.
2. Fork the repository and create a focused feature branch.
3. Make and test your change. For frontend changes, run `npm run lint` and `npm run build` from `frontend\`.
4. Open a pull request describing the change and any relevant testing. Do not include secrets, local databases, uploaded files, or `.env` files.

## License

This project is distributed under the MIT License. See [LICENSE](./LICENSE) for the full text.

## Contact and support

For bug reports, questions, or feature requests, open an issue in the [GitHub repository](https://github.com/dileepvgowda18/college-notes-hub/issues).
