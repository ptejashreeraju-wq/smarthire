from database import test_connection

if test_connection():
    print("SmartHire database is ready!")
else:
    print("Database connection needs checking.")