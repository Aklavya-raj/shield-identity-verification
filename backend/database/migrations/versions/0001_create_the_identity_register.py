"""Create the identity register"""

import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

# Rules that must hold even if a later bug, or a manual edit through a normal
# SQLite client, tries to break them.
TRIGGERS = {
    "audit_events_no_update": """
        BEFORE UPDATE ON audit_events
        BEGIN SELECT RAISE(ABORT, 'audit events cannot be changed'); END""",
    "audit_events_no_delete": """
        BEFORE DELETE ON audit_events
        BEGIN SELECT RAISE(ABORT, 'audit events cannot be deleted'); END""",
    "credentials_revocation_is_permanent": """
        BEFORE UPDATE ON credentials
        WHEN OLD.revoked_at IS NOT NULL
        BEGIN SELECT RAISE(ABORT, 'a revoked credential cannot be changed'); END""",
    "challenges_consumed_once": """
        BEFORE UPDATE ON challenges
        WHEN OLD.consumed_at IS NOT NULL
        BEGIN SELECT RAISE(ABORT, 'a consumed challenge cannot be changed'); END""",
    "decisions_are_final": """
        BEFORE UPDATE ON decisions
        BEGIN SELECT RAISE(ABORT, 'a decision cannot be changed'); END""",
}


def upgrade() -> None:
    op.create_table('audit_events',
    sa.Column('sequence', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('occurred_at', sa.DateTime(), nullable=False),
    sa.Column('action', sa.String(length=64), nullable=False),
    sa.Column('result', sa.String(length=16), nullable=False),
    sa.Column('reason', sa.String(length=64), nullable=True),
    sa.Column('subject_id', sa.String(length=40), nullable=True),
    sa.Column('previous_hash', sa.String(length=64), nullable=False),
    sa.Column('hash', sa.String(length=64), nullable=False),
    sa.PrimaryKeyConstraint('sequence', name=op.f('pk_audit_events')),
    sa.UniqueConstraint('hash', name=op.f('uq_audit_events_hash'))
    )
    op.create_table('issuer_account',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('password_salt', sa.LargeBinary(), nullable=False),
    sa.Column('password_hash', sa.LargeBinary(), nullable=False),
    sa.CheckConstraint('id = 1', name=op.f('ck_issuer_account_single_row')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_issuer_account'))
    )
    op.create_table('students',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('reference', sa.String(length=32), nullable=False),
    sa.Column('display_name', sa.String(length=80), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_students')),
    sa.UniqueConstraint('reference', name=op.f('uq_students_reference'))
    )
    op.create_table('verification_sessions',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('verifier_id', sa.String(length=40), nullable=False),
    sa.Column('purpose', sa.String(length=40), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_verification_sessions'))
    )
    op.create_table('challenges',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('session_id', sa.String(length=40), nullable=False),
    sa.Column('nonce', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('consumed_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['session_id'], ['verification_sessions.id'], name=op.f('fk_challenges_session_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_challenges')),
    sa.UniqueConstraint('nonce', name=op.f('uq_challenges_nonce'))
    )
    with op.batch_alter_table('challenges', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_challenges_session_id'), ['session_id'], unique=False)

    op.create_table('holder_keys',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('student_id', sa.String(length=40), nullable=False),
    sa.Column('algorithm', sa.String(length=16), nullable=False),
    sa.Column('public_key', sa.LargeBinary(), nullable=False),
    sa.Column('fingerprint', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.CheckConstraint("algorithm = 'ML-DSA-65'", name=op.f('ck_holder_keys_algorithm')),
    sa.CheckConstraint('length(public_key) = 1952', name=op.f('ck_holder_keys_public_key_length')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_holder_keys_student_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_holder_keys')),
    sa.UniqueConstraint('fingerprint', name=op.f('uq_holder_keys_fingerprint')),
    sa.UniqueConstraint('id', 'student_id', name=op.f('uq_holder_keys_id_student_id')),
    sa.UniqueConstraint('public_key', name=op.f('uq_holder_keys_public_key'))
    )
    with op.batch_alter_table('holder_keys', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_holder_keys_student_id'), ['student_id'], unique=False)

    op.create_table('credentials',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('student_id', sa.String(length=40), nullable=False),
    sa.Column('key_id', sa.String(length=40), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('issued_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.Column('revocation_reason', sa.String(length=32), nullable=True),
    sa.CheckConstraint('(revoked_at IS NULL) = (revocation_reason IS NULL)', name=op.f('ck_credentials_revocation_complete')),
    sa.CheckConstraint('expires_at > issued_at', name=op.f('ck_credentials_expires_after_issue')),
    sa.ForeignKeyConstraint(['key_id', 'student_id'], ['holder_keys.id', 'holder_keys.student_id'], name=op.f('fk_credentials_key_id_student_id')),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_credentials_student_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_credentials')),
    sa.UniqueConstraint('student_id', 'version', name=op.f('uq_credentials_student_id_version'))
    )
    op.create_table('decisions',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('session_id', sa.String(length=40), nullable=False),
    sa.Column('credential_id', sa.String(length=40), nullable=True),
    sa.Column('result', sa.String(length=8), nullable=False),
    sa.Column('reason', sa.String(length=64), nullable=False),
    sa.Column('policy_version', sa.String(length=40), nullable=False),
    sa.Column('decided_at', sa.DateTime(), nullable=False),
    sa.CheckConstraint("result IN ('GRANT', 'DENY', 'REVIEW')", name=op.f('ck_decisions_result')),
    sa.ForeignKeyConstraint(['credential_id'], ['credentials.id'], name=op.f('fk_decisions_credential_id')),
    sa.ForeignKeyConstraint(['session_id'], ['verification_sessions.id'], name=op.f('fk_decisions_session_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_decisions')),
    sa.UniqueConstraint('session_id', name=op.f('uq_decisions_session_id'))
    )

    for name, body in TRIGGERS.items():
        op.execute(f"CREATE TRIGGER {name} {body}")


def downgrade() -> None:
    op.drop_table('decisions')
    op.drop_table('credentials')
    with op.batch_alter_table('holder_keys', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_holder_keys_student_id'))

    op.drop_table('holder_keys')
    with op.batch_alter_table('challenges', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_challenges_session_id'))

    op.drop_table('challenges')
    op.drop_table('verification_sessions')
    op.drop_table('students')
    op.drop_table('issuer_account')
    op.drop_table('audit_events')
