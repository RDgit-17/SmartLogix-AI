import os
import boto3

ses = boto3.client("ses", region_name="ap-southeast-2")
EMAIL = os.environ["NOTIFY_EMAIL"]

def lambda_handler(event, context):
    order_id = event.get("order_id", "unknown")
    status = event.get("status", "unknown")

    subject = "SmartLogix: order " + order_id + " is now " + status
    body = "Hello,\n\nYour order " + order_id + " has a new status: " + status + ".\n\nSmartLogix AI"

    ses.send_email(
        Source=EMAIL,
        Destination={"ToAddresses": [EMAIL]},
        Message={"Subject": {"Data": subject}, "Body": {"Text": {"Data": body}}},
    )
    return {"sent": True, "order_id": order_id, "status": status}
