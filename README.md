# Insurance Client Management - Flask Workspace

This workspace is scaffolded for a Flask app using SQLAlchemy and related extensions.

Quick setup (PowerShell):

```powershell
# create and activate venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# install requirements
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run locally:

```powershell
# copy .env.example to .env and set DATABASE_URL
python run.py
```

Migrations (Flask-Migrate / Alembic):

```powershell
$env:FLASK_APP = 'run.py'
python -m flask db init    # first-time only
python -m flask db migrate -m "init"
python -m flask db upgrade
```

Notes and recommended extras:

- Use `psycopg2-binary` for PostgreSQL in development; in production build with system `psycopg2`.
- Consider adding `Flask-RESTful` or `Flask-Smorest` for REST APIs.
- Add `Sentry` or other error reporting for production.
- Add `pre-commit`, `black`, and `flake8` for code quality.
- Use `Docker` for consistent dev/prod environments.

If you want, I can now:

- apply the `models.py` changes from your `models_test.py` into `app/models.py`,
- create Alembic migration stubs, or
- add example auth (Flask-Security) setup and a sample API endpoint.
