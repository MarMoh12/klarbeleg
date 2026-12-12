from procrastinate.contrib.django import app

from mails.services import send


@app.task(queue="mails", retry=2)
def send_mail_task(mail_id: int) -> None:
    send(mail_id)
