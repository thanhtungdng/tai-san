"""Tải bảng giá công khai (cổ phiếu cả ba sàn, NAV quỹ mở, tỷ giá USD, vàng thế giới) rồi ghi ra một tệp.
Tải cả bảng, không chọn mã theo danh mục của ai. Nguồn nào lỗi thì giữ số cũ của nguồn đó, app tự báo giá cũ theo ngày.
python3 lay_gia.py <tệp ra> [tệp cũ]"""
import datetime as dt, html, json, re, sys, time, urllib.request
VN = dt.timezone(dt.timedelta(hours=7)); N = 30; UA = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json, text/plain, */*'}
nay = dt.datetime.now(VN); ngay = lambda s: dt.datetime.fromtimestamp(s, VN).strftime('%Y-%m-%d')

def goi(u, data=None, dau=None, lan=3):
    for i in range(lan):
        try:
            q = urllib.request.Request(u, None if data is None else json.dumps(data).encode(), {**UA, **({'Content-Type': 'application/json'} if data is not None else {}), **(dau or {})})
            with urllib.request.urlopen(q, timeout=25) as r: return r.read().decode('utf-8')
        except Exception:
            if i == lan - 1: raise
            time.sleep(1.5 * (i + 1))

def gon(x): return int(x) if x == int(x) else round(x, 2)

V = {'Referer': 'https://trading.vietcap.com.vn/', 'Origin': 'https://trading.vietcap.com.vn'}

def co_phieu(cu):
    """Bảng giá cả ba sàn, mỗi lượt hỏi 200 mã. Lịch sử cộng dồn mỗi phiên từ bảng cũ."""
    goc = 'https://trading.vietcap.com.vn/api/price/symbols/'
    ma = sorted({x['symbol'] for x in json.loads(goi(goc + 'getAll', dau=V)) if x.get('board') in ('HSX', 'HOSE', 'HNX', 'UPCOM') and x.get('type') in ('STOCK', 'ETF') and re.fullmatch(r'[A-Z0-9]{3,10}', x['symbol'])})
    bang, dem = {}, {}
    for i in range(0, len(ma), 200):
        for x in json.loads(goi(goc + 'getList', {'symbols': ma[i:i + 200]}, V)):
            a, b = x.get('listingInfo') or {}, x.get('matchPrice') or {}; tc = a.get('refPrice') or 0; g = b.get('matchPrice') or tc
            if a.get('symbol') and g > 0: bang[a['symbol']] = (g, tc or g); n = str(a.get('tradingDate') or '')[:10]; dem[n] = dem.get(n, 0) + 1
    if len(bang) < 500: raise ValueError(f'bảng giá chỉ có {len(bang)} mã')
    phien = max(dem, key=dem.get)
    if not re.fullmatch(r'\d{4}-\d\d-\d\d', phien) or phien > nay.strftime('%Y-%m-%d'): raise ValueError('ngày phiên lạ')
    c = (cu or {}).get('cp') or {}; n0, d0 = c.get('n') or [], c.get('d') or {}
    if n0 and phien < n0[-1]: raise ValueError('nguồn trả phiên cũ hơn bảng đang có')
    if n0 and phien == n0[-1]: n0 = n0[:-1]; d0 = {m: [0, 0, x[2][:-1]] for m, x in d0.items()}
    n = (n0 + [phien])[-N:]; d = {}
    for m, (g, tc) in bang.items():
        a = ((d0.get(m) or [0, 0, []])[2] + [gon(g)])[-N:]; d[m] = [a[-1], gon(tc), a]
    print('cổ phiếu', len(d), 'mã, phiên', phien, 'lịch sử', len(n), 'phiên')
    return {'ng': 'Vietcap', 'ngay': phien, 'n': n, 'd': d}

def quy():
    ds = json.loads(goi('https://api.fmarket.vn/res/products/filter', {'types': ['NEW_FUND', 'TRADING_FUND'], 'issuerIds': [], 'sortOrder': 'DESC', 'sortField': 'navTo6Months', 'page': 1, 'pageSize': 200, 'isIpo': False, 'fundAssetTypes': [], 'bondRemainPeriods': [], 'searchField': '', 'isBuyByReward': False, 'thirdAppIds': []}))['data']['rows']
    d = {}
    for r in ds:
        m = str(r.get('shortName') or '').upper().strip()
        if not re.fullmatch(r'[A-Z0-9-]{2,15}', m) or not r.get('nav'): continue
        try:
            h = json.loads(goi('https://api.fmarket.vn/res/product/get-nav-history', {'isAllData': 0, 'productId': r['id'], 'fromDate': (nay - dt.timedelta(75)).strftime('%Y%m%d'), 'toDate': nay.strftime('%Y%m%d')}))['data']
            h = sorted({x['navDate']: gon(x['nav']) for x in h if x.get('nav') and x.get('navDate')}.items())[-N:]
        except Exception: h = []
        if not h: continue
        a = [x[1] for x in h]
        d[m] = [a[-1], a[-2] if len(a) > 1 else a[-1], a, h[-1][0], str(r.get('name') or m).strip()[:90], [x[0] for x in h]]
    if len(d) < 20: raise ValueError(f'chỉ có {len(d)} quỹ')
    moi = max(x[3] for x in d.values()); print('quỹ', len(d), moi)
    return {'ng': 'Fmarket', 'ngay': moi, 'd': d}

def usd(cu):
    s = goi('https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx')
    t = re.search(r'<Exrate CurrencyCode="USD"[^>]*Buy="([\d,.]+)" Transfer="([\d,.]+)" Sell="([\d,.]+)"', s)
    n = re.search(r'<DateTime>(\d+)/(\d+)/(\d{4})', s); mua, ck, ban = (gon(float(x.replace(',', ''))) for x in t.groups())
    if not 15000 < mua <= ck <= ban < 60000: raise ValueError('tỷ giá lạ')
    n = f'{n[3]}-{int(n[1]):02d}-{int(n[2]):02d}'; h = dict(zip((cu or {}).get('n', []), (cu or {}).get('h', [])))
    if len(h) < 5: # lần đầu: lấy lùi các ngày trước nếu nguồn cho
        for i in range(44, 0, -1):
            k = (nay - dt.timedelta(i)); 
            if k.weekday() > 4: continue
            try:
                for x in json.loads(goi('https://www.vietcombank.com.vn/api/exchangerates?date=' + k.strftime('%Y-%m-%d'), lan=1))['Data']:
                    if x['currencyCode'] == 'USD' and float(x['transfer']) > 15000: h[k.strftime('%Y-%m-%d')] = gon(float(x['transfer']))
            except Exception as e:
                print('tỷ giá ngày cũ:', type(e).__name__); break
    h[n] = ck; h = sorted(h.items())[-N:]; print('usd', ck, n, len(h), 'ngày')
    return {'ng': 'Vietcombank', 'ngay': n, 'mua': mua, 'ck': ck, 'ban': ban, 'n': [x[0] for x in h], 'h': [x[1] for x in h]}

def vang_tg():
    r = json.loads(goi('https://query1.finance.yahoo.com/v8/finance/chart/GC=F?range=3mo&interval=1d'))['chart']['result'][0]
    h = {ngay(t): gon(round(c, 1)) for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}; h = sorted(h.items())[-N:]
    if len(h) < 5 or not 500 < h[-1][1] < 50000: raise ValueError('giá vàng lạ')
    print('vàng thế giới', h[-1]); return {'ng': 'Yahoo Finance, hợp đồng COMEX', 'ngay': h[-1][0], 'oz': h[-1][1], 'n': [x[0] for x in h], 'h': [x[1] for x in h]}

def vang_vn(cu):
    """Giá mua vào, bán ra vàng miếng và vàng nhẫn của các hãng, đồng một chỉ. Trang nguồn không ghi giờ hãng đổi giá nên ngày ở đây là ngày tải."""
    s = re.sub(r'(?s)<(script|style)\b.*?</\1>', '', goi('https://topi.vn/gia-vang-hom-nay.html', dau={'Accept': 'text/html'}))
    s = re.sub(r'[\s|]*\|[\s|]*', '|', html.unescape(re.sub(r'<[^>]+>', '|', s))); d = {}; c = cu or {}; nay_ = nay.strftime('%Y-%m-%d')
    n0, d0 = c.get('n') or [], c.get('d') or {}
    if n0 and n0[-1] == nay_: n0 = n0[:-1]; d0 = {k: [0, 0, x[2][:-1]] for k, x in d0.items()}
    S = r'([\d.]{9,11})'
    for m in re.finditer(r'\|Giá vàng ([^|]{2,30})\|Đơn vị: VNĐ/chỉ\|Mua vào\|Bán ra\|Vàng miếng\|' + S + r'\|' + S + r'\|Vàng nhẫn\|' + S + r'\|' + S + r'(?=\|)', s):
        for loai, a, b in (('mieng', m[2], m[3]), ('nhan', m[4], m[5])):
            a, b = int(a.replace('.', '')), int(b.replace('.', ''))
            if 5e6 < a <= b < a * 1.1 and b < 1e8: d.setdefault(f'{m[1].strip()}|{loai}', [a, b, ((d0.get(f'{m[1].strip()}|{loai}') or [0, 0, []])[2] + [a])[-N:]])
    if len(d) < 6: raise ValueError(f'chỉ đọc được {len(d)} giá vàng')
    g = sorted(x[0] for x in d.values())[len(d) // 2]; d = {k: x for k, x in d.items() if abs(x[0] / g - 1) < .2}
    d = dict(sorted(d.items(), key=lambda x: (not x[0].startswith('DOJI|'), x[0].endswith('|mieng')))) # DOJI, vàng nhẫn trước
    n = (n0 + [nay_])[-N:]; print('vàng trong nước', len(d), 'giá', nay_)
    return {'ng': 'Trang tổng hợp giá của các hãng vàng', 'ngay': nay_, 'n': n, 'd': d}

if __name__ == '__main__':
    cu = {}
    try: cu = json.load(open(sys.argv[2]))
    except Exception: pass
    o, duoc = {'luc': nay.isoformat(timespec='seconds')}, 0
    for k, f in (('cp', lambda: co_phieu(cu)), ('ccq', quy), ('usd', lambda: usd(cu.get('usd'))), ('vt', vang_tg), ('vang', lambda: vang_vn(cu.get('vang')))):
        try: o[k] = f(); duoc += 1
        except Exception as e:
            print(f'::warning::{k}: {type(e).__name__} {str(e)[:150]}')
            if cu.get(k): o[k] = cu[k]
    if not duoc: sys.exit('Không nguồn nào trả giá, giữ nguyên bảng cũ.')
    json.dump(o, open(sys.argv[1], 'w'), ensure_ascii=False, separators=(',', ':')); print('được', duoc, 'trên 5 nguồn')
