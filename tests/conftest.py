import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://learning_rabbitmq:learning@localhost:5434/reportbox",
)
os.environ.setdefault(
    "AMQP_URL",
    "amqp://guest:guest@localhost:5672/",
)
os.environ.setdefault("QUEUE_NAME", "reports.v4")
os.environ.setdefault("DLX_NAME", "reports.dlx")
os.environ.setdefault("DLQ_NAME", "reports.dead.q")
