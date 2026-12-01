"""Transactional state and append-only audit, isolated from source credentials."""
import os
from pathlib import Path
from contextvars import ContextVar
from functools import lru_cache
from threading import RLock
from sqlalchemy import Column, Integer, JSON, String, MetaData, Table, create_engine, insert, select, text, update
from backend.source import MODE, checked_url

lock = RLock()
real = MODE == 'real'
metadata = MetaData()
state_table = Table('os_runtime_state', metadata, Column('id', Integer, primary_key=True, autoincrement=False),
                    Column('payload', JSON, nullable=False), schema='amira_clean' if real else None)
audit_table = Table('os_review_audit', metadata, Column('id', Integer, primary_key=True),
                    Column('payload', JSON, nullable=False), schema='amira_audit' if real else None)

@lru_cache(maxsize=1)
def engine_for_mode():
    if real:
        return create_engine(checked_url('AMIRA_TARGET_DSN','amira_writer',{'amira_local_target'}),
                             connect_args={'connect_timeout':4},hide_parameters=True)
    path = Path(os.getenv('AMIRA_DEMO_DB','runtime/demo.sqlite3')).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    return create_engine(f'sqlite:///{path}')


def initialize():
    if real:
        with engine_for_mode().connect() as conn:
            if tuple(conn.execute(text('select current_database(), current_user')).one()) != ('amira_local_target','amira_writer'):
                raise RuntimeError('Target identity failed')
    else:
        metadata.create_all(engine_for_mode())
        with engine_for_mode().begin() as conn:
            conn.execute(text('INSERT OR IGNORE INTO os_runtime_state (id,payload) VALUES (1,:payload)'),
                         {'payload':'{"jobs":[],"reviews":{}}'})

def read():
    if workspace.get():
        with file_engine().connect() as conn:
            return conn.execute(select(imports.c.state).where(imports.c.key==workspace.get())).scalar_one()
    with engine_for_mode().connect() as conn:
        return conn.execute(select(state_table.c.payload).where(state_table.c.id==1)).scalar_one()

def change(callback):
    if workspace.get():
        key=workspace.get()
        with lock,file_engine().begin() as conn:
            payload=conn.execute(select(imports.c.state).where(imports.c.key==key)).scalar_one()
            event=callback(payload)
            conn.execute(update(imports).where(imports.c.key==key).values(state=payload))
            if event is not None:
                conn.execute(insert(file_events).values(workspace=key), [{'payload': row} for row in (event if isinstance(event, list) else [event])])
        return
    with lock, engine_for_mode().begin() as conn:
        query = select(state_table.c.payload).where(state_table.c.id==1)
        if real:
            query = query.with_for_update()
        payload = conn.execute(query).scalar_one()
        event = callback(payload)
        conn.execute(update(state_table).where(state_table.c.id==1).values(payload=payload))
        if event is not None:
            conn.execute(insert(audit_table), [{'payload': row} for row in (event if isinstance(event, list) else [event])])

def audit():
    if workspace.get():
        with file_engine().connect() as conn:
            return list(conn.execute(select(file_events.c.payload).where(file_events.c.workspace==workspace.get()).order_by(file_events.c.id.desc()).limit(100)).scalars())
    with engine_for_mode().connect() as conn:
        return list(conn.execute(select(audit_table.c.payload).order_by(audit_table.c.id.desc()).limit(100)).scalars())

# File workspaces are separate from the connected PostgreSQL source and target.
workspace = ContextVar('file_workspace', default=None)
file_metadata = MetaData()
imports = Table('file_imports',file_metadata,
    Column('key', String(32),primary_key=True),
    Column('info',JSON,nullable=False),Column('snapshot',JSON,nullable=False),Column('state',JSON,nullable=False))
file_events = Table('file_events',file_metadata,Column('id',Integer,primary_key=True),
    Column('workspace',String(32),nullable=False,index=True),Column('payload',JSON,nullable=False))
MAX_WORKSPACES = 20

@lru_cache(maxsize=1)
def file_engine():
    path=Path(os.getenv('AMIRA_FILE_DB',f'runtime/imports-{MODE}.sqlite3')).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    database=create_engine(f'sqlite:///{path}')
    file_metadata.create_all(database)
    return database

def file_info(key=None):
    key=key or workspace.get()
    with file_engine().connect() as conn:
        return conn.execute(select(imports.c.info).where(imports.c.key==key)).scalar_one_or_none()

def file_list():
    with file_engine().connect() as conn:
        return sorted(conn.execute(select(imports.c.info)).scalars(),key=lambda row:row['at'],reverse=True)

def file_snapshot():
    with file_engine().connect() as conn:
        return conn.execute(select(imports.c.snapshot).where(imports.c.key==workspace.get())).scalar_one()

def create_file(info, dataset, job):
    with lock,file_engine().begin() as conn:
        if len(conn.execute(select(imports.c.key)).all())>=MAX_WORKSPACES:
            return False
        conn.execute(insert(imports).values(key=info['id'],info=info,snapshot=dataset,state={'jobs':[job],'reviews':{}}))
        return True

def recover_files(recover):
    for file in file_list():
        token=workspace.set(file['id'])
        try:
            change(recover)
        finally:
            workspace.reset(token)
