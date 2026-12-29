"""Tải bảng giá công khai (cổ phiếu cả ba sàn, NAV quỹ mở, tỷ giá USD, vàng thế giới) rồi ghi ra một tệp.
Tải cả bảng, không chọn mã theo danh mục của ai. Nguồn nào lỗi thì giữ số cũ của nguồn đó, app tự báo giá cũ theo ngày.
python3 lay_gia.py <tệp ra> [tệp cũ]"""
import concurrent.futures as cf, datetime as dt, json, re, sys, time, urllib.request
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

def ds_ma():
    ma = sorted({x['symbol'] for x in json.loads(goi('https://trading.vietcap.com.vn/api/price/symbols/getAll', dau=V))
                 if x.get('board') in ('HSX', 'HOSE', 'HNX', 'UPCOM') and x.get('type') in ('STOCK', 'ETF') and re.fullmatch(r'[A-Z0-9]{3,10}', x['symbol'])})
    if len(ma) < 500: raise ValueError(f'danh sách mã chỉ có {len(ma)}')
    return ma

def tu_vietcap(ma): # mỗi lượt hỏi nhiều mã, trả giá đồng
    tho = {}
    for i in range(0, len(ma), 100):
        for x in json.loads(goi('https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart', {'timeFrame': 'ONE_DAY', 'symbols': ma[i:i + 100], 'to': int(time.time()), 'countBack': N + 5}, V)):
            h = {ngay(int(t)): float(c) for t, c in zip(x.get('t') or [], x.get('c') or []) if c}
            if h: tho[x['symbol']] = h
    g = sorted(max(h.items())[1] for h in tho.values())
    if g and g[len(g) // 2] < 1000: tho = {m: {n: c * 1000 for n, c in h.items()} for m, h in tho.items()}
    return 'Vietcap', tho

def tu_entrade(ma): # mỗi lượt một mã, giá nghìn đồng
    den = int(time.time()); tu = den - 55 * 86400; het = time.time() + 480
    def mot(m, lan=2):
        if time.time() > het: raise TimeoutError('hết giờ')
        j = json.loads(goi(f'https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?resolution=1D&symbol={m}&from={tu}&to={den}', lan=lan))
        return m, {ngay(t): c * 1000 for t, c in zip(j.get('t') or [], j.get('c') or []) if c}
    mot('VCB', 1); tho = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for f in cf.as_completed([ex.submit(mot, m) for m in ma]):
            try:
                m, h = f.result()
                if h: tho[m] = h
            except Exception: pass
    return 'DNSE Entrade', tho

def co_phieu():
    ma = ds_ma(); print('danh sách', len(ma), 'mã')
    for f in (tu_vietcap, tu_entrade):
        t = time.time()
        try:
            ten, tho = f(ma); print(ten, len(tho), 'mã,', round(time.time() - t), 'giây')
            if len(tho) >= 500: break
        except Exception as e: print(f'::warning::{f.__name__}: {type(e).__name__} {str(e)[:150]}')
    else: raise ValueError('không nguồn cổ phiếu nào đủ mã')
    dem = {}
    for h in tho.values():
        for n in h: dem[n] = dem.get(n, 0) + 1
    phien = sorted(n for n, k in dem.items() if k > len(tho) * .2)[-N:]
    d = {}
    for m, h in tho.items():
        a, cu = [], None
        for n in phien:
            cu = h.get(n, cu); a.append(cu)
        a = [gon(round(x, 2)) for x in a if x is not None]
        if a: d[m] = [a[-1], a[-2] if len(a) > 1 else a[-1], a]
    print('cổ phiếu', len(d), 'mã, phiên', phien[-1])
    return {'ng': ten, 'ngay': phien[-1], 'n': phien, 'd': d}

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

if __name__ == '__main__':
    cu = {}
    try: cu = json.load(open(sys.argv[2]))
    except Exception: pass
    o, duoc = {'luc': nay.isoformat(timespec='seconds')}, 0
    for k, f in (('cp', co_phieu), ('ccq', quy), ('usd', lambda: usd(cu.get('usd'))), ('vt', vang_tg)):
        try: o[k] = f(); duoc += 1
        except Exception as e:
            print(f'::warning::{k}: {type(e).__name__} {str(e)[:150]}')
            if cu.get(k): o[k] = cu[k]
    if not duoc: sys.exit('Không nguồn nào trả giá, giữ nguyên bảng cũ.')
    json.dump(o, open(sys.argv[1], 'w'), ensure_ascii=False, separators=(',', ':')); print('được', duoc, 'trên 4 nguồn')
