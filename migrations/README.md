# Migrations

Run `make migrate` (or `python -m app.core.migrate`).

Add a file `versions/NNNN_description.py` with:

```python
revision = "NNNN_description"

def upgrade(conn):
    conn.exec_driver_sql("ALTER TABLE ...")
```

Revisions run in file-name order and are recorded in `schema_version`.
Never edit a migration that has been applied in production; add a new one.
