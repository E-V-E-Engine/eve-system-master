import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

host = os.getenv("DB_HOST")
port = int(os.getenv("DB_PORT", default=5432))
user = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")
dbname = os.getenv("DB_NAME")
sslcert = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.getenv("DB_SSL_CA", "ca.pem"))

print(f"Connecting to: {host}:{port}/{dbname}")
print(f"SSL Cert: {sslcert}")
print(f"User: {user}")

try:
    conn = psycopg2.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=dbname,
        sslmode="require",
        sslrootcert=sslcert,
        connect_timeout=5
    )
    print("SUCCESS: Connected to Aiven Production DB successfully!")
    conn.close()
except Exception as e:
    print("FAILED to connect:", str(e))

