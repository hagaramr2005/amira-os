"""Load the SQL fixture into a disposable cluster. Never run against an existing business cluster."""
import os
from pathlib import Path
import psycopg

path=Path(__file__).parent
connection=psycopg.connect(os.environ['AMIRA_DISPOSABLE_PG_DSN'],autocommit=True)
try:
    sql=[]
    def flush():
        if sql:
            connection.execute('\n'.join(sql),prepare=False)
            sql.clear()
    for line in (path/'postgres_fixture.sql').read_text(encoding='utf-8').splitlines():
        if line.startswith('\\connect '):
            flush()
            connection.close()
            connection=psycopg.connect(os.environ['AMIRA_DISPOSABLE_PG_DSN'],dbname=line.split()[1],autocommit=True)
        elif line.strip() and not line.startswith('--'):
            sql.append(line)
            if line.endswith(';'):
                flush()
    flush()
    connection.execute((path.parent/'scripts'/'source_grants.sql').read_text(encoding='utf-8'),prepare=False)
finally:
    connection.close()
