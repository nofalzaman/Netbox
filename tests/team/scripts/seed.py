"""Seed synthetic data for the SQE project. Run: python manage.py nbshell < seed.py
Idempotent: safe to run repeatedly (used after reset_db)."""
from django.contrib.auth import get_user_model
from users.models import ObjectPermission, Token
from django.contrib.contenttypes.models import ContentType
from dcim.models import Site, Manufacturer, DeviceType, DeviceRole, Rack
User = get_user_model()

def mkuser(name, pw, **kw):
    u, _ = User.objects.get_or_create(username=name, defaults=kw)
    u.set_password(pw); 
    for k, v in kw.items(): setattr(u, k, v)
    u.save(); return u

admin = mkuser('sqe_admin', 'Admin#12345', is_superuser=True)
tech = mkuser('technician', 'Tech#12345')
aud = mkuser('auditor', 'Audit#12345')

def perm(name, users, actions, models):
    p, _ = ObjectPermission.objects.get_or_create(name=name, defaults={'actions': actions})
    p.actions = actions; p.save()
    p.users.set(users)
    p.object_types.set([ContentType.objects.get_for_model(m) for m in models])

perm('tech-change', [tech], ['view','add','change','delete'], [Site, Manufacturer, DeviceType, DeviceRole, Rack])
from dcim.models import Device
perm('tech-device', [tech], ['view','add','change','delete'], [Device])
perm('auditor-view', [aud], ['view'], [Site, Manufacturer, DeviceType, DeviceRole, Rack, Device])

site, _ = Site.objects.get_or_create(name='SQE Test Site', slug='sqe-test-site', defaults={'status':'active'})
mf, _ = Manufacturer.objects.get_or_create(name='Acme', slug='acme')
DeviceType.objects.get_or_create(model='Server-2U', slug='server-2u', manufacturer=mf, defaults={'u_height':2})
DeviceType.objects.get_or_create(model='Server-1U', slug='server-1u', manufacturer=mf, defaults={'u_height':1})
DeviceRole.objects.get_or_create(name='Server', slug='server', defaults={'color':'aa1409'})
for u in (admin, tech, aud):
    Token.objects.filter(user=u, description='sqe').delete()
    t = Token(user=u, description='sqe', version=1, token='sqe' + u.username.ljust(37,'x')[:37]); t.save()
print('SEED OK', Token.objects.filter(description='sqe').count())
