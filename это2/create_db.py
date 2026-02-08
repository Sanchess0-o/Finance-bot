import sqlite3

def create_db():
    conn = sqlite3.connect('db.db')
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS finance(
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        user_id INTEGER NOT NULL, 
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        trans_type TEXT NOT NULL,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()

if __name__ == '__main__':
    create_db()
    print("Database created successfully!")