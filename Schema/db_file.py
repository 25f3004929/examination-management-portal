import sqlite3

def db_setup():

    conn = sqlite3.connect("examination_managemen.db")
    cursor = conn.cursor()

    # enable foreign keys in sqlite3
    cursor.execute("PRAGMA foreign_keys = ON;")

    cursor.execute('''
                CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT CHECK(role IN ('Admin', 'Examiner', 'Student')) NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

    cursor.execute('''
                    CREATE TABLE IF NOT EXISTS examiner_profiles(
                    examiner_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    contact_details TEXT,
                    department TEXT,
                    status TEXT CHECK(status IN('Active', 'Inactive')) DEFAULT 'Active',
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )''')
    
    cursor.execute('''
                CREATE TABLE IF NOT EXISTS courses(
                course_id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_code TEXT UNIQUE NOT NULL,
                course_name TEXT NOT NULL,
                description TEXT,
                status TEXT CHECK(status IN('Active', 'Inactive')) DEFAULT 'Active',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

    cursor.execute('''
                CREATE TABLE IF NOT EXISTS examinations(
                exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER,
                examination_name TEXT NOT NULL,
                exam_type TEXT CHECK(exam_type IN('Viva', 'Practical', 'Project Demo', 'Assessment')) NOT NULL,
                duration INTEGER NOT NULL,
                max_marks INTEGER NOT NULL,
                slot_creation_start_date TEXT,
                slot_creation_end_date TEXT,
                slot_booking_start_date TEXT,
                slot_booking_end_date TEXT,
                status TEXT CHECK(status IN('Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed')) DEFAULT 'Draft',
                FOREIGN KEY (course_id) REFERENCES courses(course_id)
            )''')

    cursor.execute('''
                CREATE TABLE IF NOT EXISTS examination_rubrics(
                rubric_id INTEGER PRIMARY KEY AUTOINCREMENT,
                examination_id INTEGER,
                criteria_name TEXT NOT NULL,
                max_marks INTEGER NOT NULL,
                weightage REAL NOT NULL,
                description TEXT,
                FOREIGN KEY (examination_id) REFERENCES examinations(exam_id)
            )''')

    cursor.execute('''
                CREATE TABLE IF NOT EXISTS examination_slots(
                slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                examination_id INTEGER,
                examiner_id INTEGER,
                date TEXT NOT NULL,
                start_time TEXT,
                end_time TEXT,
                max_student_capacity INTEGER NOT NULL,
                available_seats INTEGER NOT NULL,
                status TEXT CHECK(status IN('Available', 'Full', 'Cancelled', 'Completed')) DEFAULT 'Available',
                FOREIGN KEY (examination_id) REFERENCES examinations(exam_id),
                FOREIGN KEY (examiner_id) REFERENCES examiner_profiles(examiner_id)
            )''')
    
    cursor.execute('''
                CREATE TABLE IF NOT EXISTS bookings(
                booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER,
                slot_id INTEGER,
                booking_date TEXT DEFAULT CURRENT_TIMESTAMP,
                status TEXT CHECK(status IN('Booked', 'Cancelled', 'Completed')) DEFAULT 'Booked',
                FOREIGN KEY (student_id) REFERENCES users(id),
                FOREIGN KEY (slot_id) REFERENCES examination_slots(slot_id)
            )''')

    cursor.execute("SELECT id from users where role='Admin'")

    # Admin seeding
    if not cursor.fetchone():
        cursor.execute('''
                INSERT INTO users (name, email, password_hash, role) 
                VALUES(?, ?, ?, ?)
            ''', ("System Admin", "admin@system.local", "password_321", "Admin"))
        print("Schema has been created and Admin has been assigned.")
    else:
        print("Admin already exists, and schema verified.")

    conn.commit()
    conn.close()
    
# this snippet is to auto execution of db_setup function | NOTE: but it won't autorun when we call this file to another files.
if __name__ == "__main__":
    db_setup()