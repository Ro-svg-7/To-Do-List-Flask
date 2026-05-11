from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Boolean, select
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, logout_user, login_user, current_user, login_required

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

class User(db.Model, UserMixin):
    def __init__(self, email:str, name:str, password:str):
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

    def __init__(self, name:str, description:str, user:User):
        self.name = name
        self.description = description
        self.user = user
    __tablename__ = 'workspaces'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(String(250), nullable=False)

    #Foreign Key
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey('users.id'))

    #Relationships
    user = relationship("User", back_populates="workspaces")
    tasks = relationship("Task", back_populates="workspace", cascade="all, delete")

class Task(db.Model):
    def __init__(self, title:str, description:str, deadline:datetime, priority:int, workspace_id:int, user_id:int):
        self.title = title
        self.description = description
        self.deadline = deadline
        self.priority = priority
        self.workspace_id = workspace_id
        self.user_id = user_id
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
    user = relationship("User", back_populates="tasks")

@login_manager.user_loader
def load_user(user_id):
     return db.session.execute(
          db.select(User).where(User.id == int(user_id))
     ).scalar()

with app.app_context():
    db.create_all()

def get_user_workspaces():
    return db.session.execute(
         select(Workspace).where(Workspace.user_id == current_user.id)
    ).scalars().all()

@app.route('/')
@login_required
def homepage():
    tasks = current_user.tasks
    workspaces = current_user.workspaces
    total_tasks = len(tasks)

    completed_tasks = len(
         [task for task in tasks if task.status == "completed"]
    )
    pending_tasks = len(
         [task for task in tasks if task.status == "pending"]
    )

    recent_tasks = sorted(
         tasks,
         key=lambda task: task.deadline
    )[:3]

    return render_template('index.html',
                           total_tasks=total_tasks,
                           completed_tasks=completed_tasks,
                           pending_tasks=pending_tasks,
                           recent_tasks=recent_tasks,
                           workspaces=workspaces)

@app.route('/workspace', methods=["GET","POST"])
@login_required
def workspace():
    if request.method == "POST":
        name = request.form.get("name","")
        description = request.form.get("description", "")

        if not name or not description:
            flash("Please fill all the required fields", "danger")
            return redirect(url_for('new_workspace'))
        
        user = current_user
        workspace = Workspace(name=name, description=description, user=user) #type:ignore
        db.session.add(workspace)
        db.session.commit()
        flash("Workspace created successfully", "success")
        return redirect(url_for('workspace'))

    workspaces = current_user.workspaces

    return render_template('workspace.html', workspaces=workspaces)

@app.route('/workspace/<int:workspace_id>')
@login_required
def workspace_detail(workspace_id):
   
    workspace = db.get_or_404(Workspace, workspace_id)
        
    if workspace.user_id != current_user.id:
        flash("You do not have access to this workspace", "danger")
        return redirect(url_for('workspace'))
        
    tasks = workspace.tasks

    total_tasks = len(tasks)
    completed_tasks = len([task for task in tasks if task.status == "completed"])
    pending_tasks  = len([task for task in tasks if task.status == "pending"])

    tasks= sorted(
        workspace.tasks,
        key=lambda task:task.deadline
    )
    return render_template('workspace-detail.html', workspace=workspace, tasks=tasks, total_tasks=total_tasks, completed_tasks=completed_tasks, pending_tasks=pending_tasks,
                           )
@app.route('/complete-task/<int:workspace_id>', methods=["POST"])
@login_required
def complete_task(task_id):
    task = db.get_or_404(Task, task_id)

    if task.user_id != current_user.id:
        flash("You do not have permission to update this task.", "danger")
        return redirect(url_for('workspace'))
    
    task.status = "completed" if task.status == "pending" else "pending"
    db.session.commit()

    referrer = request.referrer
    if referrer:
        return redirect(referrer)
    return redirect(url_for('homepage'))

@app.route('/register', methods=["GET", "POST"])
def register():
        if request.method == "POST":
            email = request.form.get("email", "")
            name = request.form.get("name", "")
            password = request.form.get("password", "")

            existing_user = db.session.execute(
                  select(User).where(User.email == email)
            ).scalar()

            if existing_user:
                flash("User already exists. Please log in instead.")
                return redirect(url_for('login'))
    
            hashed_password = generate_password_hash(password)

            new_user = User(
                email=email,
                name=name,
                password=hashed_password)
            db.session.add(new_user)
            db.session.commit()

            login_user(new_user)

            return redirect(url_for('homepage'))
        return render_template('register.html')

