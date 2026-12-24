"""الرسائل والإشعارات."""
from __future__ import annotations

from fastapi import HTTPException, Query

from app.constants import Role
from app.core import Db, app
from app.deps import CurrentUser, audit, notify, ser
from app.models import Notification, User
from app.repositories import MessageRepository, NotificationRepository
from app.schemas import MessageCreate


# ============================================================== Messages & notifications
@app.post("/messages", tags=["messages"], status_code=201)
def send_message(body: MessageCreate, user: CurrentUser, db: Db):
    to = db.get(User, body.to_user_id)
    if not to or to.status != "active":
        raise HTTPException(404, "Recipient not found")
    if to.user_id == user.user_id:
        raise HTTPException(422, "Cannot message yourself")
    if user.role == Role.PATIENT and to.role == Role.PATIENT:
        raise HTTPException(403, "Patients can only message clinic staff")
    m = MessageRepository(db).create(from_user_id=user.user_id, to_user_id=to.user_id, body=body.body)
    notify(db, to.user_id, "message", f"New message from {user.full_name}")
    audit(db, user, "SEND_MESSAGE", f"message:{m.message_id}")
    db.commit()
    return ser(m)


@app.get("/messages/inbox", tags=["messages"])
def inbox(user: CurrentUser, db: Db, limit: int = Query(50, le=200)):
    repo = MessageRepository(db)
    return {"unread": repo.unread_count(user.user_id), "messages": [ser(m) for m in repo.inbox(user.user_id, limit=limit)]}


@app.get("/messages/with/{other_user_id}", tags=["messages"])
def conversation(other_user_id: int, user: CurrentUser, db: Db, limit: int = Query(100, le=300)):
    repo = MessageRepository(db)
    msgs = repo.conversation(user.user_id, other_user_id, limit=limit)
    repo.mark_read(user.user_id, other_user_id)
    db.commit()
    return [ser(m) for m in msgs]


@app.get("/notifications", tags=["notifications"])
def my_notifications(user: CurrentUser, db: Db, unread_only: bool = False, limit: int = Query(50, le=200)):
    items = NotificationRepository(db).list_for_user(user.user_id, limit=limit)
    return [ser(n) for n in items if not (unread_only and n.is_read)]


@app.post("/notifications/read-all", tags=["notifications"])
def read_all_notifications(user: CurrentUser, db: Db):
    n = NotificationRepository(db).mark_all_read(user.user_id)
    db.commit()
    return {"marked_read": n}


@app.post("/notifications/{notification_id}/read", tags=["notifications"])
def read_notification(notification_id: int, user: CurrentUser, db: Db):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.user_id:
        raise HTTPException(404, "Notification not found")
    n.is_read = True
    db.commit()
    return ser(n)
