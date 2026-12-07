"""Join the retail and customer statement migration branches.

Each parent applies its own schema changes. Databases on either branch can
advance to this revision with their existing migration history intact.
"""

revision = "20261207_0131"
down_revision = ("20261203_0130", "20261206_0125")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
