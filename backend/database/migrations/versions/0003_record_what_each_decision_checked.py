"""Record what each decision checked

Decisions made before this change keep an empty value.
"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Plain ADD COLUMN: rebuilding the table would drop its triggers.
    op.add_column('decisions', sa.Column('checks', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('decisions', 'checks')
