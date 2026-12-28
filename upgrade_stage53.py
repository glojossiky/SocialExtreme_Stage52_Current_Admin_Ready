"""Create the additive Stage 53 operations tables in an existing database."""
from app import create_app, db
from app.models import (
    OperationalErrorGroup,
    OperationalIncident,
    OperationalIncidentEvent,
    OperationalSLO,
    OperationalUptimeCheck,
)


def upgrade():
    app = create_app()
    tables = (
        OperationalSLO.__table__,
        OperationalIncident.__table__,
        OperationalIncidentEvent.__table__,
        OperationalErrorGroup.__table__,
        OperationalUptimeCheck.__table__,
    )
    with app.app_context():
        for table in tables:
            table.create(bind=db.engine, checkfirst=True)
            print(f'Ensured table: {table.name}')


if __name__ == '__main__':
    upgrade()
