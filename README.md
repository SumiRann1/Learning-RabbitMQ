## 1. Make a Docker Container for RabbitMQ
### You can open the RabbitMQ Dashboard using the local credentials


## 2. main.py

```mermaid
flowchart TD
    A[Connect to RabbitMQ] --> B[Declare the Queue]
    B[Declare the Queue] --> C[Create the message]
    C[Create the message] --> D[Publish the message]
    D[Publish the message] --> E[Return the Message]
```

```md
Let's understand the code in small pieces.

A. Connect to RabbitMQ
connection = await aio_pika.connect_robust(AMQP_URL)
channel = await connection.channel()


Just as Psycopg connects Python to PostgreSQL, aio-pika connects Python to RabbitMQ.
B. Declare the queue
await channel.declare_queue(
    "reports",
    durable=True
)


We create a queue called reports.
RabbitMQ
reports
Empty queue waiting for jobs

C. Create the message
job = {
    "id": str(uuid4()),
    "name": data.name,
    "marks": data.marks
}


This dictionary contains everything the worker needs to generate the report.

RabbitMQ receives bytes, so we convert the dictionary:
json.dumps(job).encode()


D. Publish the message
await app.state.channel.default_exchange.publish(
    message,
    routing_key="reports"
)


We are using RabbitMQ's default exchange, which routes the message by queue name.
E. Return the response
return {
    "job_id": job["id"],
    "status": "queued"
}


FastAPI returns after publishing the message. It does not wait for the report to be generated.
```
## 3. worker.py

Understanding the worker

| Code                        | Responsibility                               |
| --------------------------- | -------------------------------------------- |
| `connect_robust()`          | Connect to RabbitMQ                          |
| `set_qos(prefetch_count=1)` | Receive one unacknowledged message at a time |
| `queue.iterator()`          | Continuously listen for new jobs             |
| `json.loads()`              | Convert JSON bytes to a Python dictionary    |
| `asyncio.sleep(5)`          | Simulate a time-consuming operation          |
| `write_text()`              | Generate a real report file                  |
| `message.ack()`             | Confirm successful processing                |

Notice that the worker does not import FastAPI at all.

They are independent applications.