from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Boolean, select
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, Login_user

app = Flask(__name__)
app.secret_key = 'my-secret-keyy'

login_manager =LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' #type:ignore

class Base(DeclarativeBase):
       pass
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///db.sqlite3'
db = SQLAlchemy(model_class=Base)
db.init_app(app)

class Users(db.Model):
    def __init__(self, email, name, password):
        self.email = email
        self.name = name
        self.password = password

    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    password: Mapped[str] = mapped_column(String(250), nullable=False)
    email: Mapped[str] = mapped_column(String(250), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)

    #Relationships
    workspaces = relationship("Workspace", back_populates="user", cascade="all, delete")
    tasks = relationship("Task", back_populates="user", cascade="all, delete")

class Workspace(db.Model):
    __tablename__ = 'workspaces'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=False)

    #Foreign Key
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey('users.id'))

    #Relationships
    user = relationship("Users", back_populates="workspaces")
    tasks = relationship("Task", back_populates="workspace", cascade="all, delete")

class Task(db.Model):
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=True)
    status: Mapped[str] = mapped_column(String(250), default="pending")
    priority: Mapped[int] = mapped_column(Integer, default=0)
    deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    #Foreign Keys
    workspace_id: Mapped[int] = mapped_column(Integer, ForeignKey('workspaces.id'))
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey('users.id'))

    #Relationships
    workspace = relationship("Workspace", back_populates="tasks")
    user = relationship("Users", back_populates="tasks")

with app.app_context():
    db.create_all()

@app.route('/')
def homepage():
     return render_template('index.html')

@app.route('/workspace')
def workspace():
     return "workspace"

@app.route('/login')
def login():
        return render_template('login.html')

@app.route('/register', methods=["GET", "POST"])
def register():
        if request.method == "POST":
            email = request.form.get("email", "")
            name = request.form.get("name", "")
            password = request.form.get("password", "")

            existing_user = db.session.execute(
                  select(Users).where(Users.email == email)
            ).scalar()

            if existing_user:
                flash("User already exists. Please log in instead.")
                return redirect(url_for('Login'))
    
            hashed_password = generate_password_hash(password)

            new_user = Users(
                email=email,
                name=name,
                password=hashed_password)
            db.session.add(new_user)
            db.session.commit()

            return redirect(url_for('homepage'))
        return render_template('register.html')

@app.route('/new-day')
def new_day():
        return render_template('new-day.html')

@app.route('/new-workspace')
def new_workspace():
        return render_template('new-workspace.html')

if __name__ == "__main__":
      app.run(debug=True)