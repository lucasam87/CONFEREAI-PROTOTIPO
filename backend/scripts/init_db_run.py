from app.core.database import init_db
import traceback

print('Calling init_db()...')
try:
    init_db()
    print('init_db() completed successfully')
except Exception as e:
    print('init_db() raised:', e)
    traceback.print_exc()
