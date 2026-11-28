"""The composition root of the administrative commands: `db` and `seed-reference`.

It holds the owner and superuser URLs, which the processes that handle tapes and serve the API
never see (those are wired by `RuntimeComposition` in `composition.py`).
"""

from __future__ import annotations

from onepledge_bank_agent.application.record_schema_migration import RecordSchemaMigration
from onepledge_bank_agent.application.seed_reference import SeedReferenceData
from onepledge_bank_agent.infrastructure.db import migrations as schema_migrations
from onepledge_bank_agent.infrastructure.db.engines import DatabaseTarget
from onepledge_bank_agent.infrastructure.db.provisioning import DatabaseProvisioner
from onepledge_bank_agent.infrastructure.db.role_guard import OwnerRoleGuard
from onepledge_bank_agent.infrastructure.seed_reference_file import ReferenceFileSource
from onepledge_bank_agent.infrastructure.settings import AdminSettings
from onepledge_bank_agent.interface.resources import VIA_CLI, Collaborators, CompositionResources


class AdminComposition(CompositionResources):
    """`db provision`, `db migrate`, `db status` and `seed-reference`."""

    def __init__(self, settings: AdminSettings, collaborators: Collaborators | None = None) -> None:
        super().__init__(collaborators)
        self._settings = settings

    def provisioner(self) -> tuple[DatabaseProvisioner, DatabaseTarget]:
        """The superuser provisioner and the database and roles it provisions."""
        target = DatabaseTarget.from_urls(
            self._settings.require_migration_url(), self._settings.require_database_url()
        )
        return DatabaseProvisioner(self._settings.require_admin_url()), target

    def owner_guard(self) -> OwnerRoleGuard:
        """The mirror check of `db migrate` and `seed-reference` (SPEC_DECISIONS 72)."""
        return OwnerRoleGuard(self._engines.engine(self._settings.require_migration_url()))

    def migrations(self) -> schema_migrations.MigrationRunner:
        """Alembic as the owner role."""
        return schema_migrations.MigrationRunner(
            self._settings.require_migration_url(), self._settings.require_app_role(), self._runtime.log
        )

    def record_schema_migration(self) -> RecordSchemaMigration:
        """The `SCHEMA_MIGRATED` audit entry, written as the owner role."""
        return RecordSchemaMigration(
            self._units(self._settings.require_migration_url()), VIA_CLI, self._runtime.log
        )

    def schema(self) -> schema_migrations.SchemaInspector:
        """The schema revision, read as the app role."""
        return schema_migrations.SchemaInspector(self._engines.engine(self._settings.require_database_url()))

    def seed_reference(self) -> SeedReferenceData:
        """Reference seeding as the owner role."""
        units = self._units(self._settings.require_migration_url())
        return SeedReferenceData(units, ReferenceFileSource(), VIA_CLI)
