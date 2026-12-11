import logging

from procrastinate.contrib.django import app

from demo.services import delete_expired_demos

logger = logging.getLogger(__name__)


@app.periodic(cron="*/15 * * * *")
@app.task
def remove_expired_demos(timestamp: int) -> None:
    count = delete_expired_demos()
    if count:
        logger.info("%s abgelaufene Demos gelöscht", count)
