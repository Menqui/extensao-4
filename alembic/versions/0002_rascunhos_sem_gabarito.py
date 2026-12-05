"""Permite guardar extrações incompletas como rascunhos.

Revision ID: 0002_rascunhos_sem_gabarito
Revises: 0001_initial
"""

from alembic import op

revision = "0002_rascunhos_sem_gabarito"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("questoes", "gabarito", nullable=True)
    op.drop_constraint("ck_gabarito_valido", "questoes", type_="check")
    op.create_check_constraint(
        "ck_gabarito_valido",
        "questoes",
        "status != 'publicada' OR (gabarito IS NOT NULL AND gabarito IN ('A', 'B', 'C', 'D', 'E'))",
    )


def downgrade() -> None:
    op.drop_constraint("ck_gabarito_valido", "questoes", type_="check")
    op.create_check_constraint(
        "ck_gabarito_valido", "questoes", "gabarito IN ('A', 'B', 'C', 'D', 'E')"
    )
    op.alter_column("questoes", "gabarito", nullable=False)
