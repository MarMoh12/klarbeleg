from procrastinate.contrib.django import app

from invoices.reading import read_invoice


@app.task(queue="reading")
def read_invoice_task(invoice_id: str) -> None:
    read_invoice(invoice_id)
