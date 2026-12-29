import json,time,sys;sys.path.insert(0,'gia');import lay_gia as g
a=time.time();ma=g.ds_ma();print('##DS',','.join(ma),flush=True)
def t(n,f):
    a=time.time()
    try:r=f();print('##',n,round(time.time()-a,1),'s',str(r)[:1500],flush=True)
    except Exception as e:print('##',n,round(time.time()-a,1),'s LOI',type(e).__name__,str(e)[:150],flush=True)
L='https://trading.vietcap.com.vn/api/price/symbols/getList'
t('bang 2',lambda:g.goi(L,{'symbols':['VCB','ACV']},g.V,1))
def ca(k):
    o=[]
    for i in range(0,len(ma),k):o+=json.loads(g.goi(L,{'symbols':ma[i:i+k]},g.V,1))
    c=lambda f:sum(1 for x in o if f(x))
    return len(o),c(lambda x:(x.get('matchPrice') or {}).get('matchPrice')),c(lambda x:(x.get('listingInfo') or {}).get('refPrice'))
t('bang het 200',lambda:ca(200))
