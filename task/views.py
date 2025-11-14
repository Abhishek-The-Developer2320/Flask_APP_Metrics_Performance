from flask import Blueprint, render_template, request, redirect, url_for
from .controllers import get_all_tasks, create_task, get_task, update_task, delete_task

task_bp = Blueprint('task', __name__, template_folder='../templates')

@task_bp.route('/')
def index():
    tasks = get_all_tasks()
    # compute simple statistics for the UI
    total = len(tasks) if tasks is not None else 0
    completed = sum(1 for t in tasks if getattr(t, 'completed', False)) if tasks is not None else 0
    pending = total - completed
    stats = {
        'total_tasks': total,
        'completed_tasks': completed,
        'pending_tasks': pending,
    }
    return render_template('tasks/list.html', tasks=tasks, stats=stats)

@task_bp.route('/add', methods=['GET', 'POST'])
def add():
    if request.method == 'POST':
        title = request.form['title']
        create_task(title)
        return redirect(url_for('task.index'))
    return render_template('tasks/add.html')

@task_bp.route('/edit/<int:task_id>', methods=['GET', 'POST'])
def edit(task_id):
    task = get_task(task_id)
    if request.method == 'POST':
        title = request.form['title']
        completed = 'completed' in request.form
        update_task(task_id, title, completed)
        return redirect(url_for('task.index'))
    return render_template('tasks/edit.html', task=task)

@task_bp.route('/delete/<int:task_id>', methods=['POST'])
def delete(task_id):
    delete_task(task_id)
    return redirect(url_for('task.index'))
