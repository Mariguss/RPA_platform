from sqlalchemy import MetaData
from sqlalchemy.orm import (
    DeclarativeBase,
    declared_attr,
)

from config import settings
from shared.models.mixin import UUID4PKMixin


class Base(DeclarativeBase):
    @declared_attr.directive
    def __tablename__(cls):
        return f"{cls.__name__.lower()}s"

    metadata = MetaData(
        naming_convention=settings.db.naming_convention,
    )


class BaseWithId(Base, UUID4PKMixin):
    __abstract__ = True
