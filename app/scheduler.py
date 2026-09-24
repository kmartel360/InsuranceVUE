"""In-process daily scheduler for marketing automations.

Runs ``run_daily_automations_core()`` once per day so recurring automations
(renewal reminders, win-back, welcome, birthday, prospect x-date) get queued
automatically without a manual "Run Daily" click. No external cron/Celery
infra required.

Caution: if the app runs behind multiple worker processes (e.g. gunicorn
with -w > 1), each worker starts its own scheduler, which would queue
duplicate emails. Set ENABLE_MARKETING_SCHEDULER=0 on all but one worker/
instance in that deployment, or set it only on a dedicated single-worker
process.
"""
import logging
import os

logger = logging.getLogger(__name__)

_scheduler = None


def init_scheduler(app):
    """Start the background scheduler, unless explicitly disabled via env var."""
    global _scheduler

    if os.environ.get('ENABLE_MARKETING_SCHEDULER', '1').strip() == '0':
        logger.info('Marketing scheduler disabled via ENABLE_MARKETING_SCHEDULER=0')
        return

    # Avoid starting twice under Flask's debug reloader (which spawns a child process).
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
        pass  # fall through and start below
    else:
        return

    if _scheduler is not None:
        return

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        logger.warning('APScheduler not installed — marketing automations will not run automatically.')
        return

    def _job():
        with app.app_context():
            from app.api.marketing import run_daily_automations_core
            try:
                result = run_daily_automations_core()
                logger.info('Marketing scheduler: queued=%s skipped=%s', result.get('queued'), result.get('skipped'))
            except Exception:
                logger.exception('Marketing scheduler run failed')

    hour = int(os.environ.get('MARKETING_SCHEDULER_HOUR', '7'))
    minute = int(os.environ.get('MARKETING_SCHEDULER_MINUTE', '0'))

    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(_job, 'cron', hour=hour, minute=minute, id='marketing_run_daily', replace_existing=True)
    _scheduler.start()
    logger.info('Marketing scheduler started — daily run at %02d:%02d', hour, minute)
