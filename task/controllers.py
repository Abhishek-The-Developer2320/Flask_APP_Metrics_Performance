from app import db
from models import Task

def get_all_tasks():
    return Task.query.all()

def get_task(task_id):
    return Task.query.get(task_id)

def create_task(title):
    task = Task(title=title)
    db.session.add(task)
    db.session.commit()
    return task

def update_task(task_id, title, completed):
    task = Task.query.get(task_id)
    if task:
        task.title = title
        task.completed = completed
        db.session.commit()
    return task

def delete_task(task_id):
    task = Task.query.get(task_id)
    if task:
        db.session.delete(task)
        db.session.commit()
