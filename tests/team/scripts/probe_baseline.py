import requests, json
B='http://127.0.0.1:8000/api/dcim/'
def H(u): return {'Authorization':'Token sqe'+u.ljust(37,'x')[:37],'Content-Type':'application/json','Accept':'application/json'}
T=H('technician'); A=H('auditor')
site=requests.get(B+'sites/?slug=sqe-test-site',headers=T).json()['results'][0]['id']
dt=requests.get(B+'device-types/?slug=server-2u',headers=T).json()['results'][0]['id']
dt1=requests.get(B+'device-types/?slug=server-1u',headers=T).json()['results'][0]['id']
ro=requests.get(B+'device-roles/?slug=server',headers=T).json()['results'][0]['id']
def rack(name,h,hd=T,**k):
    r=requests.post(B+'racks/',headers=hd,json=dict(name=name,site=site,u_height=h,status='active',**k)); return r
def dev(name,rk,pos,face='front',typ=dt,hd=T):
    d=dict(name=name,device_type=typ,role=ro,site=site,rack=rk,status='active')
    if pos is not None: d['position']=pos
    if face: d['face']=face
    r=requests.post(B+'devices/',headers=hd,json=d); return r
def show(label,r):
    try: b=r.json()
    except: b=r.text
    print(f'{label:42s} {r.status_code} {json.dumps(b)[:110] if r.status_code>=400 else ""}')
for i,h in enumerate([0,1,2,12,99,100,101]): 
    r=rack(f'P-h{h}',h); show(f'rack u_height={h}',r)
show('rack duplicate name',rack('P-h12',12))
show('rack auditor create',rack('P-aud',12,A))
r=rack('P-main',12); rk=r.json()['id']
for lbl,pos,face in [('pos 0.5',0.5,'front'),('pos 0',0,'front'),('pos 1.25',1.25,'front'),('pos 13',13,'front'),('pos 11 no face',11,None),('pos 11 rear',11,'rear'),('pos 10',10,'front')]:
    show(lbl,dev('d-'+lbl.replace(' ','_'),rk,pos,face))
show('pos 11 front overlap (after 10)',dev('d-ov',rk,11,'front'))
show('pos 11 rear after 10 front 2U',dev('d-rear',rk,11,'rear'))
show('auditor place',dev('d-aud',rk,1,'front',hd=A))
show('1U at 12 front',dev('d-1u12',rk,12,'front',typ=dt1))
dd=requests.get(B+'racks/%d/'%rk,headers=T).json(); print('rack device_count',dd.get('device_count'))
show('shrink rack to 10 with dev at 10-11',requests.patch(B+'racks/%d/'%rk,headers=T,json={'u_height':10}))
show('shrink rack to 11',requests.patch(B+'racks/%d/'%rk,headers=T,json={'u_height':11}))
show('auditor delete rack',requests.delete(B+'racks/%d/'%rk,headers=A))
