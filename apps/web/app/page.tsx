'use client';

import { FormEvent, useCallback, useEffect, useState } from 'react';
import { ShieldCheck, Search, Users, Activity, AlertTriangle, Fingerprint, Network, LockKeyhole, FileText, Upload, Clock3, CheckCircle2, XCircle, RefreshCw, ChevronRight, Paperclip, Gavel, Send, Building2 } from 'lucide-react';

declare global {
  interface Window { Telegram?: { WebApp?: { initData: string; ready(): void; expand(): void } } }
}
const API = process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : '');
const API_CONFIGURED = Boolean(process.env.NEXT_PUBLIC_API_URL) || process.env.NODE_ENV === 'development';
const MOD_ROLES = ['network_moderator','senior_moderator','super_admin'];
const DEFAULT_CATEGORIES = [
  {code:'impersonation',label:'Имитация личности / проекта',description:'Выдача себя за другого человека или проект.',is_active:true,requires_evidence:true,sort_order:10},
  {code:'payment_fraud',label:'Мошенничество с оплатой',description:'Обман при переводах и оплате.',is_active:true,requires_evidence:true,sort_order:20},
  {code:'phishing',label:'Фишинг',description:'Кража аккаунтов и данных.',is_active:true,requires_evidence:true,sort_order:30},
  {code:'fake_escrow',label:'Поддельный гарант',description:'Ложные гарантийные услуги.',is_active:true,requires_evidence:true,sort_order:40},
  {code:'malicious_service',label:'Вредоносный сервис',description:'Вредоносные или обманные сервисы.',is_active:true,requires_evidence:true,sort_order:50},
  {code:'other',label:'Другое',description:'Иные подтверждённые нарушения.',is_active:true,requires_evidence:true,sort_order:100}
];
type Category = {code:string;label:string;description:string;is_active:boolean;requires_evidence:boolean;sort_order:number};
type Community = {id:string;chat_id:number;title:string;username?:string|null;network_enabled:boolean;alerts_enabled:boolean;observations_enabled:boolean};
type RoleAssignment = {telegram_id:number;role:string;granted_by:number;created_at:string};
type AuditRow = {actor:number|null;action:string;object_type:string;object_id:string;created_at:string};
type Incident = {reference:string;telegram_id:number;category:string;status:string;description:string;public_summary?:string|null;evidence_count?:number;created_at:string};
type Evidence = {id:string;media_type:string;sha256:string;created_at?:string};
type ReviewHistory = {moderator_telegram_id:number;previous_status:string;new_status:string;reason:string;created_at:string};
type DeliveryHistory = {id:string;community_title:string;community_username?:string|null;event_type:string;state:string;attempts:number;last_error?:string|null;telegram_message_id?:number|null;created_at:string;delivered_at?:string|null};
type Detail = Incident & {evidence:Evidence[];review_history:ReviewHistory[];delivery_history:DeliveryHistory[];delivery_history_total:number};
type Stats = {connected_communities:number;approved_incidents:number;pending_reviews:number;queued_alerts:number};

