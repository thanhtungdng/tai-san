import json,time,sys;sys.path.insert(0,'gia');import lay_gia as g
def t(n,f):
    a=time.time()
    try:r=f();print('##',n,round(time.time()-a,1),'s',str(r)[:420],flush=True)
    except Exception as e:print('##',n,round(time.time()-a,1),'s LOI',type(e).__name__,str(e)[:150],flush=True)
now=int(time.time());U='https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart'
for k,b in {'2 ma':['VCB','ACB'],'1 ma':['VCB'],'VNINDEX':['VNINDEX']}.items(): t('vietcap '+k,lambda:g.goi(U,{'timeFrame':'ONE_DAY','symbols':b,'to':now,'countBack':5},g.V,1))
t('vietcap 100',lambda:[(len(x),x[:200]) for x in [g.goi(U,{'timeFrame':'ONE_DAY','symbols':g.ds_ma()[:100],'to':now,'countBack':35},g.V,1)]])
for i in range(6): t('entrade',lambda:len(g.goi(f'https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?resolution=1D&symbol={["VCB","FPT","HPG","SHS","ACV","BSR"][i]}&from={now-55*86400}&to={now}',lan=1)))
t('fmarket nav',lambda:g.goi('https://api.fmarket.vn/res/product/get-nav-history',{'isAllData':0,'productId':21,'fromDate':'20261201','toDate':'20261230'},lan=1))
t('vcb cu',lambda:g.goi('https://www.vietcombank.com.vn/api/exchangerates?date=2026-12-28',lan=1))
t('usd',lambda:g.usd(None));t('vang',g.vang_tg)
