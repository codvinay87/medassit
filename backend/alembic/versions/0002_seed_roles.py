"""0002_seed_roles"""

from alembic import op

revision = "0002_seed_roles"
down_revision = "0001_init"
branch_labels = None
depends_on = None

ROLES = [
    (1, "customer", "Customer"),
    (2, "admin", "Admin"),
    (3, "rider", "Rider"),
    (4, "medical_support", "Medical support"),
    (5, "ambulance_driver", "Ambulance driver"),
    (6, "store_operator", "Store operator"),
]


def upgrade() -> None:
    for role_id, code, name in ROLES:
        op.execute(
            f"""
            INSERT INTO roles (id, code, name)
            VALUES ({role_id}, '{code}', '{name}')
            ON CONFLICT (code) DO NOTHING
            """
        )


def downgrade() -> None:
    # Roles are referenced after seed; full reset happens in 0001_init downgrade.
    pass