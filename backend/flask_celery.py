"""
Flask-Celery integration for the AlgoBridge trading platform.
"""

from celery import Celery
import os

# Create a single Celery instance to be shared across the application
celery = Celery('algobridge')

def make_celery(app):
    """
    Configure and initialize the shared Celery instance with the Flask app context.
    """
    # Use Redis URL from config or environment
    redis_url = app.config.get('REDIS_URL', os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
    
    celery.conf.update(
        broker=redis_url,
        result_backend=redis_url,
        include=['backend.api.backtesting'],  # Point to the module where tasks will be defined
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
    app.celery = celery
    return celery