@app.route('/login', methods=["POST", "GET"])
def login():
        if request.method == "POST":
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            
            user = db.session.execute(
                 select(User).where(User.email == email)
            ).scalar()

            if not user:
                flash("User Not Found","error")
                return redirect(url_for('register'))
            
            if not check_password_hash(user.password, password):
                 flash("Wrong Password", "error")
                 return redirect(url_for('login'))
        
            login_user(user)
            return redirect(url_for('workspace'))
        return render_template('login.html')

@app.route('/logout')
def logout():
     logout_user()
     return redirect(url_for('login'))

@app.route('/new-task', methods=["GET","POST"])
@login_required
def new_task():
        workspaces = get_user_workspaces()
        if request.method == "POST":
            title = request.form.get("title", "")
            description = request.form.get("description", "")
            deadline_str = request.form.get("deadline", "")
            priority = int(request.form.get("priority") or 1)
            workspace_id = request.form.get("workspace_id")

            if not title or not deadline_str or not workspace_id:
                flash("Please fill in all the required fields", "danger")
                return redirect(url_for('new-task', workspaces=workspaces))
            
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d")

            new_task = Task(
                title=title,
                description=description,
                deadline=deadline,
                priority=priority,
                workspace_id=workspace_id, #type:ignore
                user_id=current_user.id  
            )
            db.session.add(new_task)
            db.session.commit()

            flash("Task created successfully","success")
            return redirect(url_for('homepage'))
        return render_template('new-task.html', workspaces=workspaces)

@app.route('/delete-task/<int:task_id>', methods=["POST"])
@login_required
def delete_task(task_id):
    task = db.get_or_404(Task, task_id)

    if task.user_id != current_user.id:
        flash("You don't have permission to delete that task.", "danger")
        return redirect(url_for('workspace'))
    
    workspace_id = task.workspace_id
    db.session.delete(task)
    db.session.commit()

    flash("Task deleted successfully", "success")

    return redirect(url_for("workspace_detail", workspace_id=workspace_id))

@app.route("/edit-task/<int:task_id>", methods=["GET","POST"])
@login_required
def edit_task(task_id):
    task = db.get_or_404(Task, task_id)

    if task.user_id != current_user.id:
        flash("You don't have permission to edit this task.", "danger")
        return redirect(url_for('workspace'))
    
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description","").strip()
        deadline_str = request.form.get("deadline", "")
        priority = int(request.form.get("priority",1))
        status = request.form.get("status", "pending")

        if not title or not deadline_str:
            flash("Title and deadline are required", "danger")
            return redirect(url_for('workspace_detail', workspace_id=task.workspace_id))
        
        task.title = title
        task.description=description
        task.deadline=datetime.strptime(deadline_str, "%Y-%m-%d")
        task.priority=priority
        task.status=status

        db.session.commit()

        flash("Task Updated Successfully.", "success")
        return redirect(
            url_for(
                'workspace_detail', workspace_id=task.workspace_id
            )
        )
    return render_template('edit-task.html', task=task)

@app.route('/new-workspace', methods=["GET","POST"])
@login_required
def new_workspace():
    if request.method == "POST":
        name=request.form.get("name", "")
        description=request.form.get("description","")

        if not name:
            flash("Workspace name is required", "error")
            return redirect(url_for('new_workspace'))

        workspace = Workspace(
            name=name,
            description=description,
            user=current_user  #type:ignore
            )
        
        db.session.add(workspace)
        db.session.commit()
        flash("Workspace created successfully", "success")

        return redirect(url_for('workspace'))   

    return render_template('new-workspace.html')

@app.route('/delete/<int:workspace_id>', methods=["POST"])
@login_required
def delete_workspace(workspace_id):
    workspace = db.get_or_404(Workspace, workspace_id)

    if workspace.user_id != current_user.id:
        flash("You don't have permission to delete this workspace.","danger")
        return redirect(url_for('workspace'))
    
    db.session.delete(workspace)
    db.session.commit()
    flash(f"Workspace {workspace.name} deleted successfully.", "success")

    return redirect(url_for('workspace'))

if __name__ == "__main__":
      app.run(debug=True)