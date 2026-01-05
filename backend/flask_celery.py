"""
Flask-Celery integration for the AlgoBridge trading platform.
Converted from the original FastAPI/Celery setup to work with Flask.
"""

from celery import Celery
import os

def make_celery(app):
    """
    Create and configure Celery to work with Flask application context.
    """
    # Use Redis URL from config or environment
    redis_url = app.config.get('REDIS_URL', os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
    
    celery = Celery(
        app.import_name,
        broker=redis_url,
        result_backend=redis_url,
        include=['backend.tasks']  # Include task modules
    )
    
    # Update configuration
    celery.conf.update(
        result_expires=3600,
        task_track_started=True,
        task_serializer='json',
        result_serializer='json',
        accept_content=['json'],
        timezone='UTC',
        enable_utc=True,
        broker_connection_retry_on_startup=True
    )

    class ContextTask(celery.Task):
        """Make celery tasks work with Flask app context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery