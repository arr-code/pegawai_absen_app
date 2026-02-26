import io
import json
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse, Http404
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from .utils import parse_excel_file, STATUS_LABELS, STATUS_COLORS

SESSION_KEY         = 'attendance_data'
PEGAWAI_SESSION_KEY = 'pegawai_data'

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
    has_data = bool(request.session.get(SESSION_KEY))
    return render(request, 'attendance/upload.html', {'has_data': has_data})


def clear_session(request):
    """Clear attendance session data and return to upload."""
    request.session.pop(SESSION_KEY, None)
    return redirect('upload')


def _get_session_data(request):
    return request.session.get(SESSION_KEY)


def _is_dl(status):
    """Return True if the status code includes DL (Dinas Luar)."""
    return status and 'DL' in str(status).split('-')


def _day_effective(raw_hours, weekday, jadwal, status=None):
    """
    Effective hours for one attendance day.
    Cap = scheduled hours for that day type minus break.
    DL (Dinas Luar) always gets full scheduled credit regardless of clock data.
    weekday: 0=Mon … 4=Fri, 5=Sat, 6=Sun
    """
    if weekday == 4:          # Jumat
        scheduled = float(jadwal.jam_jumat)
        istirahat = float(jadwal.jam_istirahat_jumat)
    else:                     # Sen-Kam (dan Sabtu jika masuk)
        scheduled = float(jadwal.jam_senin_kamis)
        istirahat = float(jadwal.jam_istirahat)
    cap = max(0.0, scheduled - istirahat)
    if _is_dl(status):
        return cap
    if not raw_hours:
        return 0.0
    return min(max(0.0, raw_hours - istirahat), cap)


def _apply_cap(employees, jadwal_5, jadwal_6=None, hari_kerja_5=None):
    """
    Add jam_kerja_terhitung (capped effective hours) to each employee.
    If jadwal_6 and hari_kerja_5 are provided, auto-selects jadwal per employee:
      - work_days > hari_kerja_5  →  use jadwal_6 (6-day schedule)
      - otherwise                 →  use jadwal_5 (5-day schedule)
    Also stores jadwal_tipe (5 or 6) on each employee record.
    """
    from datetime import date

    result = []
    for emp in employees:
        year, month = emp['year'], emp['month']
        if jadwal_6 is not None and hari_kerja_5 is not None and emp['work_days'] > hari_kerja_5:
            jadwal = jadwal_6
        else:
            jadwal = jadwal_5
        total_eff = 0.0
        for a in emp['attendance']:
            status = a.get('status')
            if not a['work_hours'] and not _is_dl(status):
                continue
            try:
                wd = date(year, month, a['day']).weekday()
            except ValueError:
                continue
            total_eff += _day_effective(a['work_hours'], wd, jadwal, status=status)
        result.append({**emp, 'jam_kerja_terhitung': round(total_eff, 2), 'jadwal_tipe': jadwal.tipe_hari})
    return result


def dashboard(request):
    from .models import JadwalKerja, HariLibur

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)

    sample = employees[0]
    hari_libur_qs = HariLibur.objects.all()
    hari_kerja_5, _, _ = _hitung_max_jam(sample['year'], sample['month'], jadwal_5, hari_libur_qs)

    # Auto-select jadwal per employee: if work_days > max 5-day working days, use 6-day schedule
    enriched = _apply_cap(employees, jadwal_5, jadwal_6=jadwal_6, hari_kerja_5=hari_kerja_5)

    total_work_hours = sum(e['total_work_hours'] for e in enriched)
    total_late       = sum(e['total_late_minutes'] for e in enriched)
    total_absent     = sum(e['status_breakdown'].get('TK', 0) for e in enriched)
    total_hadir      = sum(e['work_days'] for e in enriched)

    top_late   = sorted(enriched, key=lambda e: e['total_late_minutes'], reverse=True)[:5]
    top_absent = sorted(enriched, key=lambda e: e['status_breakdown'].get('TK', 0), reverse=True)[:5]
    top_hours  = sorted(enriched, key=lambda e: e['jam_kerja_terhitung'], reverse=True)[:5]

    all_status = {}
    for e in enriched:
        for k, v in e['status_breakdown'].items():
            all_status[k] = all_status.get(k, 0) + v

    all_status_labeled = [
        {'code': k, 'label': STATUS_LABELS.get(k, k), 'count': v, 'color': STATUS_COLORS.get(k, '#888')}
        for k, v in sorted(all_status.items(), key=lambda x: -x[1])
    ]
    total_entries = sum(x['count'] for x in all_status_labeled) or 1

    period = f"{MONTH_NAMES.get(sample['month'], sample['month'])} {sample['year']}"

    context = {
        'period':           period,
        'total_employees':  len(enriched),
        'total_work_hours': round(total_work_hours, 1),
        'total_late_hours': round(total_late / 60, 1),
        'total_absent':     total_absent,
        'total_hadir':      total_hadir,
        'top_late':         top_late,
        'top_absent':       top_absent,
        'top_hours':        top_hours,
        'all_status':       all_status_labeled,
        'total_entries':    total_entries,
        'hari_kerja_5':     hari_kerja_5,
        'max_jam_per_hari': round(float(jadwal_5.jam_senin_kamis) - float(jadwal_5.jam_istirahat), 1),
        'employees_json': json.dumps([
            {'no': e['no'], 'nip': e['nip'], 'name': e['name'],
             'work_days': e['work_days'],
             'total_work_hours': e['total_work_hours'],
             'jam_kerja_terhitung': e['jam_kerja_terhitung'],
             'jadwal_tipe': e['jadwal_tipe'],
             'total_late_minutes': e['total_late_minutes'], 'late_display': e['late_display'],
             'status_breakdown': e['status_breakdown']}
            for e in enriched
        ]),
    }
    return render(request, 'attendance/dashboard.html', context)


def employee_detail(request, nip):
    from .models import JadwalKerja, HariLibur

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')
    emp = next((e for e in employees if e['nip'] == str(nip)), None)
    if not emp:
        raise Http404

    from datetime import date as _date
    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)

    year, month = emp['year'], emp['month']
    hari_libur_qs = HariLibur.objects.all()
    hari_kerja_5, _, _ = _hitung_max_jam(year, month, jadwal_5, hari_libur_qs)

    # Auto-detect: use jadwal_6 if employee worked more days than 5-day schedule allows
    jadwal = jadwal_6 if emp['work_days'] > hari_kerja_5 else jadwal_5

    # Build per-day attendance with effective_hours (day-type-aware cap)
    attendance_eff = []
    total_eff = 0.0
    for a in emp['attendance']:
        eff = None
        status = a.get('status')
        if a['work_hours'] or _is_dl(status):
            try:
                wd = _date(year, month, a['day']).weekday()
            except ValueError:
                wd = 0
            eff = round(_day_effective(a['work_hours'], wd, jadwal, status=status), 2)
            total_eff += eff
        attendance_eff.append({**a, 'effective_hours': eff})

    emp_display = {**emp,
                   'attendance': attendance_eff,
                   'total_work_hours': round(total_eff, 2)}

    status_rows = [
        {'code': k, 'label': STATUS_LABELS.get(k, k), 'count': v, 'color': STATUS_COLORS.get(k, '#888')}
        for k, v in sorted(emp['status_breakdown'].items(), key=lambda x: -x[1])
    ]
    period = f"{MONTH_NAMES.get(emp['month'], emp['month'])} {emp['year']}"

    # Calendar offset: Sunday-first grid; (weekday+1)%7 → Sun=0, Mon=1, … Sat=6
    cal_offset = (_date(year, month, 1).weekday() + 1) % 7

    return render(request, 'attendance/detail.html', {
        'emp': emp_display, 'status_rows': status_rows,
        'STATUS_LABELS': STATUS_LABELS, 'STATUS_COLORS': STATUS_COLORS,
        'period': period,
        'cal_offset': range(cal_offset),
        'jadwal_tipe': jadwal.tipe_hari,
        'hari_kerja_5': hari_kerja_5,
    })


def kalkulasi_skp(request):
    from .models import JadwalKerja, HariLibur

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    sample = employees[0]
    year   = sample['year']
    month  = sample['month']
    period = f"{MONTH_NAMES.get(month, month)} {year}"

    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)

    try:
        selected = int(request.GET.get('jadwal', 5))
        if selected not in (5, 6):
            selected = 5
    except (ValueError, TypeError):
        selected = 5

    jadwal = jadwal_5 if selected == 5 else jadwal_6

    from datetime import date as _date
    hari_libur_qs = HariLibur.objects.all()
    hari_kerja_bulan, jam_kerja_bulan, breakdown = _hitung_max_jam(year, month, jadwal, hari_libur_qs)

    emp_rows = []
    for emp in employees:
        total_jam_capped = 0.0
        for a in emp['attendance']:
            status = a.get('status')
            if not a['work_hours'] and not _is_dl(status):
                continue
            try:
                wd = _date(year, month, a['day']).weekday()
            except ValueError:
                continue
            total_jam_capped += _day_effective(a['work_hours'], wd, jadwal, status=status)
        total_jam_capped = round(total_jam_capped, 2)

        pct_hari = round(emp['work_days'] / hari_kerja_bulan * 100, 1) if hari_kerja_bulan else 0
        pct_jam  = round(total_jam_capped / jam_kerja_bulan * 100, 1) if jam_kerja_bulan else 0

        emp_rows.append({**emp,
                         'total_jam_capped': total_jam_capped,
                         'pct_hari': pct_hari,
                         'pct_jam':  pct_jam})

    return render(request, 'attendance/kalkulasi_skp.html', {
        'employees':        emp_rows,
        'period':           period,
        'jadwal':           jadwal,
        'jadwal_5':         jadwal_5,
        'jadwal_6':         jadwal_6,
        'hari_kerja_bulan': hari_kerja_bulan,
        'jam_kerja_bulan':  jam_kerja_bulan,
        'max_jam_per_hari': round(float(jadwal.jam_senin_kamis) - float(jadwal.jam_istirahat), 1),
        'breakdown':        breakdown,
        'selected':         selected,
    })


def _sanitize_pegawai_record(raw):
    """Sanitize one raw dict: spaces→_ in keys, strip values, strip Excel apostrophe, add nama_lengkap."""
    emp = {}
    for k, v in raw.items():
        key = str(k).strip().replace(' ', '_') if k else 'UNKNOWN'
        if v is not None and hasattr(v, 'strftime'):
            val = v.strftime('%d/%m/%Y')
        elif v is not None:
            val = str(v).strip().lstrip("'")   # strip Excel leading-apostrophe artifact
        else:
            val = ''
        emp[key] = val
    parts = [emp.get('GELAR_DEPAN', ''), emp.get('NAMA', ''), emp.get('GELAR_BELAKANG', '')]
    emp['nama_lengkap'] = ' '.join(p for p in parts if p)
    return emp


def _parse_pegawai_excel(f):
    """Parse pegawai Excel file."""
    wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        raise ValueError('File kosong')
    raw_headers = [str(h).strip() if h else f'COL{i}' for i, h in enumerate(rows[0])]
    result = []
    for row in rows[1:]:
        raw = {raw_headers[j]: (row[j] if j < len(row) else None) for j in range(len(raw_headers))}
        if any(v for v in raw.values() if v is not None):
            result.append(_sanitize_pegawai_record(raw))
    return result


def _parse_pegawai_json(f):
    """Parse pegawai JSON file. Supports {"pns":[...]} or top-level array."""
    import json as _json
    data = _json.load(f)
    if isinstance(data, dict):
        records = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        records = data
    return [_sanitize_pegawai_record(r) for r in records if any(v for v in r.values() if v)]


def daftar_pegawai(request):
    from pathlib import Path
    from django.conf import settings as djsettings

    error = None
    success = None

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'upload':
            f = request.FILES.get('data_file')
            if not f:
                error = 'Pilih file terlebih dahulu.'
            elif f.name.endswith('.json'):
                try:
                    data = _parse_pegawai_json(f)
                    request.session[PEGAWAI_SESSION_KEY] = data
                    request.session.modified = True
                    success = f'{len(data)} data pegawai berhasil dimuat.'
                except Exception as e:
                    error = f'Gagal membaca file: {str(e)}'
            elif f.name.endswith(('.xlsx', '.xls')):
                try:
                    data = _parse_pegawai_excel(f)
                    request.session[PEGAWAI_SESSION_KEY] = data
                    request.session.modified = True
                    success = f'{len(data)} data pegawai berhasil dimuat.'
                except Exception as e:
                    error = f'Gagal membaca file: {str(e)}'
            else:
                error = 'Format tidak didukung. Gunakan .json atau .xlsx'

        elif action == 'autoload':
            json_path = Path(djsettings.BASE_DIR) / 'data_asn.json'
            if json_path.exists():
                try:
                    with open(json_path, encoding='utf-8') as jf:
                        data = _parse_pegawai_json(jf)
                    request.session[PEGAWAI_SESSION_KEY] = data
                    request.session.modified = True
                    success = f'{len(data)} data pegawai dimuat dari data_asn.json.'
                except Exception as e:
                    error = f'Gagal membaca data_asn.json: {str(e)}'
            else:
                error = 'File data_asn.json tidak ditemukan di direktori project.'

    all_data = request.session.get(PEGAWAI_SESSION_KEY, [])

    # Check if data_asn.json is available for auto-load button
    has_json_file = (Path(djsettings.BASE_DIR) / 'data_asn.json').exists()

    q = request.GET.get('q', '').strip()
    if q:
        ql = q.lower()
        filtered = [e for e in all_data if
                    ql in e.get('NAMA', '').lower() or
                    ql in e.get('NIP_BARU', '').lower() or
                    ql in e.get('JABATAN_NAMA', '').lower() or
                    ql in e.get('UNOR_NAMA', '').lower()]
    else:
        filtered = all_data

    per_page = 25
    total = len(filtered)
    total_pages = max(1, (total + per_page - 1) // per_page)
    try:
        page = min(max(1, int(request.GET.get('page', 1))), total_pages)
    except (ValueError, TypeError):
        page = 1

    start = (page - 1) * per_page
    page_data = [
        {**e, 'row_no': start + i + 1}
        for i, e in enumerate(filtered[start:start + per_page])
    ]

    page_range = range(max(1, page - 2), min(total_pages + 1, page + 3))

    return render(request, 'attendance/daftar_pegawai.html', {
        'employees':    page_data,
        'total':        total,
        'page':         page,
        'total_pages':  total_pages,
        'per_page':     per_page,
        'page_range':   page_range,
        'q':            q,
        'has_data':     bool(all_data),
        'has_json_file': has_json_file,
        'error':        error,
        'success':      success,
    })


def pegawai_detail(request, nip):
    all_data = request.session.get(PEGAWAI_SESSION_KEY, [])
    emp = next(
        (e for e in all_data if e.get('NIP_BARU') == nip or e.get('NIP_LAMA') == nip),
        None,
    )
    if not emp:
        raise Http404
    return render(request, 'attendance/pegawai_detail.html', {
        'emp': emp,
        'nama_lengkap': emp.get('_nama_lengkap', emp.get('NAMA', '')),
    })


def clear_pegawai(request):
    if request.method == 'POST':
        request.session.pop(PEGAWAI_SESSION_KEY, None)
    return redirect('daftar_pegawai')


def _hitung_max_jam(year, month, jadwal, hari_libur_qs):
    """
    jadwal: JadwalKerja instance.
    jam_khusus queryset fetched via jadwal.jam_khusus.all().
    Returns (total_hari, total_jam_efektif, breakdown_list).
    breakdown_list items: {label, hari_type, jam_bruto, jam_efektif, hari, is_khusus}
    """
    import calendar
    from datetime import date, timedelta

    _, days_in_month = calendar.monthrange(year, month)
    istirahat_normal = float(jadwal.jam_istirahat)
    istirahat_jumat  = float(jadwal.jam_istirahat_jumat)

    holiday_dates = set()
    for h in hari_libur_qs:
        d = h.tanggal_mulai
        while d <= h.tanggal_selesai:
            if d.year == year and d.month == month:
                holiday_dates.add(d)
            d += timedelta(days=1)

    jam_khusus_list = list(jadwal.jam_khusus.all())

    # key: (keterangan_khusus_or_None, hari_type_str) → {hari, jam_bruto}
    counts = {}
    total_hari = 0
    total_jam  = 0.0

    for day in range(1, days_in_month + 1):
        d = date(year, month, day)
        wd = d.weekday()  # 0=Sen … 4=Jum, 5=Sab, 6=Min

        if jadwal.tipe_hari == 5 and wd >= 5:
            continue
        if jadwal.tipe_hari == 6 and wd == 6:
            continue
        if d in holiday_dates:
            continue

        khusus = next(
            (jk for jk in jam_khusus_list if jk.tanggal_mulai <= d <= jk.tanggal_selesai),
            None,
        )

        if wd <= 3:
            hari_type = 'Sen-Kam'
            jam_bruto = float(khusus.jam_senin_kamis if khusus else jadwal.jam_senin_kamis)
        elif wd == 4:
            hari_type = 'Jumat'
            jam_bruto = float(khusus.jam_jumat if khusus else jadwal.jam_jumat)
        else:
            hari_type = 'Sabtu'
            jam_bruto = float(khusus.jam_senin_kamis if khusus else jadwal.jam_senin_kamis)

        label_k = khusus.keterangan if khusus else None
        # Use khusus override if set, otherwise use day-type default from jadwal
        if wd == 4:
            istirahat_hari = (float(khusus.jam_istirahat_jumat)
                              if (khusus and khusus.jam_istirahat_jumat is not None)
                              else istirahat_jumat)
        else:
            istirahat_hari = (float(khusus.jam_istirahat)
                              if (khusus and khusus.jam_istirahat is not None)
                              else istirahat_normal)
        key = (label_k, hari_type, jam_bruto, istirahat_hari)
        entry = counts.setdefault(key, {'hari': 0, 'jam_bruto': jam_bruto, 'istirahat': istirahat_hari})
        entry['hari'] += 1
        total_hari += 1
        total_jam  += max(0.0, jam_bruto - istirahat_hari)

    breakdown = []
    for (label_k, hari_type, jam_bruto, istirahat_hari), entry in counts.items():
        jam_efektif = round(max(0.0, jam_bruto - istirahat_hari), 1)
        breakdown.append({
            'label':       label_k or 'Normal',
            'hari_type':   hari_type,
            'jam_bruto':   jam_bruto,
            'jam_efektif': jam_efektif,
            'hari':        entry['hari'],
            'is_khusus':   label_k is not None,
        })
    breakdown.sort(key=lambda x: (x['is_khusus'], x['hari_type']))

    return total_hari, round(total_jam, 1), breakdown


def pengaturan(request):
    from .models import HariLibur, JamKerjaKhusus, JenisPegawai, JadwalKerja
    from datetime import date

    # Ensure both jadwal singletons exist
    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)

    error = None
    success = None

    if request.method == 'POST':
        action = request.POST.get('action', '')

        if action == 'save_jadwal':
            try:
                pk = int(request.POST.get('jadwal_pk'))
                obj = JadwalKerja.objects.get(pk=pk)
                obj.jam_senin_kamis     = float(request.POST.get('jam_senin_kamis', 8))
                obj.jam_jumat           = float(request.POST.get('jam_jumat', 5.5))
                obj.jam_istirahat       = float(request.POST.get('jam_istirahat', 1))
                obj.jam_istirahat_jumat = float(request.POST.get('jam_istirahat_jumat', 1))
                obj.max_jam_per_hari    = float(request.POST.get('max_jam_per_hari', 8))
                obj.save()
                # Refresh local singleton so context shows updated values
                if obj.tipe_hari == 5:
                    jadwal_5 = obj
                else:
                    jadwal_6 = obj
                success = f'Jadwal {obj.tipe_hari} hari/minggu berhasil disimpan.'
            except (ValueError, TypeError, JadwalKerja.DoesNotExist):
                error = 'Data jadwal tidak valid.'

        elif action == 'add_jenis':
            nama = request.POST.get('nama', '').strip()
            try:
                jadwal_pk = int(request.POST.get('jadwal_kerja_id'))
                jadwal = JadwalKerja.objects.get(pk=jadwal_pk)
                if not nama:
                    raise ValueError
                JenisPegawai.objects.create(nama=nama, jadwal_kerja=jadwal)
                success = f'Jenis pegawai "{nama}" berhasil ditambahkan.'
            except (ValueError, TypeError):
                error = 'Isi semua field dengan nilai yang valid.'
            except JadwalKerja.DoesNotExist:
                error = 'Jadwal kerja tidak ditemukan.'
            except Exception:
                error = 'Nama jenis pegawai sudah ada.'

        elif action == 'add_khusus':
            mulai     = request.POST.get('tanggal_mulai', '').strip()
            selesai   = request.POST.get('tanggal_selesai', '').strip()
            keterangan = request.POST.get('keterangan', '').strip()
            try:
                jadwal_pk   = int(request.POST.get('jadwal_kerja_id'))
                jadwal      = JadwalKerja.objects.get(pk=jadwal_pk)
                jam_sk      = float(request.POST.get('jam_senin_kamis', 0))
                jam_jum     = float(request.POST.get('jam_jumat', 0))
                ist_raw       = request.POST.get('jam_istirahat', '').strip()
                jam_ist       = float(ist_raw) if ist_raw else None
                ist_jumat_raw = request.POST.get('jam_istirahat_jumat', '').strip()
                jam_ist_jumat = float(ist_jumat_raw) if ist_jumat_raw else None
                if not mulai or not selesai or not keterangan or jam_sk <= 0 or jam_jum <= 0:
                    raise ValueError
                if selesai < mulai:
                    error = 'Tanggal selesai tidak boleh sebelum tanggal mulai.'
                else:
                    JamKerjaKhusus.objects.create(
                        jadwal_kerja=jadwal,
                        tanggal_mulai=mulai, tanggal_selesai=selesai,
                        jam_senin_kamis=jam_sk, jam_jumat=jam_jum,
                        jam_istirahat=jam_ist, jam_istirahat_jumat=jam_ist_jumat,
                        keterangan=keterangan,
                    )
                    success = 'Jam kerja khusus berhasil ditambahkan.'
            except (ValueError, TypeError):
                error = 'Isi semua field dengan nilai yang valid.'
            except JadwalKerja.DoesNotExist:
                error = 'Jadwal kerja tidak ditemukan.'

        elif action == 'add_libur':
            mulai      = request.POST.get('tanggal_mulai', '').strip()
            selesai    = request.POST.get('tanggal_selesai', '').strip()
            keterangan = request.POST.get('keterangan', '').strip()
            if not mulai or not selesai or not keterangan:
                error = 'Semua field wajib diisi.'
            elif selesai < mulai:
                error = 'Tanggal selesai tidak boleh sebelum tanggal mulai.'
            else:
                try:
                    HariLibur.objects.create(
                        tanggal_mulai=mulai, tanggal_selesai=selesai,
                        keterangan=keterangan,
                    )
                    success = 'Hari libur berhasil ditambahkan.'
                except Exception:
                    error = 'Gagal menyimpan hari libur.'

    today = date.today()
    try:
        sel_month = int(request.GET.get('month', today.month))
        sel_year  = int(request.GET.get('year',  today.year))
        if not (1 <= sel_month <= 12):
            raise ValueError
    except (ValueError, TypeError):
        sel_month, sel_year = today.month, today.year

    hari_libur_qs = HariLibur.objects.all()

    def _summary_row(jadwal):
        th, tj, bk = _hitung_max_jam(sel_year, sel_month, jadwal, hari_libur_qs)
        return {
            'jadwal':    jadwal,
            'total_hari': th,
            'total_jam':  tj,
            'breakdown':  bk,
            'jenis_list': list(jadwal.jenis_pegawai.all()),
        }

    s5 = _summary_row(jadwal_5)
    s6 = _summary_row(jadwal_6)
    context = {
        'jadwal_5':    jadwal_5,
        'jadwal_6':    jadwal_6,
        'summary_5':   s5,
        'summary_6':   s6,
        'summary_list': [s5, s6],
        'jadwal_list':  [jadwal_5, jadwal_6],
        'jenis_list':  JenisPegawai.objects.select_related('jadwal_kerja').all(),
        'jam_khusus':  JamKerjaKhusus.objects.select_related('jadwal_kerja').all(),
        'hari_libur':  hari_libur_qs,
        'error':       error,
        'success':     success,
        'sel_month':   sel_month,
        'sel_year':    sel_year,
        'months': list(enumerate(
            ['Januari','Februari','Maret','April','Mei','Juni',
             'Juli','Agustus','September','Oktober','November','Desember'], 1)),
        'years': list(range(today.year - 2, today.year + 3)),
    }
    return render(request, 'attendance/pengaturan.html', context)


def hapus_hari_libur(request, pk):
    from .models import HariLibur
    if request.method == 'POST':
        HariLibur.objects.filter(pk=pk).delete()
    return redirect('pengaturan')


def hapus_jam_khusus(request, pk):
    from .models import JamKerjaKhusus
    if request.method == 'POST':
        JamKerjaKhusus.objects.filter(pk=pk).delete()
    return redirect('pengaturan')


def hapus_jenis_pegawai(request, pk):
    from .models import JenisPegawai
    if request.method == 'POST':
        JenisPegawai.objects.filter(pk=pk).delete()
    return redirect('pengaturan')


def edit_hari_libur(request, pk):
    from .models import HariLibur
    if request.method == 'POST':
        try:
            obj = HariLibur.objects.get(pk=pk)
            mulai      = request.POST.get('tanggal_mulai', '').strip()
            selesai    = request.POST.get('tanggal_selesai', '').strip()
            keterangan = request.POST.get('keterangan', '').strip()
            if mulai and selesai and keterangan and selesai >= mulai:
                obj.tanggal_mulai = mulai
                obj.tanggal_selesai = selesai
                obj.keterangan = keterangan
                obj.save()
        except HariLibur.DoesNotExist:
            pass
    return redirect('pengaturan')


def edit_jam_khusus(request, pk):
    from .models import JamKerjaKhusus, JadwalKerja
    if request.method == 'POST':
        try:
            obj        = JamKerjaKhusus.objects.get(pk=pk)
            mulai      = request.POST.get('tanggal_mulai', '').strip()
            selesai    = request.POST.get('tanggal_selesai', '').strip()
            keterangan = request.POST.get('keterangan', '').strip()
            jam_sk    = float(request.POST.get('jam_senin_kamis', 0))
            jam_jum   = float(request.POST.get('jam_jumat', 0))
            ist_raw       = request.POST.get('jam_istirahat', '').strip()
            jam_ist       = float(ist_raw) if ist_raw else None
            ist_jumat_raw = request.POST.get('jam_istirahat_jumat', '').strip()
            jam_ist_jumat = float(ist_jumat_raw) if ist_jumat_raw else None
            jadwal_pk = int(request.POST.get('jadwal_kerja_id', obj.jadwal_kerja_id))
            if mulai and selesai and keterangan and jam_sk > 0 and jam_jum > 0 and selesai >= mulai:
                obj.jadwal_kerja_id     = jadwal_pk
                obj.tanggal_mulai       = mulai
                obj.tanggal_selesai     = selesai
                obj.jam_senin_kamis     = jam_sk
                obj.jam_jumat           = jam_jum
                obj.jam_istirahat       = jam_ist
                obj.jam_istirahat_jumat = jam_ist_jumat
                obj.keterangan          = keterangan
                obj.save()
        except (JamKerjaKhusus.DoesNotExist, ValueError):
            pass
    return redirect('pengaturan')


def edit_jenis_pegawai(request, pk):
    from .models import JenisPegawai, JadwalKerja
    if request.method == 'POST':
        try:
            obj       = JenisPegawai.objects.get(pk=pk)
            nama      = request.POST.get('nama', '').strip()
            jadwal_pk = int(request.POST.get('jadwal_kerja_id', obj.jadwal_kerja_id))
            jadwal    = JadwalKerja.objects.get(pk=jadwal_pk)
            if nama:
                obj.nama = nama
                obj.jadwal_kerja = jadwal
                obj.save()
        except (JenisPegawai.DoesNotExist, JadwalKerja.DoesNotExist, ValueError):
            pass
    return redirect('pengaturan')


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
_HEADERS = ['No', 'NIP', 'Nama Pegawai', 'Hari Kerja', 'Jam Kerja', 'Jam Terhitung', 'Keterlambatan'] + _STATUS_COLS


def _recap_rows(employees):
    """Return list-of-lists data rows for export."""
    rows = []
    for emp in employees:
        sb = emp['status_breakdown']
        rows.append([
            emp['no'], emp['nip'], emp['name'],
            emp['work_days'], emp['total_work_hours'],
            emp.get('jam_kerja_terhitung', ''), emp['late_display'],
        ] + [sb.get(s, 0) for s in _STATUS_COLS])
    return rows


def export_excel(request):
    from .models import JadwalKerja, HariLibur

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)
    sample = employees[0]
    hari_kerja_5, _, _ = _hitung_max_jam(sample['year'], sample['month'], jadwal_5, HariLibur.objects.all())
    employees = _apply_cap(employees, jadwal_5, jadwal_6=jadwal_6, hari_kerja_5=hari_kerja_5)

    sample = employees[0]
    period = f"{MONTH_NAMES.get(sample['month'], sample['month'])} {sample['year']}"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rekapitulasi Kehadiran"

    # — Title row —
    ws.merge_cells('A1:O1')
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
    for col_idx, width in enumerate([6, 18, 32, 11, 11, 13, 16, 6, 6, 6, 6, 6, 6, 6, 6], 1):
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
    from .models import JadwalKerja, HariLibur

    employees = _get_session_data(request)
    if not employees:
        return redirect('upload')

    jadwal_5, _ = JadwalKerja.objects.get_or_create(tipe_hari=5)
    jadwal_6, _ = JadwalKerja.objects.get_or_create(tipe_hari=6)
    sample_emp = employees[0]
    hari_kerja_5, _, _ = _hitung_max_jam(sample_emp['year'], sample_emp['month'], jadwal_5, HariLibur.objects.all())
    employees = _apply_cap(employees, jadwal_5, jadwal_6=jadwal_6, hari_kerja_5=hari_kerja_5)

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

    pdf_headers = ['No', 'NIP', 'Nama Pegawai', 'Hari\nKerja', 'Jam\nKerja', 'Jam\nTerhitung', 'Keterlambatan',
                   'HN', 'TM1', 'TMM', 'PC1', 'PCM', 'TK', 'DL', 'CM']
    table_data = [pdf_headers] + _recap_rows(employees)

    col_widths = [9*mm, 26*mm, 52*mm, 13*mm, 13*mm, 13*mm, 22*mm,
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
