"""Probe the real NetBox UI over HTTP (login + CSRF form posts) to learn field ids and the exact messages a browser shows.
Used to ground the Playwright assertions (the sandbox cannot run a browser)."""
import re, sys, requests
from bs4 import BeautifulSoup
B = 'http://127.0.0.1:8000'

def login(user, pw):
    s = requests.Session(); r = s.get(B + '/login/'); t = BeautifulSoup(r.text, 'html.parser').find('input', {'name': 'csrfmiddlewaretoken'})['value']
    r = s.post(B + '/login/', data={'username': user, 'password': pw, 'csrfmiddlewaretoken': t, 'next': '/'}, headers={'Referer': B + '/login/'}, allow_redirects=True)
    assert 'sessionid' in s.cookies, r.status_code; return s

def form(s, path):
    r = s.get(B + path); soup = BeautifulSoup(r.text, 'html.parser'); return r, soup

def fields(soup):
    return [(e.name, e.get('id'), e.get('name'), e.get('type'), 'required' if e.has_attr('required') else '') for e in soup.select('form input[name], form select[name], form textarea[name]') if e.get('type') != 'hidden']

def post(s, path, data, soup):
    tok = soup.find('input', {'name': 'csrfmiddlewaretoken'})['value']; d = dict(data, csrfmiddlewaretoken=tok)
    r = s.post(B + path, data=d, headers={'Referer': B + path}, allow_redirects=False); return r

def messages(html):
    soup = BeautifulSoup(html, 'html.parser'); out = []
    for e in soup.select('.invalid-feedback, .alert, .form-text.text-danger, .errorlist li'):
        t = ' '.join(e.get_text(' ', strip=True).split()); 
        if t: out.append(t)
    return out

if __name__ == '__main__':
    s = login('technician', 'Tech#12345')
    r, soup = form(s, '/dcim/racks/add/'); print('RACK ADD', r.status_code); [print('  ', f) for f in fields(soup) if f[2] in ('name','site','u_height','status','facility_id')]
    print('  buttons:', [(b.get_text(strip=True), b.get('name'), b.get('type')) for b in soup.select('form button')])
