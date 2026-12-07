"""Reviewed distribution contracts; a version bump never selects a fallback route.

Adding a target requires deliberate capability, upgrade-origin, documentation
and acceptance decisions. This table does not grant publication authority.
"""
from dataclasses import dataclass


APEX_LED_ROUTES = ('apex_led_clean', 'apex_led_upgrade',
                   'sql_first_clean', 'sql_first_upgrade')


@dataclass(frozen=True)
class ReleaseProfile:
    version: str
    capabilities: tuple[str, ...]
    acceptance_path: str
    required_routes: tuple[str, ...]
    upgrade_from: str | None
    migration_documents: tuple[str, ...] = ()
    historical_acceptance_paths: tuple[str, ...] = ()
    documentation_review_required: bool = False

    @property
    def apex_led(self):
        return 'apex_led' in self.capabilities


PROFILES = {
    '2.0.0': ReleaseProfile(
        '2.0.0', ('sql_first',), 'db/verification/release-v2-paths-validation.json',
        ('clean_installation', 'migration'), None),
    '2.1.0': ReleaseProfile(
        '2.1.0', ('apex_led', 'sql_first'), 'db/verification/release-v2.1-paths-validation.json',
        APEX_LED_ROUTES, '2.0.0', ('docs/migrate-to-v2.1.md',)),
    '2.2.0': ReleaseProfile(
        '2.2.0', ('apex_led', 'sql_first'), 'db/verification/release-v2.2-paths-validation.json',
        APEX_LED_ROUTES, '2.1.0', ('docs/migrate-to-v2.2.md',),
        ('db/verification/release-v2.1-paths-validation.json',), True),
    '2.3.0': ReleaseProfile(
        '2.3.0', ('apex_led', 'sql_first'), 'db/verification/release-v2.3-paths-validation.json',
        APEX_LED_ROUTES, '2.2.0', ('docs/migrate-to-v2.3.md',),
        ('db/verification/release-v2.1-paths-validation.json',
         'db/verification/release-v2.2-paths-validation.json'), True),
}


def release_profile(version):
    if not isinstance(version, str) or version not in PROFILES:
        raise ValueError('Unsupported release version: ' + repr(version)
                         + '. Supported exact versions: ' + ', '.join(PROFILES)
                         + '. Add a reviewed release contract before packaging a new version.')
    return PROFILES[version]
