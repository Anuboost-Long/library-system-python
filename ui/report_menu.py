from services.report_service import ReportService
from ui.prompts import show_error, show_header


def show_report_menu(report_service: ReportService) -> None:
    try:
        reports, chart_path = report_service.create_summary()
    except ValueError as error:
        show_error(str(error))
        return

    show_header("CSV analytics")

    if not reports:
        print("No item and loan records are available for a report yet.")
        return

    for title, counts in reports.items():
        print(f"\n{title}")
        for label, count in counts.items():
            if isinstance(label, tuple):
                label = " — ".join(label)
            print(f"{label}: {count}")

    if chart_path is not None:
        print(f"\nChart saved to: {chart_path}")
