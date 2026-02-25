import io
import json
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse, Http404
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from .utils import parse_excel_file, STATUS_LABELS, STATUS_COLORS

SESSION_KEY = 'attendance_data'

MONTH_NAMES = {
    1:'Januari', 2:'Februari', 3:'Maret', 4:'April',
    5:'Mei', 6:'Juni', 7:'Juli', 8:'Agustus',
    9:'September', 10:'Oktober', 11:'November', 12:'Desember'
}


def upload(request):
    """Landing page — upload Excel file."""
    if request.method == 'POST':
        f = request.FILES.get('excel_file')
        if not f:
            return render(request, 'attendance/upload.html', {'error': 'Pilih file Excel terlebih dahulu.'})
        if not f.name.endswith(('.xlsx', '.xls')):
            return render(request, 'attendance/upload.html', {'error': 'Format file tidak didukung. Gunakan .xlsx'})
        try:
            employees = parse_excel_file(f)
            request.session[SESSION_KEY] = employees
            request.session.modified = True
            return redirect('dashboard')
        except Exception as e:
            return render(request, 'attendance/upload.html', {'error': f'Gagal membaca file: {str(e)}'})
    return render(request, 'attendance/upload.html')


def _get_session_data(request):
    return request.session.get(SESSION_KEY)


def dashboard(request):
    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    total_work_hours = sum(e['total_work_hours'] for e in employees)
    total_late       = sum(e['total_late_minutes'] for e in employees)
    total_absent     = sum(e['status_breakdown'].get('TK', 0) for e in employees)
    total_hadir      = sum(e['work_days'] for e in employees)

    top_late   = sorted(employees, key=lambda e: e['total_late_minutes'], reverse=True)[:5]
    top_absent = sorted(employees, key=lambda e: e['status_breakdown'].get('TK', 0), reverse=True)[:5]
    top_hours  = sorted(employees, key=lambda e: e['total_work_hours'], reverse=True)[:5]

    all_status = {}
    for e in employees:
        for k, v in e['status_breakdown'].items():
            all_status[k] = all_status.get(k, 0) + v

    all_status_labeled = [
        {'code': k, 'label': STATUS_LABELS.get(k, k), 'count': v, 'color': STATUS_COLORS.get(k, '#888')}
        for k, v in sorted(all_status.items(), key=lambda x: -x[1])
    ]
    total_entries = sum(x['count'] for x in all_status_labeled) or 1

    sample = employees[0]
    period = f"{MONTH_NAMES.get(sample['month'], sample['month'])} {sample['year']}"

    context = {
        'period':           period,
        'total_employees':  len(employees),
        'total_work_hours': round(total_work_hours, 1),
        'total_late_hours': round(total_late / 60, 1),
        'total_absent':     total_absent,
        'total_hadir':      total_hadir,
        'top_late':         top_late,
        'top_absent':       top_absent,
        'top_hours':        top_hours,
        'all_status':       all_status_labeled,
        'total_entries':    total_entries,
        'employees_json': json.dumps([
            {'no': e['no'], 'nip': e['nip'], 'name': e['name'],
             'work_days': e['work_days'], 'total_work_hours': e['total_work_hours'],
             'total_late_minutes': e['total_late_minutes'], 'late_display': e['late_display'],
             'status_breakdown': e['status_breakdown']}
            for e in employees
        ]),
    }
    return render(request, 'attendance/dashboard.html', context)


def employee_detail(request, nip):
    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')
    emp = next((e for e in employees if e['nip'] == str(nip)), None)
    if not emp:
        raise Http404

    status_rows = [
        {'code': k, 'label': STATUS_LABELS.get(k, k), 'count': v, 'color': STATUS_COLORS.get(k, '#888')}
        for k, v in sorted(emp['status_breakdown'].items(), key=lambda x: -x[1])
    ]
    period = f"{MONTH_NAMES.get(emp['month'], emp['month'])} {emp['year']}"

    return render(request, 'attendance/detail.html', {
        'emp': emp, 'status_rows': status_rows,
        'STATUS_LABELS': STATUS_LABELS, 'STATUS_COLORS': STATUS_COLORS,
        'period': period,
    })


def api_employees(request):
    employees = _get_session_data(request)
    if not employees:
        return JsonResponse({'error': 'No data. Upload a file first.'}, status=400)
    return JsonResponse({'employees': employees})


def api_employee(request, nip):
    employees = _get_session_data(request)
    if not employees:
        return JsonResponse({'error': 'No data.'}, status=400)
    emp = next((e for e in employees if e['nip'] == str(nip)), None)
    if not emp:
        return JsonResponse({'error': 'not found'}, status=404)
    return JsonResponse(emp)


