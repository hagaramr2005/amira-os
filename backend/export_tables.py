"""Export each user table in an operator-authorized local source to a separate CSV."""
import argparse
import csv
from getpass import getpass
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from psycopg import sql

SOURCES=('amira_training_restore_test','amira_training_lab')

def export_tables(connection, destination):
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    database=connection.execute('SELECT current_database()').fetchone()[0]
    if database not in SOURCES:
        raise ValueError('Choose the AMIRA source database.')
    tables=connection.execute("""
        SELECT n.nspname,c.relname
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('r','p') AND NOT c.relispartition
          AND n.nspname NOT IN ('information_schema','pg_catalog')
          AND n.nspname NOT LIKE 'pg_%'
        ORDER BY 1,2
    """).fetchall()
    if destination.exists():
        raise FileExistsError(destination)
    entries=[]
    with TemporaryDirectory(dir=destination.parent,prefix='.amira-export-') as folder:
        staging=Path(folder)/'tables'
        staging.mkdir()
        for index,(schema,table) in enumerate(tables,1):
            name=f'{index:03}.csv'
            query=sql.SQL("COPY (SELECT * FROM {}) TO STDOUT WITH (FORMAT CSV, HEADER TRUE, ENCODING 'UTF8')").format(sql.Identifier(schema,table))
            with (staging/name).open('xb') as file,connection.cursor().copy(query) as copy:
                for block in copy:
                    file.write(block)
            entries.append((name,schema,table))
        with (staging/'manifest.csv').open('x',encoding='utf-8-sig',newline='') as file:
            writer=csv.writer(file)
            writer.writerow(('file','schema','table'))
            writer.writerows(entries)
        staging.rename(destination)
    return len(entries)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path,help='New directory for confidential CSV exports')
    parser.add_argument('--database',choices=SOURCES,default=SOURCES[0])
    parser.add_argument('--port',type=int,default=5432)
    parser.add_argument('--user',default='postgres')
    args=parser.parse_args()
    if args.destination.exists():
        parser.error('Choose a new destination directory.')
    with psycopg.connect(host='127.0.0.1',port=args.port,dbname=args.database,user=args.user,
                         password=getpass(f'{args.user} password: '),connect_timeout=5) as connection:
        count=export_tables(connection,args.destination)
    print(f'Export finished: {count} table CSVs and manifest.csv.')

if __name__=='__main__':
    main()
