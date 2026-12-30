"""Add the optional face check

Templates are encrypted. Decisions made before this change keep an empty face result.
"""

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'face_templates',
        sa.Column('student_id', sa.String(length=40), nullable=False),
        sa.Column('nonce', sa.LargeBinary(), nullable=False),
        sa.Column('sealed', sa.LargeBinary(), nullable=False),
        sa.Column('enrolled_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['student_id'], ['students.id'], name=op.f('fk_face_templates_student_id')
        ),
        sa.PrimaryKeyConstraint('student_id', name=op.f('pk_face_templates')),
    )
    # Plain ADD COLUMN: rebuilding the table would drop its triggers.
    op.add_column('decisions', sa.Column('face_result', sa.String(length=32), nullable=True))


def downgrade() -> None:
    op.drop_column('decisions', 'face_result')
    op.drop_table('face_templates')
