# Botany Buddy

A plant-care web app (Python Flask + SQLite): track watering, a plant journal, calendar, statistics, plant catalogue, plant doctor and more.

## Run it on your laptop
1. Install [Python 3.10+](https://www.python.org/downloads/) (tick "Add Python to PATH" on Windows).
2. Download this project (green **Code** button > **Download ZIP**) and unzip it, or `git clone` it.
3. Open a terminal in the project folder and run:
   ```
   pip install -r requirements.txt
   copy .env.example .env      (Mac/Linux: cp .env.example .env)
   python app.py
   ```
4. Open http://127.0.0.1:5000 and register an account.

The database (`botany.db`) is created automatically on first run, with the plants from `catalogue.csv`.

## Optional features (add keys to `.env`)
- `PLANTNET_API_KEY` - identify a plant from a photo
- `ANTHROPIC_API_KEY` - the "Ask Botany Buddy" assistant
- `SMTP_*` - email reminders
- `ADMIN_EMAILS=you@example.com` - who can open `/admin` to add plants to the catalogue
