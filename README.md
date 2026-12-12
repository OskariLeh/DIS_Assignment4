# Assignment 4 – SQL + NoSQL with replication

A Tkinter app showing sales transactions stored in PostgreSQL and MongoDB. Each row is placed by its Transaction_ID number mod 3:

- `0`: Postgres only
- `1`: Mongo only
- `2`: both databases

Creates, updates and deletes are written synchronously to every database that owns the row.

## Local setup

Requires Docker and Python 3.

```powershell
# 1. Start the databases
docker compose up -d

# 2. Create a virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# 3. Load the CSV into the databases (first run only)
.venv\Scripts\python -c "import app; app.initialize_dbs()"

# 4. Start the app
.venv\Scripts\python gui.py
```

To reload the data from the CSV later, use the **Reset databases** button in the app.

To stop the databases, run `docker compose down`. Add `-v` to also delete the stored data.

## AI use

Claude code was used as a coding assistant to complete this assignment


