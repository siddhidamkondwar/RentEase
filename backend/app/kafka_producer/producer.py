import json
import logging
from datetime import datetime
from typing import Optional
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

logger = logging.getLogger(__name__)

TOPIC_USER_ACTIVITY = "user.activity"
TOPIC_RENTAL_EVENTS = "rental.events"
TOPIC_PAYMENT_EVENTS = "payment.events"
TOPIC_WISHLIST_EVENTS = "wishlist.events"

_producer = None


def get_producer():
    global _producer
    if _producer is not None:
        return _producer
    try:
        _producer = KafkaProducer(
            bootstrap_servers=["localhost:9092"],
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            retries=3,
        )
        logger.info("Kafka producer connected successfully")
        return _producer
    except NoBrokersAvailable:
        logger.warning("Kafka not available - events will not be published")
        return None


def publish_event(topic, event_type, payload, key=None):
    producer = get_producer()
    if producer is None:
        return
    message = {
        "event_type": event_type,
        "timestamp": datetime.utcnow().isoformat(),
        "payload": payload,
    }
    try:
        producer.send(topic, value=message, key=key)
        producer.flush()
        print(f"Event published: topic={topic} event_type={event_type}")
    except Exception as e:
        print(f"Failed to publish event: {e}")


def publish_user_login(user_id, email, role):
    publish_event(TOPIC_USER_ACTIVITY, "user_login", {"user_id": user_id, "email": email, "role": role}, key=user_id)


def publish_user_register(user_id, email):
    publish_event(TOPIC_USER_ACTIVITY, "user_register", {"user_id": user_id, "email": email}, key=user_id)


def publish_product_view(user_id, appliance_id, appliance_name):
    publish_event(TOPIC_USER_ACTIVITY, "product_view", {"user_id": user_id, "appliance_id": appliance_id, "appliance_name": appliance_name}, key=user_id)


def publish_wishlist_event(user_id, appliance_id, action):
    publish_event(TOPIC_WISHLIST_EVENTS, f"wishlist_{action}", {"user_id": user_id, "appliance_id": appliance_id}, key=user_id)


def publish_rental_event(user_id, rental_id, appliance_id, event_type, total_amount):
    publish_event(TOPIC_RENTAL_EVENTS, event_type, {"user_id": user_id, "rental_id": rental_id, "appliance_id": appliance_id, "total_amount": total_amount}, key=rental_id)


def publish_payment_event(user_id, rental_id, payment_id, amount, status, method):
    publish_event(TOPIC_PAYMENT_EVENTS, "payment_processed", {"user_id": user_id, "rental_id": rental_id, "payment_id": payment_id, "amount": amount, "status": status, "method": method}, key=rental_id)
