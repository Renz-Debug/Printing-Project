# db_config.py
import pymysql

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "printdb",
}

def get_db_connection():
    return pymysql.connect(**DB_CONFIG)

print("SQL CONNECTED!")