export default function Home() {
  const [initData,setInitData]=useState('');
  const [role,setRole]=useState('guest');
  const [stats,setStats]=useState<Stats|null>(null);
  const [communities,setCommunities]=useState<Community[]>([]);
  const [mine,setMine]=useState<Incident[]>([]);
  const [incidents,setIncidents]=useState<Incident[]>([]);
  const [incidentsHasMore,setIncidentsHasMore]=useState(false);
  const [loadingMoreIncidents,setLoadingMoreIncidents]=useState(false);
  const [incidentStatusFilter,setIncidentStatusFilter]=useState('actionable');
  const [incidentSearch,setIncidentSearch]=useState('');
  const [selected,setSelected]=useState<Detail|null>(null);
  const [id,setId]=useState('');
  const [result,setResult]=useState<any>(null);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [busy,setBusy]=useState(false);
  const [communityId,setCommunityId]=useState('');
  const [targetId,setTargetId]=useState('');
  const [category,setCategory]=useState('payment_fraud');
  const [categories,setCategories]=useState<Category[]>(DEFAULT_CATEGORIES);
  const [newCategoryCode,setNewCategoryCode]=useState('');
  const [newCategoryLabel,setNewCategoryLabel]=useState('');
  const [newCategoryDescription,setNewCategoryDescription]=useState('');
  const [newCategoryRequiresEvidence,setNewCategoryRequiresEvidence]=useState(true);
  const [description,setDescription]=useState('');
  const [evidence,setEvidence]=useState<File|null>(null);
  const [reviewReason,setReviewReason]=useState('');
  const [publicSummary,setPublicSummary]=useState('');
  const [appealReasons,setAppealReasons]=useState<Record<string,string>>({});
  const [appealEvidence,setAppealEvidence]=useState<Record<string,File|null>>({});
  const [showSubmit,setShowSubmit]=useState(false);
  const [roleAssignments,setRoleAssignments]=useState<RoleAssignment[]>([]);
  const [auditRows,setAuditRows]=useState<AuditRow[]>([]);
  const [roleTelegramId,setRoleTelegramId]=useState('');
  const [roleValue,setRoleValue]=useState('network_moderator');
  const [privacyRequests,setPrivacyRequests]=useState<any[]>([]);
  const [privacyPending,setPrivacyPending]=useState<any[]>([]);
  const [privacyReviewNotes,setPrivacyReviewNotes]=useState<Record<string,string>>({});
  const [privacyReason,setPrivacyReason]=useState('');
  const [pendingCommunities,setPendingCommunities]=useState<any[]>([]);
  const [moderationTab,setModerationTab]=useState<'complaints'|'appeals'>('complaints');

  const headers=useCallback((extra:Record<string,string>={})=>({'X-Telegram-Init-Data':initData,...extra}),[initData]);
  const loadData=useCallback(async()=>{
    if(!initData)return;
    if(!API_CONFIGURED){setError('API сервиса ещё не подключён. Панель будет доступна после настройки серверной части.');return;}
    const h=headers();
    const [meRes,statsRes,communityRes,mineRes,categoryRes]=await Promise.all([
      fetch(API+'/api/v1/me',{headers:h}),fetch(API+'/api/v1/overview',{headers:h}),
      fetch(API+'/api/v1/my-communities',{headers:h}),fetch(API+'/api/v1/my-submissions',{headers:h}),fetch(API+'/api/v1/categories',{headers:h})
    ]);
    if(!meRes.ok||!statsRes.ok)throw new Error('Не удалось подключиться к API');
    const me=await meRes.json();setRole(me.role);setStats(await statsRes.json());
    if(communityRes.ok){const c=await communityRes.json();setCommunities(c);if(c.length&&!communityId){const active=c.find((x:Community)=>x.network_enabled);if(active)setCommunityId(String(active.chat_id))}}
    if(mineRes.ok)setMine(await mineRes.json());
    if(categoryRes.ok){const rows:Category[]=await categoryRes.json();if(rows.length){setCategories(rows);if(!rows.some(x=>x.code===category&&x.is_active))setCategory(rows[0].code)}}
    const privacyRes=await fetch(API+'/api/v1/privacy/requests',{headers:h});
    if(privacyRes.ok)setPrivacyRequests(await privacyRes.json());
    if(me.role==='super_admin'){
      const [rolesRes,auditRes,communityQueueRes]=await Promise.all([
        fetch(API+'/api/v1/network/roles',{headers:h}),fetch(API+'/api/v1/audit?limit=30',{headers:h}),
        fetch(API+'/api/v1/network/communities/pending',{headers:h})
      ]);
      if(rolesRes.ok)setRoleAssignments(await rolesRes.json());
      if(auditRes.ok)setAuditRows(await auditRes.json());
      if(communityQueueRes.ok)setPendingCommunities(await communityQueueRes.json());
    } else {setRoleAssignments([]);setAuditRows([]);setPendingCommunities([])}
    if(MOD_ROLES.includes(me.role)){
      const privacyQueue=await fetch(API+'/api/v1/privacy/requests/pending',{headers:h});
      if(privacyQueue.ok)setPrivacyPending(await privacyQueue.json());
      const r=await fetch(API+'/api/v1/incidents?limit=100&offset=0',{headers:h});
      if(r.ok){const rows=await r.json();setIncidents(rows);setIncidentsHasMore(rows.length===100)}
    } else {setIncidents([]);setSelected(null);setPrivacyPending([])}
  },[initData,headers,communityId]);

  useEffect(()=>{
    const app=window.Telegram?.WebApp;
    if(app?.initData){app.ready();app.expand();setInitData(app.initData)}
    else setError('Откройте приложение через Telegram для авторизации.');
  },[]);
  useEffect(()=>{loadData().catch(e=>setError(e.message||'Ошибка загрузки'))},[loadData]);

  async function loadMoreIncidents(){
    if(!initData||loadingMoreIncidents||!incidentsHasMore)return;
    setLoadingMoreIncidents(true);setError('');
    try{
      const r=await fetch(API+'/api/v1/incidents?limit=100&offset='+incidents.length,{headers:headers()});
      if(!r.ok)throw new Error('Не удалось загрузить следующую страницу очереди');
      const rows:Incident[]=await r.json();
      setIncidents(current=>{const known=new Set(current.map(item=>item.reference));return [...current,...rows.filter(item=>!known.has(item.reference))]});
      setIncidentsHasMore(rows.length===100);
    }catch(e){setError(e instanceof Error?e.message:'Ошибка загрузки очереди')}
    finally{setLoadingMoreIncidents(false)}
  }

  const statusLabel=(value:string)=>({pending:'Ожидает проверки',under_review:'На доработке',disputed:'Оспаривается',approved:'Одобрено',rejected:'Отклонено',revoked:'Отозвано'}[value]||value);
  const categoryLabel=(value:string)=>categories.find(x=>x.code===value)?.label||value;
  const statusPriority=(value:string)=>({disputed:0,pending:1,under_review:2,approved:3,rejected:4,revoked:5}[value]??6);
  const selectedCategory=categories.find(item=>item.code===category);
  const filteredIncidents=incidents.filter(item=>{
    const tabMatch=moderationTab==='appeals'?item.status==='disputed':item.status!=='disputed';
    const statusMatch=tabMatch&&(incidentStatusFilter==='all'||
      (incidentStatusFilter==='actionable'?['pending','under_review'].includes(item.status):item.status===incidentStatusFilter));
    const query=incidentSearch.trim().toLowerCase();
    const searchMatch=!query||[item.reference,String(item.telegram_id),item.category,categoryLabel(item.category),item.description].some(value=>value.toLowerCase().includes(query));
    return statusMatch&&searchMatch;
  }).sort((a,b)=>statusPriority(a.status)-statusPriority(b.status)||
    new Date(b.created_at).getTime()-new Date(a.created_at).getTime());

  async function createCategory(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/categories',{method:'POST',body:JSON.stringify({code:newCategoryCode.trim().toLowerCase(),label:newCategoryLabel.trim(),description:newCategoryDescription.trim(),requires_evidence:newCategoryRequiresEvidence,sort_order:100})});
      setNewCategoryCode('');setNewCategoryLabel('');setNewCategoryDescription('');setNotice('Категория добавлена.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось добавить категорию')}
    finally{setBusy(false)}
  }
  async function editCategory(item:Category){
    const label=window.prompt('Название категории',item.label);if(label===null||label.trim().length<2)return;
    const description=window.prompt('Описание категории',item.description||'');if(description===null)return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/categories/'+item.code,{method:'PATCH',body:JSON.stringify({label:label.trim(),description:description.trim()})});setNotice('Категория обновлена.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось изменить категорию')}
    finally{setBusy(false)}
  }
  async function toggleCategory(item:Category){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/categories/'+item.code,{method:'PATCH',body:JSON.stringify({is_active:!item.is_active})});setNotice(item.is_active?'Категория архивирована.':'Категория восстановлена.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось изменить категорию')}
    finally{setBusy(false)}
  }

  async function request(url:string,options:RequestInit={}){
    if(!API_CONFIGURED)throw new Error('API сервиса ещё не подключён. Операции станут доступны после настройки серверной части.');
    const r=await fetch(API+url,{...options,headers:{...headers(options.headers as Record<string,string>||{}),...(options.body instanceof FormData?{}:{'Content-Type':'application/json'})}});
    const data=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(data.detail||'Запрос не выполнен');
    return data;
  }
  async function approveCommunity(c:any,decision:'approve'|'reject'){
    const verb=decision==='approve'?'подключить к централизованной сети':'отклонить заявку на подключение';
    if(!window.confirm('Подтвердить: '+verb+' группу «'+c.title+'»?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/communities/'+c.id+'/'+decision,{method:'POST'});
      setNotice(decision==='approve'?'Группа подключена к BLACKLIST NETWORK.':'Заявка группы отклонена.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось обработать заявку группы')}
    finally{setBusy(false)}
  }

  async function grantRole(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/roles',{method:'POST',body:JSON.stringify({telegram_id:Number(roleTelegramId),role:roleValue})});
      setRoleTelegramId('');setNotice('Роль назначена. Пользователь получит новые права при следующем запросе к API.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось назначить роль')}
    finally{setBusy(false)}
  }
  async function revokeRole(telegramId:number){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/roles/'+telegramId,{method:'DELETE'});setNotice('Роль снята.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось снять роль')}
    finally{setBusy(false)}
  }
  async function updateCommunity(c:Community,key:'network_enabled'|'alerts_enabled'|'observations_enabled',value:boolean){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/settings',{method:'POST',body:JSON.stringify({[key]:value})});
      setNotice('Настройки сообщества обновлены.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось обновить настройки')}
    finally{setBusy(false)}
  }
  async function disconnectCommunity(c:Community){
    if(!window.confirm('Отключить '+c.title+' от BLACKLIST NETWORK?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/disconnect',{method:'POST'});setNotice('Сообщество отключено от сети.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось отключить сообщество')}
    finally{setBusy(false)}
  }

  async function lookup(){
    setError('');setNotice('');setResult(null);
    try{setResult(await request('/api/v1/lookup?identifier='+encodeURIComponent(id.trim().replace(/^@/,''))))}catch(e){setError(e instanceof Error?e.message:'Ошибка проверки')}
  }
  async function submitIncident(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{
      const created=await request('/api/v1/submissions',{method:'POST',body:JSON.stringify({
        telegram_id:/^\d+$/.test(targetId)?Number(targetId):null,target_username:/^\d+$/.test(targetId)?null:targetId.replace(/^@/,''),category,description,acknowledgement:true,community_chat_id:Number(communityId)
      })});
      let evidenceMessage='';
      if(evidence){
        const data=new FormData();data.append('file',evidence);
        try{await request('/api/v1/evidence/'+created.reference,{method:'POST',body:data});evidenceMessage=' Доказательство загружено.'}
        catch(err){evidenceMessage=' Заявка создана, но файл не загрузился: '+(err instanceof Error?err.message:'ошибка')+'. Его можно добавить позже.'}
      }
      setNotice('Заявка '+created.reference+' отправлена на центральную проверку.'+evidenceMessage);
      setTargetId('');setDescription('');setEvidence(null);setShowSubmit(false);await loadData();
    }catch(err){setError(err instanceof Error?err.message:'Не удалось отправить заявку')}
    finally{setBusy(false)}
  }
  async function uploadEvidence(reference:string,file:File){
    setBusy(true);setError('');setNotice('');
    try{const data=new FormData();data.append('file',file);await request('/api/v1/evidence/'+reference,{method:'POST',body:data});setNotice('Доказательство добавлено к '+reference);await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось загрузить файл')}
    finally{setBusy(false)}
  }
  async function openIncident(reference:string){
    setError('');
    try{const data=await request('/api/v1/incidents/'+reference+'/details');setSelected(data);setReviewReason('');setPublicSummary(data.public_summary||'')}
    catch(e){setError(e instanceof Error?e.message:'Не удалось открыть заявку')}
  }
  async function review(decision:'approved'|'rejected'|'under_review'){
    if(!selected)return;
    const action=decision==='approved'?'Одобрить инцидент и разрешить сетевые уведомления?':decision==='rejected'?'Отклонить инцидент?':'Отправить инцидент на доработку?';
    const impact=decision==='approved'?'После одобрения система сможет уведомлять подключённые сообщества. Убедитесь, что доказательства и нейтральное описание проверены.':'Решение будет записано в журнал модерации.';
    if(!window.confirm(action+'\n\nЗаявка: '+selected.reference+'\n\n'+impact))return;
    setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/incidents/'+selected.reference+'/review',{method:'POST',body:JSON.stringify({
        decision,reason:reviewReason,public_summary:decision==='approved'?publicSummary:null
      })});
      setNotice('Решение сохранено: '+selected.reference);setSelected(null);await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось сохранить решение')}
    finally{setBusy(false)}
  }
  async function resolveDispute(decision:'upheld'|'overturned'){
    if(!selected)return;
    const action=decision==='upheld'?'Оставить ранее одобренную запись в силе?':'Отозвать запись после рассмотрения оспаривания?';
    if(!window.confirm(action+'\n\nЗаявка: '+selected.reference+'\n\nРешение и основание будут сохранены в журнале аудита.'))return;
    setBusy(true);setError('');
    try{await request('/api/v1/incidents/'+selected.reference+'/resolve-dispute?decision='+decision+'&reason='+encodeURIComponent(reviewReason),{method:'POST'});
      setNotice('Оспаривание рассмотрено.');setSelected(null);await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось рассмотреть оспаривание')}
    finally{setBusy(false)}
  }
  async function appeal(reference:string){
    const reason=appealReasons[reference]||'';const proof=appealEvidence[reference];setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/incidents/'+reference+'/appeal',{method:'POST',body:JSON.stringify({reason})});
      let message='Оспаривание '+reference+' отправлено.';
      if(proof){const data=new FormData();data.append('file',proof);await request('/api/v1/evidence/'+reference,{method:'POST',body:data});message+=' Доказательство приложено.'}
      setNotice(message);setAppealReasons(v=>({...v,[reference]:''}));setAppealEvidence(v=>({...v,[reference]:null}));await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось отправить оспаривание или доказательство')}
    finally{setBusy(false)}
  }
  async function downloadEvidence(item:Evidence){
    try{
      const r=await fetch(API+'/api/v1/evidence/'+item.id,{headers:headers()});
      if(!r.ok)throw new Error('Нет доступа к файлу');
      const blob=await r.blob();
      const url=URL.createObjectURL(blob);
      const a=document.createElement('a');
      a.href=url;
      a.download='evidence-'+item.id;
      a.style.display='none';
      document.body.appendChild(a);
      a.click();
      a.remove();
      // Keep the object URL alive long enough for the browser to start the download.
      window.setTimeout(()=>URL.revokeObjectURL(url),60_000);
    }catch(e){setError(e instanceof Error?e.message:'Ошибка загрузки файла')}
  }

  async function reviewPrivacyRequest(requestId:string,decision:'approve'|'reject'){
    const note=(privacyReviewNotes[requestId]||'').trim();
    if(note.length<10){setError('Комментарий модератора должен содержать минимум 10 символов.');return}
    setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/privacy/requests/'+requestId+'/review',{method:'POST',body:JSON.stringify({decision,note})});
      setNotice(decision==='approve'?'Запрос одобрен. Фактическое удаление выполняется отдельно по утверждённой процедуре.':'Запрос отклонён.');
      setPrivacyReviewNotes(v=>({...v,[requestId]:''}));await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось рассмотреть запрос')}
    finally{setBusy(false)}
  }
  async function exportMyData(){
    setBusy(true);setError('');setNotice('');
    try{
      const data=await request('/api/v1/privacy/export');
      const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
      const url=URL.createObjectURL(blob);const a=document.createElement('a');
      a.href=url;a.download='blacklist-network-data-export.json';a.click();URL.revokeObjectURL(url);
      setNotice('Экспорт подготовлен и скачан.');
    }catch(e){setError(e instanceof Error?e.message:'Не удалось подготовить экспорт')}
    finally{setBusy(false)}
  }
  async function requestDeletion(){
    if(!window.confirm('Отправить запрос на удаление данных? Он будет рассмотрен модератором; отправка не удаляет данные автоматически.'))return;
    setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/privacy/requests',{method:'POST',body:JSON.stringify({request_type:'deletion',reason:privacyReason.trim()||null})});
      setPrivacyReason('');setNotice('Запрос на удаление отправлен на рассмотрение.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось отправить запрос')}
    finally{setBusy(false)}
  }

  async function withdrawPrivacyRequest(requestId:string){
    if(!window.confirm('Отозвать ожидающий запрос? Данные аккаунта при этом не удаляются.'))return;
    setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/privacy/requests/'+requestId,{method:'DELETE'});
      setNotice('Запрос отозван. Данные аккаунта не удалялись.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Не удалось отозвать запрос')}
    finally{setBusy(false)}
  }

  return <main className="shell">
    <header className="top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>BLACKLIST <i>NETWORK</i></b><small>CRYPT NETWORK · SECURITY DIVISION</small></div></div><span className="live"><i/> {stats?'NETWORK LIVE':'CONNECTING'}</span></header>
    <section className="hero"><div className="eyebrow">CRYPT OF MALTERA · SECURITY DIVISION</div><h1>Тьма скрывает многое.<br/>Мы проверяем факты.</h1><p>Единая система проверки аккаунтов и предупреждений для Telegram-сообществ.</p><div className="hero-foot"><span><LockKeyhole size={14}/> Централизованная модерация</span><span>ROLE: {role.replaceAll('_',' ').toUpperCase()}</span></div></section>
    {error&&<div className="error">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <section className="stats">
      <article><Users/><small>Сообщества</small><b>{stats?.connected_communities??'—'}</b></article>
      <article><ShieldCheck/><small>Одобрено</small><b>{stats?.approved_incidents??'—'}</b></article>
      <article><AlertTriangle/><small>На проверке</small><b>{stats?.pending_reviews??'—'}</b></article>
      <article><Activity/><small>В очереди</small><b>{stats?.queued_alerts??'—'}</b></article>
    </section>

    <section className="panel"><div className="panel-title"><div><h2><Fingerprint/> Проверка аккаунта</h2><p>Поиск среди одобренных и оспариваемых записей сети.</p></div></div>
      <div className="lookup"><input placeholder="Введите Telegram ID или @username" value={id} onChange={e=>setId(e.target.value.trim())}/><button disabled={!initData||!/^(?:\d{4,15}|@?[A-Za-z][A-Za-z0-9_]{4,31})$/.test(id.trim())} onClick={lookup}><Search size={16}/> Проверить аккаунт</button></div>
      {result&&<div className="result">{result.telegram_id&&<b>Проверенный Telegram ID: {result.telegram_id}</b>}<b>Найдено записей: {result.matches.length}</b>{!result.matches.length&&<p>Подтверждённых или оспариваемых записей не найдено.</p>}{result.matches.map((x:any)=><div className="match" key={x.reference}><span>{x.reference} · {x.category} · {x.status}</span><p>{x.summary||'Нет публичного описания.'}</p></div>)}<small>{result.notice}</small></div>}
    </section>

    <section className="panel"><div className="panel-title"><div><h2><Building2/> Мои сообщества</h2><p>Управление подключением, наблюдениями и предупреждениями.</p></div><span className="count">{communities.length}</span></div>
      {communities.length?communities.map(c=><div className="community-card" key={c.id}>
        <div className="community"><div className="community-icon"><Users size={17}/></div><div><b>{c.title}</b><small>{c.username?'@'+c.username:'Telegram chat '+c.chat_id}</small></div><span className={c.network_enabled?'connected':'disconnected'}>{c.network_enabled?'ПОДКЛЮЧЕНО':'ОЖИДАЕТ ОДОБРЕНИЯ'}</span></div>
        {!c.network_enabled?<p className="community-pending-note">Заявка зарегистрирована. Сеть, поиск и уведомления включатся после одобрения владельцем BLACKLIST NETWORK.</p>:null}
        <div className="community-controls">
          {c.network_enabled?<><label><input type="checkbox" checked={c.observations_enabled} disabled={busy} onChange={e=>updateCommunity(c,'observations_enabled',e.target.checked)}/> Наблюдение аккаунтов</label>
          <label><input type="checkbox" checked={c.alerts_enabled} disabled={busy} onChange={e=>updateCommunity(c,'alerts_enabled',e.target.checked)}/> Новые предупреждения</label>
          <button className="small danger-outline" disabled={busy} onClick={()=>disconnectCommunity(c)}>Отключить от сети</button></>:<span className="form-note">Настройки станут доступны после одобрения заявки.</span>}
        </div>
      </div>):<p className="empty">Пока нет подключённых сообществ с подтверждёнными правами администратора. Добавьте бота в группу и выдайте ему права администратора.</p>}
    </section>

    <section className="panel"><div className="panel-title"><div><h2><FileText/> Мои заявки</h2><p>История обращений и возможность оспорить запись.</p></div><button className="secondary" onClick={()=>setShowSubmit(v=>!v)}><Send size={15}/>{showSubmit?'Закрыть':'Новая заявка'}</button></div>
      {showSubmit&&<form className="form-grid" onSubmit={submitIncident}>
        <label>Сообщество<select value={communityId} onChange={e=>setCommunityId(e.target.value)} required><option value="">Выберите группу</option>{communities.filter(c=>c.network_enabled).map(c=><option key={c.id} value={c.chat_id}>{c.title}</option>)}</select></label>
        <label>Telegram ID или @username<input value={targetId} onChange={e=>setTargetId(e.target.value.trim().replace(/^@/,'@'))} minLength={4} maxLength={64} required placeholder="123456789 или @username"/></label>
        <label>Категория<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.filter(x=>x.is_active).map(x=><option key={x.code} value={x.code}>{x.label}</option>)}</select></label>
        <label className="wide">Описание инцидента<textarea value={description} onChange={e=>setDescription(e.target.value)} minLength={30} maxLength={3000} required placeholder="Опишите проверяемые факты, контекст и обстоятельства (от 30 символов)."/></label>
        <label className="wide upload"> <Paperclip size={16}/> Доказательство (JPEG, PNG или PDF, до 12 МБ)<input type="file" accept="image/jpeg,image/png,image/pdf,application/pdf" onChange={e=>setEvidence(e.target.files?.[0]||null)}/></label>
        <p className="form-note wide">{selectedCategory?.requires_evidence?'Для этой категории необходимо приложить доказательство. ':''}Заявка не создаёт публичного обвинения. До решения сетевого модератора уведомления в группы не отправляются. Telegram ID идентифицирует аккаунт, а не личность человека.</p>
        <button className="wide submit" disabled={busy||!communities.length||!/^(?:\d{4,15}|@?[A-Za-z][A-Za-z0-9_]{4,31})$/.test(targetId.trim())||description.trim().length<30||(selectedCategory?.requires_evidence&&!evidence)}>{busy?'Отправка…':'Отправить на проверку'}</button>
      </form>}
      {mine.length?mine.map(x=><div className="my-report" key={x.reference}><div className="report-head"><div><b>{x.reference} · ID {x.telegram_id}</b><small>{categoryLabel(x.category)} · {new Date(x.created_at).toLocaleDateString('ru-RU')}</small></div><span className={'status status-'+x.status}>{statusLabel(x.status)}</span></div><p>{x.description}</p><div className="report-actions"><span><Paperclip size={13}/> {x.evidence_count||0} файлов</span>{(x.evidence_count||0)<5&&(['pending','under_review'].includes(x.status)||(MOD_ROLES.includes(role)&&x.status==='disputed'))&&<label className="attach-more">Добавить доказательство<input type="file" accept="image/jpeg,image/png,application/pdf" onChange={e=>{const file=e.target.files?.[0];if(file)uploadEvidence(x.reference,file);e.currentTarget.value=''}}/></label>}{['approved','pending','under_review','rejected'].includes(x.status)&&<input aria-label="Причина оспаривания" placeholder="Причина оспаривания (от 20 символов)" value={appealReasons[x.reference]||''} onChange={e=>setAppealReasons(v=>({...v,[x.reference]:e.target.value}))} />}{['approved','pending','under_review','rejected'].includes(x.status)&&<label className="attach-more">Доказательство апелляции<input type="file" accept="image/jpeg,image/png,application/pdf" onChange={e=>setAppealEvidence(v=>({...v,[x.reference]:e.target.files?.[0]||null}))}/></label>}{['approved','pending','under_review','rejected'].includes(x.status)&&<button className="small secondary" disabled={busy||(appealReasons[x.reference]||'').trim().length<20} onClick={()=>appeal(x.reference)}>Оспорить</button>}</div></div>):<p className="empty">Вы ещё не отправляли заявки.</p>}
    </section>

    <section className="panel">
      <div className="panel-title"><div><h2><LockKeyhole/> Приватность и данные</h2><p>Экспорт данных аккаунта и управление запросами на удаление.</p></div></div>
      <div className="privacy-actions">
        <button className="secondary" disabled={busy||!initData} onClick={exportMyData}><FileText size={15}/> Скачать мои данные</button>
      </div>
      <label className="privacy-request-label">Причина запроса на удаление (необязательно)
        <textarea value={privacyReason} onChange={e=>setPrivacyReason(e.target.value)} maxLength={1500} placeholder="Укажите, какие данные или обстоятельства относятся к запросу."/>
      </label>
      <button className="danger-outline privacy-delete" disabled={busy||!initData} onClick={requestDeletion}>Отправить запрос на удаление</button>
      <p className="form-note">Запрос рассматривается уполномоченным модератором. Одобрение не означает автоматического удаления записей, необходимых для аудита, рассмотрения споров и отправки исправлений.</p>
      {privacyRequests.length?privacyRequests.map(x=><div className="privacy-row" key={x.id}><div><b>Запрос на удаление</b><small>{new Date(x.created_at).toLocaleString('ru-RU')}</small>{x.review_note&&<small>Комментарий: {x.review_note}</small>}</div><div className="privacy-row-actions"><span className={'status status-'+x.status}>{x.status}</span>{x.status==='pending'&&<button className="small secondary" disabled={busy} onClick={()=>withdrawPrivacyRequest(x.id)}>Отозвать</button>}</div></div>):<p className="empty">Запросов на удаление пока нет.</p>}
    </section>

    {role==='super_admin'&&<section className="panel">
      <div className="panel-title"><div><h2><FileText/> Категории инцидентов</h2><p>Главный администратор управляет справочником категорий.</p></div><span className="count">{categories.length}</span></div>
      <form className="form-grid" onSubmit={createCategory}>
        <label>Код категории<input value={newCategoryCode} onChange={e=>setNewCategoryCode(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g,''))} minLength={2} maxLength={64} required placeholder="например, crypto_scam"/></label>
        <label>Название<input value={newCategoryLabel} onChange={e=>setNewCategoryLabel(e.target.value)} minLength={2} maxLength={120} required placeholder="Название категории"/></label>
        <label className="wide">Описание<textarea value={newCategoryDescription} onChange={e=>setNewCategoryDescription(e.target.value)} maxLength={1000} placeholder="Что относится к этой категории?"/></label>
        <label className="wide"><span><input type="checkbox" checked={newCategoryRequiresEvidence} onChange={e=>setNewCategoryRequiresEvidence(e.target.checked)}/> Требовать доказательства</span></label>
        <button className="wide submit" disabled={busy||newCategoryCode.length<2||newCategoryLabel.trim().length<2}>Добавить категорию</button>
      </form>
      {categories.map(item=><div className="privacy-row" key={item.code}><div><b>{item.label}</b><small>{item.code} · {item.description||'Без описания'} · {item.requires_evidence?'Нужны доказательства':'Доказательства необязательны'}</small></div><div className="privacy-row-actions"><span className={'status '+(item.is_active?'status-approved':'status-revoked')}>{item.is_active?'Активна':'В архиве'}</span><button className="small secondary" disabled={busy} onClick={()=>editCategory(item)}>Изменить</button><button className="small secondary" disabled={busy} onClick={()=>toggleCategory(item)}>{item.is_active?'Архивировать':'Восстановить'}</button></div></div>)}
    </section>}
    {MOD_ROLES.includes(role)&&<section className="panel">
      <div className="panel-title"><div><h2><LockKeyhole/> Очередь запросов на удаление</h2><p>Рассмотрение обращений по приватности. Одобрение не стирает данные автоматически.</p></div><span className="count">{privacyPending.length}</span></div>
      {privacyPending.length?privacyPending.map(x=><div className="privacy-review" key={x.id}>
        <div><b>Telegram ID {x.telegram_id}</b><small>{new Date(x.created_at).toLocaleString('ru-RU')}</small>{x.reason&&<p>{x.reason}</p>}</div>
        <textarea value={privacyReviewNotes[x.id]||''} onChange={e=>setPrivacyReviewNotes(v=>({...v,[x.id]:e.target.value}))} maxLength={1500} placeholder="Обоснование решения (минимум 10 символов)"/>
        <div className="decision-actions"><button className="approve" disabled={busy||(privacyReviewNotes[x.id]||'').trim().length<10} onClick={()=>reviewPrivacyRequest(x.id,'approve')}>Одобрить запрос</button><button className="reject" disabled={busy||(privacyReviewNotes[x.id]||'').trim().length<10} onClick={()=>reviewPrivacyRequest(x.id,'reject')}>Отклонить</button></div>
      </div>):<p className="empty">Нет запросов, ожидающих рассмотрения.</p>}
    </section>}
    {role==='super_admin'&&<section className="panel approval-panel"><div className="panel-title"><div><h2><Building2/> Заявки групп на подключение</h2><p>Новые сообщества не участвуют в поиске и рассылке до твоего одобрения.</p></div><span className="count">{pendingCommunities.length}</span></div>
      {pendingCommunities.length?pendingCommunities.map(c=><div className="community-approval" key={c.id}><div><b>{c.title}</b><small>{c.username?'@'+c.username+' · ':''}ID {c.chat_id}</small><small>Администраторы: {(c.admin_ids||[]).join(', ')||'ожидается синхронизация'}</small></div><div className="decision-actions"><button className="approve" disabled={busy} onClick={()=>approveCommunity(c,'approve')}>Одобрить</button><button className="reject" disabled={busy} onClick={()=>approveCommunity(c,'reject')}>Отклонить</button></div></div>):<p className="empty">Новых заявок на подключение нет.</p>}
    </section>}
    {MOD_ROLES.includes(role)&&<section className="panel"><div className="panel-title"><div><h2><Gavel/> Центр модерации</h2><p>Две независимые очереди: первичные жалобы и апелляции.</p></div><button className="secondary" onClick={()=>loadData()}><RefreshCw size={14}/> Обновить</button></div>
      <div className="moderation-tabs"><button className={moderationTab==='complaints'?'active':''} onClick={()=>{setModerationTab('complaints');setSelected(null);setIncidentStatusFilter('actionable')}}>Жалобы <span>{incidents.filter(x=>x.status!=='disputed'&&['pending','under_review'].includes(x.status)).length}</span></button><button className={moderationTab==='appeals'?'active':''} onClick={()=>{setModerationTab('appeals');setSelected(null);setIncidentStatusFilter('disputed')}}>Апелляции <span>{incidents.filter(x=>x.status==='disputed').length}</span></button></div>
      <div className="moderation-filters"><input aria-label="Поиск заявок" value={incidentSearch} onChange={e=>setIncidentSearch(e.target.value)} placeholder="Поиск по номеру, Telegram ID, категории или описанию"/><select aria-label="Фильтр по статусу" value={incidentStatusFilter} onChange={e=>setIncidentStatusFilter(e.target.value)}><option value="actionable">Требуют действий</option><option value="all">Все статусы</option><option value="pending">Ожидают проверки</option><option value="under_review">На доработке</option><option value="disputed">Оспариваются</option><option value="approved">Одобрены</option><option value="rejected">Отклонены</option><option value="revoked">Отозваны</option></select><span>{filteredIncidents.length} из {incidents.length} загружено{incidentsHasMore?' · есть ещё':''}</span></div>
      <div className="moderation-layout"><div className="queue">{filteredIncidents.map(x=><button key={x.reference} className={'queue-item '+(selected?.reference===x.reference?'active':'')} onClick={()=>openIncident(x.reference)}><span className="queue-top"><b>{x.reference}</b><span className={'status status-'+x.status}>{x.status}</span></span><small>Telegram ID: {x.telegram_id}</small><small>{x.category} · {new Date(x.created_at).toLocaleDateString('ru-RU')}</small><ChevronRight size={15}/></button>)}{!filteredIncidents.length&&<p className="empty">{incidents.length?'Нет заявок по выбранным фильтрам.':'Очередь пуста.'}</p>}{incidentsHasMore&&<button className="queue-more" disabled={loadingMoreIncidents} onClick={loadMoreIncidents}>{loadingMoreIncidents?'Загрузка…':'Загрузить ещё 100'}</button>}</div>
      {selected?<div className="detail"><div className="detail-head"><div><span className="eyebrow">INCIDENT REVIEW</span><h3>{selected.reference}</h3></div><span className={'status status-'+selected.status}>{statusLabel(selected.status)}</span></div>
        <div className="detail-facts"><span>Telegram ID <b>{selected.telegram_id}</b></span><span>Категория <b>{categoryLabel(selected.category)}</b></span></div>
        <h4>Описание заявителя</h4><p className="description">{selected.description}</p>
        <h4>История рассмотрения ({selected.review_history?.length||0})</h4>
        {selected.review_history?.length?selected.review_history.map((entry,index)=><div className="review-history-item" key={entry.created_at+'-'+index}><div><b>{statusLabel(entry.previous_status)} → {statusLabel(entry.new_status)}</b><small>{new Date(entry.created_at).toLocaleString('ru-RU')} · модератор {entry.moderator_telegram_id}</small></div><p>{entry.reason}</p></div>):<p className="empty">Ранее решений по этой заявке не было.</p>}
        <h4>Доставка уведомлений ({selected.delivery_history?.length||0}{selected.delivery_history_total>100?'/'+selected.delivery_history_total:''})</h4>
        {selected.delivery_history?.length?selected.delivery_history.map(item=><div className="delivery-history-item" key={item.id}>
          <div className="delivery-history-top"><b>{item.community_title}{item.community_username?' · @'+item.community_username:''}</b><span className={'delivery-state delivery-'+item.state}>{({queued:'В очереди',processing:'Отправляется',delivered:'Доставлено',failed:'Ошибка',cancelled:'Отменено'} as Record<string,string>)[item.state]||item.state}</span></div>
          <small>{({approved:'Первичное уведомление',disputed:'Уведомление об оспаривании',revoked:'Уведомление об отзыве',upheld:'Подтверждение решения',approved_join:'Уведомление при вступлении'} as Record<string,string>)[item.event_type.split('_').slice(0,item.event_type.startsWith('approved_join')?2:1).join('_')]||item.event_type} · создано {new Date(item.created_at).toLocaleString('ru-RU')}</small>
          <div className="delivery-meta"><span>Попыток: {item.attempts}</span>{item.delivered_at?<span>Доставлено: {new Date(item.delivered_at).toLocaleString('ru-RU')}</span>:null}{item.telegram_message_id?<span>Сообщение: {item.telegram_message_id}</span>:null}</div>
          {item.last_error?<p className="delivery-error">Последняя ошибка: {item.last_error}</p>:null}
        </div>):<p className="empty">Уведомления по этой заявке ещё не создавались.</p>}
        {selected.delivery_history_total>selected.delivery_history.length?<p className="empty">Показаны последние 100 событий доставки.</p>:null}
        <h4>Доказательства ({selected.evidence.length})</h4>
        {selected.evidence.length?selected.evidence.map(ev=><button className="evidence-file" key={ev.id} onClick={()=>downloadEvidence(ev)}><Paperclip size={15}/>{ev.media_type}<small>{ev.sha256.slice(0,12)}…</small><span>Скачать</span></button>):<p className="empty">Файлы ещё не приложены. Одобрение невозможно без доказательства.</p>}
        <label className="review-label">Нейтральное краткое описание для уведомления<textarea value={publicSummary} onChange={e=>setPublicSummary(e.target.value)} maxLength={300} minLength={20} placeholder="Только проверяемые факты, без оскорблений и выводов о личности."/></label>
        <label className="review-label">Основание решения<textarea value={reviewReason} onChange={e=>setReviewReason(e.target.value)} minLength={10} maxLength={1500} placeholder="Укажите, что именно проверено и почему принято решение."/></label>
        {selected.status==='disputed'?<div className="decision-actions"><button className="approve" disabled={busy||reviewReason.trim().length<10} onClick={()=>resolveDispute('upheld')}><CheckCircle2 size={15}/> Оставить в силе</button><button className="reject" disabled={busy||reviewReason.trim().length<10} onClick={()=>resolveDispute('overturned')}><XCircle size={15}/> Отозвать запись</button></div>:<div className="decision-actions"><button className="approve" disabled={busy||reviewReason.trim().length<10||selected.evidence.length===0||publicSummary.trim().length<20} onClick={()=>review('approved')}><CheckCircle2 size={15}/> Одобрить</button><button className="secondary" disabled={busy||reviewReason.trim().length<10} onClick={()=>review('under_review')}><Clock3 size={15}/> На доработку</button><button className="reject" disabled={busy||reviewReason.trim().length<10} onClick={()=>review('rejected')}><XCircle size={15}/> Отклонить</button></div>}
        <small className="privacy-note"><LockKeyhole size={13}/> Материалы доступны только сетевым модераторам. Решение и доступ к доказательствам журналируются.</small>
      </div>:<div className="detail-placeholder"><Gavel size={28}/><b>Выберите заявку</b><span>Откройте запись слева, чтобы изучить материалы и принять решение.</span></div>}</div>
    </section>}
    {role==='super_admin'&&<section className="panel">
      <div className="panel-title"><div><h2><ShieldCheck/> Управление сетевыми ролями</h2><p>Назначение модераторов и контроль административных действий.</p></div><span className="count">{roleAssignments.length}</span></div>
      <form className="role-form" onSubmit={grantRole}>
        <label>Telegram ID<input inputMode="numeric" maxLength={15} value={roleTelegramId} onChange={e=>setRoleTelegramId(e.target.value.replace(/\D/g,''))} placeholder="ID пользователя" required/></label>
        <label>Роль<select value={roleValue} onChange={e=>setRoleValue(e.target.value)}><option value="network_moderator">Сетевой модератор</option><option value="senior_moderator">Старший модератор</option></select></label>
        <button disabled={busy||!/^\d{4,15}$/.test(roleTelegramId)}>Назначить роль</button>
      </form>
      {roleAssignments.length?roleAssignments.map(x=><div className="role-row" key={x.telegram_id}><div><b>{x.telegram_id}</b><small>{x.role.replaceAll('_',' ')} · назначил {x.granted_by}</small></div><button className="small danger-outline" disabled={busy} onClick={()=>revokeRole(x.telegram_id)}>Снять роль</button></div>):<p className="empty">Пока нет ролей, назначенных из панели.</p>}
      <div className="audit-head"><h3>Журнал последних действий</h3><span>30 событий</span></div>
      {auditRows.map((x,i)=><div className="audit-row" key={x.action+'-'+x.object_id+'-'+i}><div><b>{x.action}</b><small>{x.object_type} · {x.object_id} · исполнитель {x.actor??'system'}</small></div><time>{new Date(x.created_at).toLocaleString('ru-RU')}</time></div>)}
    </section>}
    <footer>© 2026 BLACKLIST NETWORK · Telegram ID идентифицирует аккаунт, а не личность человека. Отсутствие совпадений не гарантирует безопасность.</footer>
  </main>
}
