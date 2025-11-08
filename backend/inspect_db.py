from app.core import database
from sqlalchemy import inspect

print('engine url =', database.engine.url)
print('metadata tables BEFORE import:', list(database.Base.metadata.tables.keys()))
# import model to register
try:
    import app.models.session_metrics as m
    print('imported model:', m.SessionMetrics.__tablename__)
except Exception as e:
    print('import error:', e)
print('metadata tables AFTER import:', list(database.Base.metadata.tables.keys()))
inspector = inspect(database.engine)
print('inspector BEFORE:', inspector.get_table_names())
print('running create_all()')
database.init_db()
inspector2 = inspect(database.engine)
print('inspector AFTER:', inspector2.get_table_names())
# query pg_tables
conn = database.engine.connect()
cursor = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public';")
res = cursor.fetchall()
print('pg_tables rows:', res)
conn.close()
print('done')
