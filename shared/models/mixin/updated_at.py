import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from utils.date import get_now


class UpdatedAtMixin:
    updated_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        onupdate=get_now,
    )
