import os
from alembic import context
from sqlalchemy import create_engine, text
from backend.source import checked_url

if os.getenv('AMIRA_SOURCE_DSN') or os.getenv('AMIRA_TARGET_DSN'):
    raise RuntimeError('Unset source and writer DSNs for migration')
if context.is_offline_mode():
    raise RuntimeError('Target identity must be validated online')
url = checked_url('AMIRA_MIGRATION_DSN','amira_migrator',{'amira_local_target'})
with create_engine(url,hide_parameters=True,connect_args={'connect_timeout':4}).connect() as connection:
    with connection.begin():
        db, user = connection.execute(text('select current_database(), current_user')).one()
        if (db,user)!=('amira_local_target','amira_migrator'):
            raise RuntimeError('Migration identity check failed')
        owned = connection.execute(text("""
            select nspname from pg_namespace
            where nspname in ('amira_clean','amira_audit') and pg_get_userbyid(nspowner)=current_user
        """)).scalars().all()
        if set(owned)!={'amira_clean','amira_audit'}:
            raise RuntimeError('Existing migration schemas must be owned by amira_migrator')
        context.configure(connection=connection,version_table='amira_os_revision',version_table_schema='amira_clean')
        with context.begin_transaction():
            context.run_migrations()