_STATUS_COLS = ['HN', 'TM1', 'TMM', 'PC1', 'PCM', 'TK', 'DL', 'CM']
_HEADERS = ['No', 'NIP', 'Nama Pegawai', 'Hari Kerja', 'Jam Kerja', 'Keterlambatan'] + _STATUS_COLS


def _recap_rows(employees):
    """Return list-of-lists data rows for export."""
    rows = []
    for emp in employees:
        sb = emp['status_breakdown']
        rows.append([
            emp['no'], emp['nip'], emp['name'],
            emp['work_days'], emp['total_work_hours'], emp['late_display'],
        ] + [sb.get(s, 0) for s in _STATUS_COLS])
    return rows


def export_excel(request):
    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    sample = employees[0]
    period = f"{MONTH_NAMES.get(sample['month'], sample['month'])} {sample['year']}"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rekapitulasi Kehadiran"

    # — Title row —
    ws.merge_cells('A1:N1')
    title_cell = ws['A1']
    title_cell.value = f"REKAPITULASI KEHADIRAN PEGAWAI — {period.upper()}"
    title_cell.font = Font(bold=True, size=13)
    title_cell.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 28

    # — Header row —
    header_fill = PatternFill(start_color='1E293B', end_color='1E293B', fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF', size=10)
    thin = Side(border_style='thin', color='CBD5E1')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col_idx, header in enumerate(_HEADERS, 1):
        cell = ws.cell(row=2, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = border
    ws.row_dimensions[2].height = 22

    # — Data rows —
    alt_fill = PatternFill(start_color='F1F5F9', end_color='F1F5F9', fill_type='solid')
    for row_idx, row_data in enumerate(_recap_rows(employees), 3):
        is_alt = (row_idx % 2 == 0)
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.alignment = Alignment(
                horizontal='left' if col_idx == 3 else 'center',
                vertical='center'
            )
            cell.border = border
            if is_alt:
                cell.fill = alt_fill
        ws.row_dimensions[row_idx].height = 18

    # — Column widths —
    for col_idx, width in enumerate([6, 18, 32, 11, 11, 16, 6, 6, 6, 6, 6, 6, 6, 6], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = width

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"Rekapitulasi_Kehadiran_{sample['month']}_{sample['year']}.xlsx"
    response = HttpResponse(
        output.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def export_pdf(request):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import mm

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    sample = employees[0]
    period = f"{MONTH_NAMES.get(sample['month'], sample['month'])} {sample['year']}"

    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A4),
        leftMargin=12*mm, rightMargin=12*mm,
        topMargin=12*mm, bottomMargin=12*mm,
    )

    title_style = ParagraphStyle(
        'T', fontSize=13, fontName='Helvetica-Bold', alignment=1, spaceAfter=2*mm
    )
    sub_style = ParagraphStyle(
        'S', fontSize=10, fontName='Helvetica', alignment=1, spaceAfter=5*mm
    )

    pdf_headers = ['No', 'NIP', 'Nama Pegawai', 'Hari\nKerja', 'Jam\nKerja', 'Keterlambatan',
                   'HN', 'TM1', 'TMM', 'PC1', 'PCM', 'TK', 'DL', 'CM']
    table_data = [pdf_headers] + _recap_rows(employees)

    col_widths = [9*mm, 26*mm, 58*mm, 13*mm, 13*mm, 22*mm,
                  9*mm, 9*mm, 9*mm, 9*mm, 9*mm, 9*mm, 9*mm, 9*mm]

    table = Table(table_data, colWidths=col_widths, repeatRows=1)

    ts = TableStyle([
        ('BACKGROUND',    (0, 0), (-1,  0), colors.HexColor('#1E293B')),
        ('TEXTCOLOR',     (0, 0), (-1,  0), colors.white),
        ('FONTNAME',      (0, 0), (-1,  0), 'Helvetica-Bold'),
        ('FONTSIZE',      (0, 0), (-1, -1), 8),
        ('ALIGN',         (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN',         (2, 1), (2,  -1), 'LEFT'),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID',          (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
        ('TOPPADDING',    (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING',   (0, 0), (-1, -1), 4),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 4),
    ])
    # Alternating row colors
    for i in range(1, len(table_data)):
        if i % 2 == 0:
            ts.add('BACKGROUND', (0, i), (-1, i), colors.HexColor('#F1F5F9'))
    table.setStyle(ts)

    doc.build([
        Paragraph('REKAPITULASI KEHADIRAN PEGAWAI', title_style),
        Paragraph(period, sub_style),
        table,
    ])
    output.seek(0)

    filename = f"Rekapitulasi_Kehadiran_{sample['month']}_{sample['year']}.pdf"
    response = HttpResponse(output.read(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
