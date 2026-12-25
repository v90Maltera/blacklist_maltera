'use client';

import { useEffect, useState } from 'react';
import { ShieldCheck, Search, Users, Activity, AlertTriangle, Fingerprint, Network, LockKeyhole } from 'lucide-react';

declare global { interface Window { Telegram?: { WebApp?: { initData: string; ready(): void; expand(): void } } } }
const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export default function Home() {
  const [initData,setInitData]=useState('');
  const [role,setRole]=useState('guest');
  const [stats,setStats]=useState<any>(null);
  const [id,setId]=useState('');
  const [result,setResult]=useState<any>(null);
  const [error,setError]=useState('');
  const [incidents,setIncidents]=useState<any[]>([]);
  useEffect(()=>{const app=window.Telegram?.WebApp;if(app?.initData){app.ready();app.expand();setInitData(app.initData)}else setError('Откройте приложение через Telegram для авторизации.')},[]);
  useEffect(()=>{if(!initData)return;const headers={'X-Telegram-Init-Data':initData};Promise.all([fetch(API+'/api/v1/me',{headers}),fetch(API+'/api/v1/overview',{headers})]).then(async([m,s])=>{if(!m.ok||!s.ok)throw new Error('Не удалось подключиться к API');const me=await m.json();setRole(me.role);setStats(await s.json());if(['network_moderator','senior_moderator','super_admin'].includes(me.role)){const r=await fetch(API+'/api/v1/incidents?limit=8',{headers});if(r.ok)setIncidents(await r.json())}}).catch(e=>setError(e.message))},[initData]);
  async function lookup(){setError('');setResult(null);try{const r=await fetch(API+'/api/v1/incidents/'+id,{headers:{'X-Telegram-Init-Data':initData}});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Ошибка проверки');setResult(data)}catch(e){setError(e instanceof Error?e.message:'Ошибка API')}}
  return <main className="shell"><header className="top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>BLACKLIST <i>NETWORK</i></b><small>GLOBAL TELEGRAM TRUST SYSTEM</small></div></div><span className="live"><i/> {stats?'NETWORK LIVE':'CONNECTING'}</span></header>
    <section className="hero"><div className="eyebrow">VIOLET PULSE · NETWORK CONSOLE</div><h1>Безопасность начинается<br/>с общей сети.</h1><p>Централизованные предупреждения для независимых Telegram-сообществ.</p><div className="hero-foot"><span><LockKeyhole size={14}/> Централизованная модерация</span><span>ROLE: {role.replaceAll('_',' ').toUpperCase()}</span></div></section>
    {error&&<div className="error">{error}</div>}
    <section className="stats"><article><Users/><small>Сообщества</small><b>{stats?.connected_communities??'—'}</b></article><article><ShieldCheck/><small>Одобрено</small><b>{stats?.approved_incidents??'—'}</b></article><article><AlertTriangle/><small>На проверке</small><b>{stats?.pending_reviews??'—'}</b></article><article><Activity/><small>В очереди</small><b>{stats?.queued_alerts??'—'}</b></article></section>
    <section className="panel"><div className="panel-title"><div><h2><Fingerprint/> Проверка Telegram ID</h2><p>Поиск среди одобренных и оспариваемых записей сети.</p></div></div><div className="lookup"><input inputMode="numeric" placeholder="Введите Telegram ID" value={id} onChange={e=>setId(e.target.value.replace(/\D/g,''))}/><button disabled={!initData||!/^\d{4,15}$/.test(id)} onClick={lookup}><Search size={16}/> Проверить</button></div>{result&&<div className="result"><b>Найдено записей: {result.matches.length}</b>{result.matches.map((x:any)=><div className="match" key={x.reference}><span>{x.reference} · {x.category} · {x.status}</span><p>{x.summary||'Нет публичного описания.'}</p></div>)}<small>{result.notice}</small></div>}</section>
    {['network_moderator','senior_moderator','super_admin'].includes(role)&&<section className="panel"><div className="panel-title"><div><h2><Network/> Очередь модерации</h2><p>Доступна только сетевым модераторам.</p></div></div>{incidents.length?incidents.map(x=><div className="incident" key={x.reference}><div><b>{x.reference} · ID {x.telegram_id}</b><small>{x.category} · {x.status}</small></div><span>{new Date(x.created_at).toLocaleDateString('ru-RU')}</span></div>):<p className="empty">Новых заявок пока нет.</p>}</section>}
    <footer>© 2026 BLACKLIST NETWORK · Telegram ID идентифицирует аккаунт, а не личность человека. Отсутствие совпадений не гарантирует безопасность.</footer>
  </main>
}
