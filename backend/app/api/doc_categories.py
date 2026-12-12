"""Kategorien für Dokumentationen (DOK-009). Pflege durch die Organisationsadministration."""

import uuid

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import audit
from app.auth.deps import CurrentUser, DbSession
from app.models import DocCategory
from app.permissions import Perm

CategoriesManage = Perm("doc_categories.manage")

router = APIRouter(tags=["Dokumentation"])


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.get("/doc-categories", response_model=list[CategoryOut], summary="Aktive Kategorien")
def active_categories(_: CurrentUser, db: DbSession) -> list[DocCategory]:
    stmt = select(DocCategory).where(DocCategory.is_active.is_(True)).order_by(DocCategory.name)
    return list(db.execute(stmt).scalars())


@router.get(
    "/admin/doc-categories",
    response_model=list[CategoryOut],
    summary="Alle Kategorien",
    tags=["Verwaltung"],
)
def all_categories(_: CategoriesManage, db: DbSession) -> list[DocCategory]:
    return list(db.execute(select(DocCategory).order_by(DocCategory.name)).scalars())


@router.post(
    "/admin/doc-categories",
    response_model=CategoryOut,
    status_code=201,
    summary="Kategorie anlegen",
    tags=["Verwaltung"],
)
def create_category(body: CategoryIn, actor: CategoriesManage, db: DbSession) -> DocCategory:
    category = DocCategory(name=body.name.strip())
    db.add(category)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Kategorie existiert bereits."
        ) from None
    audit.record(
        db, "doc_category.created", actor_id=actor.id, entity="doc_category", entity_id=category.id
    )
    db.commit()
    return category


@router.post(
    "/admin/doc-categories/{category_id}/{action}",
    response_model=CategoryOut,
    summary="Kategorie aktivieren/deaktivieren",
    tags=["Verwaltung"],
)
def toggle_category(
    category_id: uuid.UUID, action: str, actor: CategoriesManage, db: DbSession
) -> DocCategory:
    if action not in ("activate", "deactivate"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")
    category = db.get(DocCategory, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")
    category.is_active = action == "activate"
    audit.record(
        db,
        f"doc_category.{action}d",
        actor_id=actor.id,
        entity="doc_category",
        entity_id=category.id,
    )
    db.commit()
    return category
