"""Prompt for local PostgreSQL credentials without persisting them."""
from getpass import getpass
import os
from sqlalchemy import URL
import socket
import uvicorn
from sqlalchemy import create_engine, text

PORT=8765

def port_busy(port):
    with socket.socket() as probe:
        probe.settimeout(.5)
        return probe.connect_ex(('127.0.0.1',port))==0

def check_database(label,dsn):
    """Fail early with a plain message instead of a long traceback."""
    try:
        engine=create_engine(dsn,connect_args={'connect_timeout':4})
        with engine.connect() as connection:
            connection.execute(text('select 1'))
    except Exception as error:
        reason=str(getattr(error,'orig',error)).strip().splitlines()[0][:160]
        raise SystemExit(f'\nتعذّر الاتصال بقاعدة {label}.\n'
            '1) افتحي START_AMIRA_POSTGRES وتأكدي إن خدمة PostgreSQL شغالة (services.msc).\n'
            '2) راجعي رقم البورت واسم المستخدم وكلمة السر.\n'
            f'التفاصيل: {reason}')

def main():
    if port_busy(PORT):
        raise SystemExit(f'البورت {PORT} مشغول. غالبًا AMIRA OS شغال بالفعل: افتحي http://127.0.0.1:{PORT} '
                         'أو اقفلي نافذة التشغيل القديمة وجرّبي تاني.')
    source=input('Source database [amira_training_restore_test]: ').strip() or 'amira_training_restore_test'
    if source not in {'amira_training_restore_test','amira_training_lab'}:
        raise SystemExit('Choose amira_training_restore_test or amira_training_lab.')
    port=input('Local PostgreSQL port [5432]: ').strip() or '5432'
    if not port.isdecimal() or not 1<=int(port)<=65535:
        raise SystemExit('Invalid PostgreSQL port.')
    def local_dsn(role,database):
        return URL.create('postgresql+psycopg',username=role,password=getpass(f'{role} password: '),
                          host='127.0.0.1',port=int(port),database=database).render_as_string(hide_password=False)

    os.environ['AMIRA_MODE']='real'
    os.environ['AMIRA_SOURCE_DSN']=local_dsn('amira_reader',source)
    os.environ['AMIRA_TARGET_DSN']=local_dsn('amira_writer','amira_local_target')
    check_database('المصدر (قراءة فقط)',os.environ['AMIRA_SOURCE_DSN'])
    check_database('نتائج التحليل المحلية',os.environ['AMIRA_TARGET_DSN'])
    uvicorn.run('backend.app:app',host='127.0.0.1',port=PORT,workers=1,access_log=False)

if __name__=='__main__':
    main()
