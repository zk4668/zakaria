"""شاشة جدول notifications"""
import db
from rules import session
from widgets import TablePage
from screens.common import EVERYONE


class NotificationsPage(TablePage):
    table, title, key = "notifications", "Notifications", "notification_id"
    view = EVERYONE

    def query(self):
        return ("SELECT notification_id, created_at, type, text, is_read FROM notifications WHERE user_id = %s "
                "ORDER BY notification_id DESC", (session["user_id"],))

    def actions(self):
        return [("Mark as read", lambda r: db.update("notifications", "notification_id", r["notification_id"], {"is_read": True}))]
