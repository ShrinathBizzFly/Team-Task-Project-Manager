"""Persistence operations shared by notification routes and domain events."""
from sqlalchemy import func, select, update


class NotificationService:
    def __init__(self, model):
        self.model = model

    def create(
        self,
        session,
        *,
        recipient_id,
        actor_id=None,
        title,
        message,
        notification_type,
        related_entity_type=None,
        related_entity_id=None,
        dedupe_key=None,
    ):
        if dedupe_key and session.scalar(
            select(self.model.id).where(self.model.dedupe_key == dedupe_key)
        ):
            return None
        notification = self.model(
            recipient_id=recipient_id,
            actor_id=actor_id,
            title=title,
            message=message,
            type=notification_type,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            dedupe_key=dedupe_key,
        )
        session.add(notification)
        return notification

    def list_for_recipient(self, session, recipient_id, *, state="all", offset=0, limit=20, order="desc"):
        query = select(self.model).where(self.model.recipient_id == recipient_id)
        count_query = select(func.count(self.model.id)).where(self.model.recipient_id == recipient_id)
        if state == "unread":
            query = query.where(self.model.is_read.is_(False))
            count_query = count_query.where(self.model.is_read.is_(False))
        elif state == "read":
            query = query.where(self.model.is_read.is_(True))
            count_query = count_query.where(self.model.is_read.is_(True))
        sort = self.model.created_at.desc() if order == "desc" else self.model.created_at.asc()
        items = session.scalars(query.order_by(sort, self.model.id.desc()).offset(offset).limit(limit)).all()
        return items, session.scalar(count_query) or 0

    def unread_count(self, session, recipient_id):
        return session.scalar(
            select(func.count(self.model.id)).where(
                self.model.recipient_id == recipient_id,
                self.model.is_read.is_(False),
            )
        ) or 0

    def set_read(self, session, recipient_id, notification_id, is_read):
        notification = session.scalar(
            select(self.model).where(
                self.model.id == notification_id,
                self.model.recipient_id == recipient_id,
            )
        )
        if notification is None:
            return None
        notification.is_read = is_read
        return notification

    def mark_all_read(self, session, recipient_id):
        result = session.execute(
            update(self.model)
            .where(self.model.recipient_id == recipient_id, self.model.is_read.is_(False))
            .values(is_read=True)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount or 0

    def delete(self, session, recipient_id, notification_id):
        notification = session.scalar(
            select(self.model).where(
                self.model.id == notification_id,
                self.model.recipient_id == recipient_id,
            )
        )
        if notification is None:
            return False
        session.delete(notification)
        return True
