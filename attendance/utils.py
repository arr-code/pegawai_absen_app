import openpyxl
from pathlib import Path
import io

STATUS_LABELS = {
    'HN':      'Hadir Normal',
    'TM1':     'Terlambat Masuk',
    'TMM':     'Terlambat Malam',
    'PC1':     'Pulang Cepat',
    'PCM':     'Pulang Cepat & Terlambat',
    'TK':      'Tidak Hadir',
    'DL':      'Dinas Luar',
    'CM':      'Cuti',
    'TM1-PC1': 'Terlambat & Pulang Cepat',
}

STATUS_COLORS = {
    'HN':  '#22c55e',
    'TM1': '#f59e0b',
    'TMM': '#f97316',
    'PC1': '#ef4444',
    'PCM': '#f43f5e',
    'TK':  '#6b7280',
    'DL':  '#3b82f6',
    'CM':  '#8b5cf6',
}

def time_to_minutes(t):
    if t is None:
        return None
    if hasattr(t, 'hour'):
        return t.hour * 60 + t.minute + t.second / 60
    parts = str(t).split(':')
    try:
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return None


def parse_excel_file(file_obj):
    wb = openpyxl.load_workbook(file_obj)
    ws = wb['Sheet1']

    employees = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if row[0] is None:
            continue

        no, nip, name, year, month = row[0], row[1], row[2], row[3], row[4]

        attendance = []
        for day in range(31):
            col = 5 + day * 5
            time_in  = row[col]     if col     < len(row) else None
            time_out = row[col + 2] if col + 2 < len(row) else None
            status   = row[col + 3] if col + 3 < len(row) else None
            late     = row[col + 4] if col + 4 < len(row) else None

            work_hours = None
            if time_in and time_out:
                m_in  = time_to_minutes(time_in)
                m_out = time_to_minutes(time_out)
                if m_in is not None and m_out is not None and m_out > m_in:
                    work_hours = round((m_out - m_in) / 60, 2)

            attendance.append({
                'day':          day + 1,
                'time_in':      str(time_in)  if time_in  else None,
                'time_out':     str(time_out) if time_out else None,
                'status':       status,
                'late_minutes': int(late) if late else 0,
                'work_hours':   work_hours,
            })

        status_count = {}
        total_work_hours = 0.0
        total_late = 0
        work_days = 0

        for a in attendance:
            s = a['status']
            if s:
                for part in str(s).split('-'):
                    status_count[part] = status_count.get(part, 0) + 1
            is_dl = s and 'DL' in str(s).split('-')
            if a['work_hours']:
                total_work_hours += a['work_hours']
                work_days += 1
            elif a['time_in'] or a['time_out'] or is_dl:
                # Single punch (absen datang/pulang saja) or DL without clock data:
                # tetap hitung sebagai hari kerja, jam kerja = 0
                work_days += 1
            total_late += a['late_minutes']

        late_h = total_late // 60
        late_m = total_late % 60

        employees.append({
            'no':                 int(no),
            'nip':                str(nip),
            'name':               str(name),
            'year':               int(year),
            'month':              int(month),
            'work_days':          work_days,
            'total_work_hours':   round(total_work_hours, 2),
            'total_late_minutes': total_late,
            'late_display':       f"{late_h}j {late_m}m" if late_h else f"{late_m}m",
            'status_breakdown':   status_count,
            'attendance':         attendance,
        })

    return employees
