"""Reproducible, allowlisted application distribution (never user data)."""

import argparse
import hashlib
import json
import re
import shlex
from openfablab import __version__
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist" / f"OpenFabLab-{__version__}.zip"
FILES = (
    'resource_profile_mcp.py',
    'kiosk_themes.py','kiosk_theme_routes.py','static/kiosk-themes.css','static/kiosk-themes.js','tools/build_autumn_theme.py',
    'static/themes/autumn/theme.json','static/themes/autumn/LICENSE.txt',
    *(f'static/themes/autumn/media/{name}.webp' for name in (
      'apercu','preview-forest','preview-path','chemin','foret','troncs','papier','vent','gland','feuille','tas-feuilles',
      'oiseau','oiseau-olive','oiseau-clair','ecureuil-fixe','pose-1','pose-2',*(f'course-{i}' for i in range(1,8)))),
    *(f'static/themes/autumn/media/pas-feuilles-{i}.wav' for i in range(1,5)),
    *(f'static/themes/previews/{name}.webp' for name in (
      'classic','dark','halloween','christmas-light','christmas-full','easter','valentine','summer','steampunk')),
    'accompaniments.py','accompaniments_reporting.py','accompaniments_routes.py','accompaniments_schema.py',
    'static/workshop-icons.js','static/workshop.js','static/workshop.css',
    'static/accompaniments.css','static/accompaniments.js',
    'data_collection.py','v224_schema.py','v228_schema.py','v229_schema.py','v232_schema.py','v236_schema.py','animation_organization.py','animation_preparation.py','reservation_overview.py','activity_metrics.py','territory_statistics.py','mcp_224.py','booking_milestones.py',
    'mcp_schema.py','mcp_231.py','mcp_238.py','mcp_240.py','mcp_briefing.py','openfablab_mcp.py','mcp_routes.py','mcp_proxy_operator.py','animation_program.py','animation_lifecycle.py','static/animation-notice.js','update_preferences.py','resource_profile.py','volunteer_statistics.py','static/mcp-settings.js','static/mcp-admin.css','static/resource-profile.js',
    'account_schema.py','online_accounts.py','online_mail.py','online_admin.py','static/online-tasks.js','static/online-admin.css',
    'v2153_schema.py','resource_reports.py','admin_activity.py','admin_planning.py','maintenance_planning.py',
    'v215_schema.py','v215_routes.py','resource_loans.py','user_participation.py','admin_search.py','admin_summary.py',
    'updater_client.py','update_wire.py','resource_portal.py','resource_documents.py','pdf_guard.py',
    'localized_formats.py','settings_groups.py','configuration_flow.py','setup_routes.py',
    'resource_sort.py','resource_editor.py','static/resource-page.js','static/resource-directory-228.js',
    'static/v215.css','static/admin-search.js','static/updates.js','static/overview.js','package.json',
    'requirements-dev.txt','requirements-dev.lock','package-lock.json','tools/check_candidate_215.py',
    'tools/check_public_tree.py','tools/run_checks.py',
    'docs/evolution-2.15.0.md','docs/update-agent.md','docs/upgrade-2.15.0.md','docs/wordpress-2.15.0.md',
    'docs/utilisation.md','docs/resources-maintenance.md','docs/wordpress-2.14.4.md','docs/publication-2.14.4.md',
    'v2144_schema.py','resource_lifecycle.py','public_calendar_history.py','docs/corrections-2.14.4.md',
    'enrollment_feedback.py',
    'docs/corrections-2.14.3.md',
    'public_resource_labels.py','docs/corrections-2.14.2.md',
    'v2141_schema.py','docs/corrections-2.14.1.md','docs/tests-2.14.1.md',
    'docs/evolution-2.14.0.md','docs/wordpress-2.14.0.md','docs/i18n.md','docs/tests-2.14.0.md',
    'v214_schema.py','v214_routes.py','machine_maintenance.py','openlab_openings.py','automatic_reminders.py','reservation_calendar.py','public_snapshot.py','i18n.py',
    'static/v214.js','static/v214.css','static/i18n.css',
    'static/settings-panels.js',
    'animation_publication.py','booking_presentation.py','docs/ergonomie-2.13.0.md',
    'statistics_quality.py','installation_health.py','technical_diagnostic.py','visual_report.py','report_territory.py','annual_sections.py',
    'docs/version-2.30.md','docs/diagnostic-2.30.md',
    'docs/consolidation-2.12.0.md','docs/maintenance.md',
    'animation_attendance.py', 'v211_routes.py', 'docs/evolution-2.11.0.md',
    'docs/corrections-2.10.1.md',
    'v210_schema.py','v210_config.py','v210_routes.py','memberships.py','membership_notices.py','sync_incidents.py','kiosk_feedback.py',
    'static/kiosk-sound.js','static/kiosk-voice.js','static/memberships.css','docs/evolution-2.10.0.md',
    'retention_notices.py',
    'v290_schema.py', 'waitlist_limits.py', 'attendance_analysis.py', 'client_categories.py',
    'static/attendance-analysis.js', 'static/attendance-analysis.css', 'docs/evolution-2.9.0.md',
    'docs/corrections-2.8.6.md',
    'booking_account_links.py',
    "docs/corrections-2.8.5.md", "docs/installation-common.md", "docs/installation-linux.md",
    "docs/installation-windows.md", "docs/installation-raspberry-pi.md", "docs/installation-synology.md",
    "docs/platform-compatibility.md",
    "reservation_notifications.py", "reservation_email_templates.py", "animation_information.py", "participant_search.py", "static/participant-picker.js",
    "app.py", "reporting_years.py", "billing.py", "annual_report.py", "animation_report.py", "calendar_export.py",
    "badge_palette.py", "usability.py", "docs/usability-2.8.3.md", "enrollment_privacy.py", "docs/corrections-2.8.4.md",
    "pin_security.py", "profile_archive.py", "reservations_sync.py", "animation_slots.py", "branding.py",
    "private_backup.py", "runtime_policy.py", "docs/private-backup.md",
    "outbound_actions.py", "outbound_sync.py", "booking_quota.py", "docs/outbound-2.8.1.md", "docs/reservations-2.8.2.md",
    'evolution_schema.py', 'evolution_users.py', 'evolution_routes.py', 'welcome_mail.py', 'resource_booking.py', 'fablab_calendar.py', 'tablet_reservations.py', 'family_model.py', 'family_routes.py', 'family_reservations.py', 'family_reservation_routes.py', 'family_waitlist.py',
    "build_openfablab.py", "Dockerfile", ".dockerignore", "compose.yaml", "AppStart.command",
    "requirements.txt", "requirements-nas.txt", "LICENSE", "README.md",
    ".env.example",
    "CONTRIBUTING.md", "SECURITY.md", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md", "ROADMAP.md",
    "tools/agent-setup/README.md", "tools/agent-setup/activate.sh", "tools/agent-setup/activate.py",
    "tools/agent-setup/build_kit.py", "tools/agent-setup/premiere-activation.sh", "tools/check_mobile_contract.py",
    "docs/installation.md", "docs/architecture.md", "docs/configuration.md",
    "docs/wordpress.md", "docs/animation-slots.md", "docs/email-templates.md", "docs/collecte-2.24.md", "docs/operations-2.24.md",
    "docs/backup-restore.md", "docs/upgrade.md", "docs/legacy-migration.md", "docs/development.md", "docs/branding.md",
    'docs/evolution-2.7.md',
    'docs/corrections-2.7.1.md',
    'docs/families-2.8.md',
    'docs/candidate-2.8-guide.md',
    "static/app.js", "static/qr-scanner.js", "static/style.css", "static/animation-slots.js",
    "static/territories.css", "static/territories.js", "static/epci-directory.json", "static/statistics-226.css", "static/operations-228.css",
    "static/name-picker.js", "static/registration-225.css",
    'static/evolution.js', 'static/public-enrollment.js',
    "static/kiosk-access.css", "static/kiosk-access.js", "static/annual-year.js", "static/vendor/jsQR-1.4.0.js", "static/vendor/jsQR-LICENSE.txt",
    "static/fonts/LibreFranklin-Regular.ttf", "static/fonts/LibreFranklin-Bold.ttf",
    "static/fonts/OFL.txt", "static/fonts/AUTHORS.txt", "static/fonts/SOURCE.md",
    "static/icons/OpenFabLab-icon.svg", "static/icons/OpenFabLab-icon-192.png",
    "static/icons/OpenFabLab-icon-512.png", "static/icons/OpenFabLab-favicon.ico",
    "static/brand/OpenFabLab-logo-horizontal.svg", "static/brand/OpenFabLab-logo-complet.svg",
    "badge_templates/OpenFabLab-template.svg",
)
DIRECTORIES = {
    "updater_agent": {".py"},
    "tests": {".py", ".php", ".js"},
    "docs": {".md"},
    "translations": {".json"},
    "openfablab": {".py"},
    "templates": {".html"},
}
FORBIDDEN_PARTS = {".venv", "__pycache__", "Saves", "data", "branding", "wordpress", "dist"}
MACOS_METADATA = {".DS_Store", ".AppleDouble", ".AppleDesktop", "__MACOSX",
                  ".LSOverride", ".Spotlight-V100", ".Trashes", ".TemporaryItems",
                  ".fseventsd", ".VolumeIcon.icns", ".apdisk"}


