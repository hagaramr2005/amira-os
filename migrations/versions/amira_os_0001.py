"""Create isolated AMIRA OS tables and least-privilege runtime grants."""
from alembic import op
import sqlalchemy as sa

revision='amira_os_0001'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    state = op.create_table('os_runtime_state',
        sa.Column('id',sa.Integer,primary_key=True,autoincrement=False),
        sa.Column('payload',sa.JSON,nullable=False),schema='amira_clean')
    op.bulk_insert(state,[{'id':1,'payload':{'jobs':[],'reviews':{}}}])
    op.create_table('os_review_audit',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('payload',sa.JSON,nullable=False),schema='amira_audit')
    op.execute('GRANT USAGE ON SCHEMA amira_clean,amira_audit TO amira_writer')
    op.execute('GRANT SELECT,UPDATE ON amira_clean.os_runtime_state TO amira_writer')
    op.execute('GRANT SELECT,INSERT ON amira_audit.os_review_audit TO amira_writer')
    op.execute('GRANT USAGE ON SEQUENCE amira_audit.os_review_audit_id_seq TO amira_writer')

def downgrade():
    raise RuntimeError('Downgrade would remove review and audit evidence')
