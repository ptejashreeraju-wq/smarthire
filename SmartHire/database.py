from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")

client = MongoClient(MONGO_URI)
db = client["SmartHireDB"]

def test_connection():
    try:
        client.admin.command("ping")
        return True
    except Exception as e:
        print("Database Error:", e)
        return False