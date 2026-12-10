Examination Management Portal (EMP)

A Flask web app where Admin, Examiners and Students manage exams in one place. The Admin sets up courses and exams, examiners create time slots and give marks, and students book a slot and see their result.

Tech Stack
Backend: Flask
Database: SQLite with Flask-SQLAlchemy
Frontend: Jinja2 templates + Bootstrap 5
Auth: Flask session + Werkzeug password hashing
Features

Admin

Add, edit, delete and search courses
Create exams with slot creation and booking dates
Add rubrics (marking criteria) for each exam
Change exam status: Draft → Slot Creation → Booking Open → Closed → Completed
Add, approve or deactivate examiners
View and search students and bookings
Change slot examiner and reschedule bookings
See full exam history of a student

Examiner

Register and wait for admin approval
Update profile
Create, edit and delete own slots (only during slot creation period)
See booked students and give marks rubric-wise with remarks

Student

Register and login
View and filter exams
Book one slot per exam
Cancel booking before the deadline
See booking history and results
Project Structure
examination-management-portal/
├── app.py          # all routes (Admin, Examiner, Student)
├── models.py       # database tables
├── init_db.py      # creates database and default admin
├── templates/      # HTML pages
├── static/         # ER diagram
└── instance/       # emp.db (SQLite database)
How to Run
Clone the repo and go into the folder:
bash
git clone <repo-url>
cd examination-management-portal
(Optional) Create a virtual environment:
bash
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Linux / Mac
Install packages:
bash
pip install flask flask-sqlalchemy
Create the database:
bash
python init_db.py
Start the app:
bash
python app.py
Open http://127.0.0.1:5000 in your browser.
Default Admin Login
Email	Password
admin@emp.local	admin123

Students and examiners can register from the login page. Examiners can log in only after the admin approves them.

Database

There are 8 tables: users, examiner_profiles, courses, examinations, examination_rubrics, examination_slots, bookings and evaluations.

The ER diagram is in static/relation/Examination_Management_Schema.excalidraw.png.

Basic Flow
Admin creates a course and an exam, and adds rubrics.
Admin sets exam status to Slot Creation.
Examiner registers, gets approved and creates slots.
Admin sets exam status to Booking Open.
Student books a slot.
Examiner evaluates the student.
Student checks the result.
Note

If you change any model in models.py, delete instance/emp.db and run python init_db.py again, since the project does not use migrations.
