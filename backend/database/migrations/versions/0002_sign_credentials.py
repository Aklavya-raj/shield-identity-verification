"""Store what the issuer signed

Credentials issued before this change have no signature. They stay in the
register but cannot pass the verifier's checks until they are replaced.
"""

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Plain ADD COLUMN: rebuilding the table would drop its triggers.
    op.add_column('credentials', sa.Column('signed_payload', sa.Text(), nullable=True))
    op.add_column('credentials', sa.Column('signature', sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column('credentials', 'signature')
    op.drop_column('credentials', 'signed_payload')
