from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Actor, ensure_may_act_on_user, get_actor, get_api_key_actor, get_user_key_actor, require_permission
from app.core.config import settings
from app.db.session import get_db
from app.models import ApiKey, Tenant, User
from app.services.audit import record_audit
from app.api.roles import get_role_or_404
from app.schemas import SkillReachEntry, SkillReachEnvelope, SkillReachRead
from app.services.roles import permissions_of_role, role_grants
from app.services.bundles import (
    BundleFor,
    SkillReach,
    service_permissions,
    build_bundle_zip,
    build_connect_skill_zip,
    bundle_identity,
    eligible_skills,
    install_dir,
    role_permissions,
    skill_name_map,
    skill_reach,
    skills_manifest,
    tenant_slug,
)

router = APIRouter()


@router.get("/connect-skill")
def download_connect_skill():
    """Public, credential-free download of the connect bootstrap skill — the
    only skill that needs no prior key, so anyone can fetch it and hand it to
    their local agent to start the device flow. Identical for every requester;
    no auth, no tenant context. Named for the environment's skill brand."""
    zip_bytes = build_connect_skill_zip()
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{settings.skill_brand}-connect.zip"'
        },
    )


@router.get("/my/skills/manifest")
def my_skills_manifest(
    actor: Annotated[Actor, Depends(get_user_key_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """What the calling agent's principal is currently entitled to: name,
    version, and content hash per eligible skill. A local agent compares this
    against its installed manifest.json to decide whether to re-sync — also
    surfaces skills gained/lost through role changes.

    `meta` carries the same identity block the installed manifest holds, so an
    agent serving two employers knows which directory this answer is about, and
    a company that renamed itself still reaches the copies on people's laptops
    (the per-skill hashes cover templates only, and would not move).

    `meta.withheld` names the skills the caller could run but was not
    named to (`not_in_audience`): the sync says so instead of skipping them
    silently, and the person knows what to ask their admin for. Skills the
    caller lacks the capability for are not listed — `/my/skills/reach`
    explains those."""
    tenant = db.get(Tenant, actor.tenant_id)
    skills = eligible_skills(
        db, actor.tenant_id, actor.permissions, user_id=actor.user_id, role=actor.role
    )
    # the same name_map the zip lays out under, so installed_as here matches the
    # directory the agent installed and sync compares cleanly
    name_map = skill_name_map(db, actor.tenant_id, tenant_slug(tenant))
    data = skills_manifest(skills, name_map)
    # the skills this principal holds the capability for but was not named
    # to: a targeted flow skill with no audience was skipped without a word,
    # and the flow agent looked for a skill nobody had told it was withheld
    withheld = [
        {"name": item.skill.name, "title": item.skill.title, "reasons": list(item.reasons)}
        for item in skill_reach(
            db, actor.tenant_id, actor.permissions,
            user_id=actor.user_id, role=actor.role, roles=role_permissions(db, actor.tenant_id),
        )
        if not item.received and "missing_capability" not in item.reasons
    ]
    identity = bundle_identity(tenant, user_id=actor.user_id)
    return {"data": data, "meta": {"total": len(data), "withheld": withheld, **identity}}


@router.get("/my/skill-bundle")
def my_skill_bundle(
    actor: Annotated[Actor, Depends(get_api_key_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Download the caller's skills without issuing or including credentials."""
    if actor.kind == "user":
        holder = db.get(User, actor.user_id)
        filename_stem = holder.email.split("@")[0]
        tenant_id = holder.tenant_id
    else:
        key = db.get(ApiKey, actor.credential_id)
        holder = BundleFor.tenant_service(actor.tenant_id, (key.label if key else None) or "service", actor.credential_id)
        filename_stem = "service"
        tenant_id = actor.tenant_id
    # Only a bypassing principal gets the "everything" stand-in: a hosted flow
    # agent carries real grants, so its bundle is filtered by them and it never
    # receives, say, the access-admin skill it could not execute anyway.
    permissions = service_permissions() if actor.bypasses_permissions else actor.permissions
    zip_bytes, skill_names = build_bundle_zip(db, user=holder, permissions=permissions)
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action="skill_bundle.synced",
        entity_type="user" if actor.kind == "user" else "tenant",
        entity_id=actor.user_id or actor.tenant_id,
        actor=actor.label,
        detail={"skills": skill_names, "key_id": actor.credential_id},
    )
    db.commit()

    filename = f"{install_dir(tenant_slug(db.get(Tenant, tenant_id)))}-{filename_stem}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Idempotency-Replayable": "false",
        },
    )


def reach_read(
    reaches: list[SkillReach],
    *,
    subject_type: str,
    subject_id: str,
    subject_label: str,
    role: str | None,
) -> SkillReachRead:
    entries = [
        SkillReachEntry(
            name=item.skill.name,
            title=item.skill.title,
            description=item.skill.description,
            kind=item.skill.kind,
            required_capability=item.skill.required_capability,
            distribution_mode=item.skill.distribution_mode,
            received=item.received,
            reasons=list(item.reasons),
            named_via=list(item.named_via),
            granted_by_roles=list(item.granted_by_roles),
        )
        for item in reaches
    ]
    return SkillReachRead(
        subject_type=subject_type,
        subject_id=subject_id,
        subject_label=subject_label,
        role=role,
        received=[entry for entry in entries if entry.received],
        withheld=[entry for entry in entries if not entry.received],
    )


def user_reach(db: Session, tenant_id: str, user: User) -> SkillReachRead:
    roles = role_permissions(db, tenant_id)
    reaches = skill_reach(
        db,
        tenant_id,
        role_grants(roles, user.role),
        user_id=user.id,
        role=user.role,
        roles=roles,
    )
    return reach_read(
        reaches,
        subject_type="user",
        subject_id=user.id,
        subject_label=user.name or user.email,
        role=user.role,
    )


@router.get(
    "/my/skills/reach",
    response_model=SkillReachEnvelope,
    response_model_exclude_unset=True,
)
def my_skill_reach(
    actor: Annotated[Actor, Depends(get_user_key_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Why the calling agent has the skills it has — and, the half that matters,
    why it does not have the others.

    The manifest answers "what do I have". When a person asks their agent "why
    don't you have the purchase skill", the agent had no way to answer beyond
    guessing; this endpoint names every reason that applies, so the person can
    ask their admin for the whole fix rather than half of it.

    `granted_by_roles` is context, not a recommendation — those roles are
    frequently more privileged than the caller, and "ask to be made one of
    them" is an escalation, not a fix. No permission gate: it reveals nothing
    about anyone else, and the
    skill catalog is already readable tenant-wide as the agent's trigger index.
    """
    user = db.get(User, actor.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"data": user_reach(db, actor.tenant_id, user).model_dump(), "meta": {}}


@router.get(
    "/users/{user_id}/skills",
    response_model=SkillReachEnvelope,
    response_model_exclude_unset=True,
)
def user_skill_reach(
    user_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """What this person's next sync would install, and what it would not."""
    require_permission(actor, "users.manage")
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"data": user_reach(db, actor.tenant_id, user).model_dump(), "meta": {}}


@router.get(
    "/roles/{role_ref}/skills",
    response_model=SkillReachEnvelope,
    response_model_exclude_unset=True,
)
def role_skill_reach(
    role_ref: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """What everyone holding this role receives, before anyone is hired into it.

    Answered for the role itself, so a skill targeted at named individuals who
    happen to hold this role reads as `not_in_audience` here — correct, because
    the next person given this role would not get it. Their personal view is
    where that individual grant shows up.
    """
    require_permission(actor, "users.manage")
    role = get_role_or_404(db, actor.tenant_id, role_ref)
    roles = role_permissions(db, actor.tenant_id)
    reaches = skill_reach(
        db,
        actor.tenant_id,
        role_grants(roles, role.name),
        role=role.name,
        roles=roles,
    )
    data = reach_read(
        reaches,
        subject_type="role",
        subject_id=role.name,
        subject_label=role.title or role.name,
        role=role.name,
    )
    return {"data": data.model_dump(), "meta": {}}


@router.post("/users/{user_id}/skill-bundle")
def generate_skill_bundle(
    user_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Download the user’s skills without changing any device credentials."""
    require_permission(actor, "users.manage")
    require_permission(actor, "keys.manage")
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="user is not active")
    ensure_may_act_on_user(db, actor, user)

    permissions = permissions_of_role(db, actor.tenant_id, user.role)

    zip_bytes, skill_names = build_bundle_zip(db, user=user, permissions=permissions)
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action="skill_bundle.issued",
        entity_type="user",
        entity_id=user.id,
        actor=actor.label,
        detail={"skills": skill_names},
    )
    db.commit()

    filename = f"{install_dir(tenant_slug(db.get(Tenant, user.tenant_id)))}-{user.email.split('@')[0]}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        },
    )
