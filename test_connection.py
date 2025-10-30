import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Load your .env variables
load_dotenv()

DATABASE_URL = os.getenv("postgresql://postgres:Dwidudu123!@db.htwcrkfvthumyhmijajf.supabase.co:5432/postgres")

if not DATABASE_URL:
    print("❌ No DATABASE_URL found in .env — please check file name and location.")
    exit()

try:
    # Try connecting
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    print("✅ Connected to Supabase successfully!")
    conn.close()

except Exception as e:
    print("❌ Failed to connect:")
    print(e)
