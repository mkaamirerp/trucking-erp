"""Load the REAL tenant baseline (alembic_tenant/versions/tenant_baseline.py upgrade()) into a DISPOSABLE database.
Reads the migration file only; alembic is replaced by a shim whose op.execute runs the SQL on the given connection.
Usage: PGHOST=.. PGPASSWORD=.. python3 load_baseline.py <dbname>   (refuses any host that is not an email-validation container)"""
import importlib.util, os, sys, types
import psycopg2

def load(conn, path="alembic_tenant/versions/tenant_baseline.py"):
    shim = types.ModuleType("alembic"); op = types.SimpleNamespace()
    cur = conn.cursor(); n = [0]
    def execute(sql, *a, **k):
        cur.execute(str(sql)); n[0] += 1
    op.execute = execute
    op.get_bind = lambda: conn
    shim.op = op; sys.modules["alembic"] = shim
    spec = importlib.util.spec_from_file_location("tenant_baseline", path); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); m.upgrade(); conn.commit()
    return n[0]

if __name__ == "__main__":
    c = psycopg2.connect(host=os.environ["PGHOST"], user="postgres", dbname=sys.argv[1], password=os.environ["PGPASSWORD"])
    print("statements executed:", load(c))