def is_macos_metadata(relative):
    return any(part in MACOS_METADATA or part.startswith("._") for part in Path(relative).parts)


def included_paths(root=ROOT):
    root = Path(root)
    paths = [root / name for name in FILES]
    for directory, suffixes in DIRECTORIES.items():
        base = root / directory
        paths.extend(path for path in base.rglob("*") if path.is_file() and path.suffix.lower() in suffixes
                     and not is_macos_metadata(path.relative_to(root)))
    for path in paths:
        relative = path.relative_to(root)
        if not path.is_file() or path.is_symlink() or is_macos_metadata(relative) or any(part in FORBIDDEN_PARTS or (part.startswith(".") and part not in {".dockerignore", ".env.example"}) for part in relative.parts):
            raise ValueError(f"Fichier de distribution manquant ou interdit : {relative}")
    return sorted(set(paths), key=lambda path: path.relative_to(root).as_posix())


def update_manifest(paths,root=ROOT):
    root=Path(root)
    hashes={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    runtime={}
    for line in (root/'Dockerfile').read_text().splitlines():
        if not line.startswith('COPY '):continue
        for name in shlex.split(line)[1:-1]:
            origin=root/name
            for path in ([origin] if origin.is_file() else origin.rglob('*')):
                if path.is_file() and not is_macos_metadata(path.relative_to(root)) and '__pycache__' not in path.parts:
                    relative=path.relative_to(root).as_posix()
                    if relative not in hashes:raise ValueError('Runtime absent de la distribution : '+relative)
                    runtime[relative]=hashes[relative]
    # Archive compatibility level, not the authenticated socket protocol.
    # An uncorrected 1.2 agent must reject the ZIP before reaching migration.
    return dict(format=1,version=__version__,agent_protocol=2,schema=36,source_schemas=[36],migration='family_model.migrate',
        new_tables=[],new_settings={},
        notes=f'OpenFabLab {__version__} — RC1 privée, SQLite 36 → 36. Reservations 2.40.',
        base_image='python:3.12-slim-bookworm',files=hashes,runtime_files=runtime)


def build(output=OUTPUT, root=ROOT):
    root, output = Path(root), Path(output)
    paths = included_paths(root)
    manifest=update_manifest(paths,root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path in paths:
            name = path.relative_to(root).as_posix()
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = (0o755 if path.name == "AppStart.command" else 0o644) << 16
            archive.writestr(info, path.read_bytes())
        info=ZipInfo('UPDATE-MANIFEST.json',date_time=(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED;info.external_attr=0o644<<16
        archive.writestr(info,(json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("L'archive OpenFabLab est corrompue.")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Créer l'archive publique de l'application OpenFabLab.")
    parser.add_argument("--version", default=__version__, help="Version à placer dans le nom du ZIP")
    version = parser.parse_args().version
    if not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4}){1,2}", version):
        parser.error("Version invalide.")
    if version != __version__:
        parser.error("Le nom de distribution doit correspondre à la version des sources.")
    print(build(ROOT / "dist" / f"OpenFabLab-{version}.zip"))
