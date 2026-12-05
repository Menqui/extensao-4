"""Permite questões anuladas sem gabarito.

Revision ID: 0003_anulada_sem_gabarito
Revises: 0002_rascunhos_sem_gabarito
"""

from alembic import op

revision = "0003_anulada_sem_gabarito"
down_revision = "0002_rascunhos_sem_gabarito"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_gabarito_valido", "questoes", type_="check")
    op.create_check_constraint(
        "ck_gabarito_valido",
        "questoes",
        "status != 'publicada' OR anulada OR "
        "(gabarito IS NOT NULL AND gabarito IN ('A', 'B', 'C', 'D', 'E'))",
    )


def downgrade() -> None:
    op.drop_constraint("ck_gabarito_valido", "questoes", type_="check")
    op.create_check_constraint(
        "ck_gabarito_valido",
        "questoes",
        "status != 'publicada' OR (gabarito IS NOT NULL AND gabarito IN ('A', 'B', 'C', 'D', 'E'))",
    )
