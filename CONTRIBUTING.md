# Contributing to College Notes Hub

## 1. Welcome

Thank you for your interest in contributing to College Notes Hub! Contributions of all skill levels are welcome, whether you are fixing a bug, improving the interface, or making the project easier to understand.

The project includes a React and Vite frontend, a Python and Flask REST API, and PostgreSQL and Supabase Storage integrations. Please read the project [README](./README.md) to learn about its architecture and current setup.

## 2. Ways to contribute

You can help by:

- Reporting bugs and sharing clear steps to reproduce them.
- Suggesting features that would help students find and share study resources.
- Improving documentation.
- Fixing existing issues.
- Improving the user interface and experience.
- Improving performance, reliability, or security.

## 3. Before you start

1. Read the [README](./README.md), especially its setup, environment, database, and API sections.
2. Search the repository's existing GitHub issues and pull requests to see whether the problem or idea is already being discussed.
3. For major changes, open an issue first and discuss the approach before investing time in implementation. This helps keep proposed work aligned with the project's needs.

## 4. Development setup

1. Fork the repository on GitHub.
2. Clone your fork and enter the project directory. Replace `<your-github-username>` with your GitHub username:

   ```powershell
   git clone https://github.com/<your-github-username>/college-notes-hub.git
   cd college-notes-hub
   ```

3. Install frontend dependencies from the `frontend` directory:

   ```powershell
   cd frontend
   npm ci
   ```

4. Install backend dependencies from the `backend` directory. The following commands are for Windows PowerShell:

   ```powershell
   cd ..\backend
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

5. Configure the local environment files and services you need for your work. The frontend uses `VITE_API_BASE_URL`; the backend requires a PostgreSQL `DATABASE_URL` and may require Supabase Storage and SMTP settings. See [Environment variables](./README.md#environment-variables) and [Supabase, database, and storage setup](./README.md#supabase-database-and-storage-setup) in the README for details. The repository does not include SQL schema creation files or versioned database migrations.
6. Follow the [README's local development instructions](./README.md#local-development) to run the frontend and backend.

Never expose or commit passwords, API keys, database credentials, tokens, or other secrets. In particular, keep the Supabase service-role key on the backend; do not put it in frontend code or any `VITE_*` variable.

## 5. Development guidelines

- Write clean, readable code and use meaningful names for variables, functions, and components.
- Keep each change focused on the issue or feature being addressed.
- Avoid adding dependencies unless they are needed for the change.
- Do not commit `.env` files, database files, uploaded files, or secrets.
- Test your changes before submitting them. For frontend changes, use the existing commands from `frontend`:

  ```powershell
  npm run lint
  npm run build
  ```

- The repository does not currently define a backend test command. For backend changes, explain what you checked and how you verified the behavior in your pull request.

## 6. Branching guidelines

Create a separate branch for each contribution. From the repository root, for example:

```powershell
git switch -c feature/add-note-search
```

Use a short, descriptive branch name. Examples:

- `feature/add-note-search`
- `fix/pdf-download`
- `docs/update-readme`

## 7. Commit message guidelines

Write commit messages that clearly describe the change. Examples:

- `feat: add note search`
- `fix: resolve PDF download issue`
- `docs: update installation instructions`

## 8. Pull request guidelines

When your changes are ready:

1. Push your branch to your fork and open a pull request against the project's repository.
2. Write a clear description of what changed and why.
3. Link any related issue (for example, `Closes #123`) when applicable.
4. Include screenshots or a short recording for user-interface changes.
5. List the tests or other checks you ran, and mention anything you could not verify.
6. Keep the pull request focused. If it addresses several unrelated changes, consider splitting it into separate pull requests.

## 9. Bug reporting

Open a GitHub issue with:

- A concise title and description of the problem.
- Steps to reproduce it, including relevant page, inputs, and actions.
- What you expected to happen and what actually happened.
- Relevant error messages or screenshots, with private information removed.
- Your operating system and browser, when relevant.

Do not include passwords, API keys, database connection strings, personal data, or other secrets in an issue.

## 10. Feature requests

Open a GitHub issue describing the need or problem the feature would address. Explain the proposed behavior and, if useful, include examples or a sketch of the interface. Check existing issues first, and discuss larger changes before beginning implementation.

## 11. Code of conduct

Please communicate respectfully and constructively. Welcome contributors with different backgrounds and experience levels, and keep discussions inclusive and focused on improving the project. Raise disagreements politely and address ideas rather than individuals.

## 12. License

By submitting a contribution, you agree that it is made available under the project's [MIT License](./LICENSE).
