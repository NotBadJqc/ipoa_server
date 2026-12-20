import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import db
with db.get_conn() as c:
    c.execute("UPDATE ipoa_users SET role='superadmin' WHERE username='admin'")
    print('updated')
