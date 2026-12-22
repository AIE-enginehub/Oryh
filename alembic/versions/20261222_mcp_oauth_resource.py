"""Bind OAuth grants to their MCP resource, including pre-split clients."""

from alembic import op
import sqlalchemy as sa

from app.core.config import settings

revision = "20261222_mcp"
down_revision = "20261210_0138"
branch_labels = None
depends_on = None


def upgrade():
    schema = settings.database_schema
    for table in ("api_keys", "device_authorizations"):
        op.add_column(table, sa.Column("oauth_resource", sa.String(500)), schema=schema)
    # Only /mcp existed. There is no canonical public origin in migration
    # context. Older authorization-code keys were issued with the oauth: label.
    keys = sa.table("api_keys", sa.column("oauth_resource"), sa.column("label"),
                    sa.column("user_id"), sa.column("refresh_token_hash"), schema=schema)
    op.execute(keys.update().where(
        keys.c.user_id.is_not(None), keys.c.refresh_token_hash.is_not(None),
        keys.c.label.like("oauth:%"),
    ).values(oauth_resource="/mcp"))


def downgrade():
    for table in ("device_authorizations", "api_keys"):
        op.drop_column(table, "oauth_resource", schema=settings.database_schema)
