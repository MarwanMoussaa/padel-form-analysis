"""first tables"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("recorded_on", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("camera_angle", sa.String(length=20), nullable=False),
        sa.Column("player_position", sa.String(length=20), nullable=False),
        sa.Column("handedness", sa.String(length=20), nullable=False),
        sa.Column("focus", sa.String(length=20), nullable=False),
        sa.Column("shot_types", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("video_file", sa.String(length=50), nullable=True),
        sa.Column("video_name", sa.String(length=255), nullable=True),
        sa.Column("video_size", sa.BigInteger(), nullable=True),
        sa.Column("video_width", sa.Integer(), nullable=True),
        sa.Column("video_height", sa.Integer(), nullable=True),
        sa.Column("video_fps", sa.Double(), nullable=True),
        sa.Column("video_duration_s", sa.Double(), nullable=True),
        sa.Column("frame_aspect", sa.Double(), nullable=True),
        sa.Column("court", sa.JSON(), nullable=True),
        sa.Column("movement", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_sessions_recorded_on"), ["recorded_on"], unique=False)

    op.create_table(
        "fixes",
        sa.Column("session_id", sa.String(length=32), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("shot_type", sa.String(length=30), nullable=False),
        sa.Column("measure", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("why", sa.String(), nullable=False),
        sa.Column("how", sa.String(), nullable=False),
        sa.Column("certainty", sa.String(length=20), nullable=False),
        sa.Column("shot_numbers", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
        ),
        sa.PrimaryKeyConstraint("session_id", "position"),
    )
    op.create_table(
        "shots",
        sa.Column("session_id", sa.String(length=32), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=30), nullable=False),
        sa.Column("type_certainty", sa.String(length=20), nullable=False),
        sa.Column("contact_time_s", sa.Double(), nullable=False),
        sa.Column("court_x", sa.Double(), nullable=False),
        sa.Column("court_y", sa.Double(), nullable=False),
        sa.Column("measurements", sa.JSON(), nullable=False),
        sa.Column("track", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
        ),
        sa.PrimaryKeyConstraint("session_id", "number"),
    )
    with op.batch_alter_table("shots", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_shots_type"), ["type"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("shots", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_shots_type"))

    op.drop_table("shots")
    op.drop_table("fixes")
    with op.batch_alter_table("sessions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_sessions_recorded_on"))

    op.drop_table("sessions")
