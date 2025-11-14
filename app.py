from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config
from extensions import db, migrate



def create_app():
    app = Flask(__name__)

    # Load configuration
    app.config.from_object(Config)

    # Initialize database
    db.init_app(app)
    migrate.init_app(app, db) 

    # Import models
    from models import Task

    # Ensure tables exist

    # Register blueprints
    from task.views import task_bp
    app.register_blueprint(task_bp, url_prefix="/")

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(port=5000)
