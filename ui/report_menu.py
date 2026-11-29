from services.report_service import ReportService
from ui.prompts import show_error, show_header, show_table, wait_for_acknowledgement


def show_report_menu(report_service: ReportService) -> None:
    """Display report menu."""
    try:
        reports, chart_path = report_service.create_summary()
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        show_error(str(error))
        return

    show_header("CSV analytics")

    if not reports:
        print("No item and loan records are available for a report yet.")
        wait_for_acknowledgement()
        return

    labels = {
        "Loans per category": "Category",
        "Loans per member": "Member ID",
        "Most borrowed items": "Item",
        "Loan status": "Status",
    }

    for title, counts in reports.items():
        print(f"\n{title}")

        rows = []
        for label, count in counts.items():
            if isinstance(label, tuple):
                label = " — ".join(label)
            rows.append({labels[title]: str(label), "Loans": str(count)})

        # Pandas produces each grouped Series; this renderer turns its values
        # into a readable terminal table without changing the calculations.
        show_table([labels[title], "Loans"], rows, delay=0)

    if chart_path is not None:
        print(f"\nChart saved to: {chart_path}")

    # The next main-menu redraw clears the terminal, so keep the generated
    # report visible until the user confirms they have finished reading it.
    wait_for_acknowledgement()
