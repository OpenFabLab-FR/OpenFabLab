FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Paris

WORKDIR /app

COPY requirements.txt requirements-nas.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements-nas.txt

COPY app.py reporting_years.py billing.py annual_report.py animation_report.py calendar_export.py pin_security.py profile_archive.py reservations_sync.py animation_slots.py branding.py ./
COPY evolution_schema.py evolution_users.py evolution_routes.py enrollment_privacy.py welcome_mail.py resource_booking.py fablab_calendar.py usability.py ./
COPY private_backup.py runtime_policy.py ./
COPY kiosk_themes.py kiosk_theme_routes.py ./
COPY badge_palette.py ./
COPY outbound_actions.py outbound_sync.py booking_quota.py ./
COPY reservation_notifications.py reservation_email_templates.py animation_information.py participant_search.py ./
COPY booking_account_links.py ./
COPY v290_schema.py waitlist_limits.py attendance_analysis.py client_categories.py ./
COPY retention_notices.py ./
COPY v210_schema.py v210_config.py v210_routes.py memberships.py membership_notices.py sync_incidents.py kiosk_feedback.py ./
COPY animation_attendance.py v211_routes.py ./
COPY animation_publication.py booking_presentation.py ./
COPY statistics_quality.py installation_health.py technical_diagnostic.py visual_report.py report_territory.py annual_sections.py ./
COPY v214_schema.py v214_routes.py machine_maintenance.py openlab_openings.py automatic_reminders.py reservation_calendar.py public_snapshot.py i18n.py ./
COPY v2141_schema.py ./
COPY v2144_schema.py resource_lifecycle.py public_calendar_history.py ./
COPY public_resource_labels.py ./
COPY enrollment_feedback.py ./
COPY v215_schema.py v215_routes.py resource_loans.py user_participation.py admin_search.py admin_summary.py updater_client.py resource_portal.py resource_documents.py pdf_guard.py ./
COPY localized_formats.py settings_groups.py configuration_flow.py setup_routes.py update_wire.py resource_sort.py resource_editor.py ./
COPY v2153_schema.py resource_reports.py admin_activity.py admin_planning.py ./
COPY maintenance_planning.py ./
COPY account_schema.py online_accounts.py online_mail.py online_admin.py ./
COPY data_collection.py ./
COPY v224_schema.py v228_schema.py v229_schema.py v232_schema.py v236_schema.py animation_organization.py animation_preparation.py reservation_overview.py activity_metrics.py territory_statistics.py ./
COPY mcp_224.py mcp_231.py mcp_238.py mcp_240.py mcp_briefing.py ./
COPY booking_milestones.py ./
COPY volunteer_statistics.py ./
COPY accompaniments_schema.py accompaniments.py accompaniments_reporting.py accompaniments_routes.py ./
COPY mcp_schema.py openfablab_mcp.py mcp_routes.py ./
COPY mcp_proxy_operator.py ./
COPY animation_program.py animation_lifecycle.py ./
COPY update_preferences.py ./
COPY resource_profile.py resource_profile_mcp.py ./
COPY translations ./translations
COPY tablet_reservations.py ./
COPY family_model.py family_routes.py family_reservations.py family_reservation_routes.py family_waitlist.py ./
COPY openfablab ./openfablab
COPY LICENSE THIRD_PARTY_NOTICES.md ./
COPY templates ./templates
COPY static ./static
COPY badge_templates ./badge_templates

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/stat/sante', timeout=2).read()"]

CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=1", "--threads=4", "--timeout=30", "--access-logfile=-", "--error-logfile=-", "app:app"]
