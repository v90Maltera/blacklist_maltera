'use client';

import { FormEvent, useCallback, useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';
import { ShieldCheck, Search, Users, Activity, AlertTriangle, Fingerprint, Network, LockKeyhole, FileText, Upload, Clock3, CheckCircle2, XCircle, RefreshCw, ChevronRight, Paperclip, Gavel, Send, Building2 } from 'lucide-react';

declare global {
  interface Window { Telegram?: { WebApp?: { initData: string; ready(): void; expand(): void } } }
}
const API = process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : '');
const API_CONFIGURED = Boolean(process.env.NEXT_PUBLIC_API_URL) || process.env.NODE_ENV === 'development';

function cryptError(message:string):string {
  const exact:Record<string,string>={
    "Database is not ready":"Подземные архивы временно недоступны. Попробуйте обратиться к хранителям позже.",
    "Too many requests. Please try again later.":"Печать защиты остановила слишком частые обращения. Подождите немного и попробуйте снова.",
    "Invalid Telegram ID":"Этот знак Telegram не похож на действительный ID. Проверьте цифры.",
    "Invalid Telegram username":"Имя тени указано неверно. Проверьте @username.",
    "Incident not found":"Такое дело не найдено в архиве.",
    "Community not found":"Этот зал сообщества не найден.",
    "Community not registered":"Сообщество ещё не внесено в книгу Склепа.",
    "Evidence not found":"Свидетельство не найдено в архиве.",
    "Evidence unavailable":"Свидетельство временно недоступно.",
    "Privacy request not found":"Послание не найдено в книге обращений.",
    "Only pending privacy requests can be withdrawn":"Отозвать можно только послание, которое ещё ожидает хранителей.",
    "Privacy request has already been reviewed":"Хранители уже вынесли решение по этому посланию.",
    "You cannot review your own privacy request":"Нельзя рассматривать собственное послание. Это дело должно перейти другому хранителю.",
    "Only the reported account holder can appeal this record":"Оспорить запись может только владелец указанного Telegram-аккаунта.",
    "Only confirmed incidents can be appealed":"Оспаривать можно только подтверждённую запись.",
    "Attach evidence before submitting an appeal":"Приложите свидетельство, прежде чем отправлять обращение хранителям.",
    "This incident is assigned to another moderator":"Это дело уже закреплено за другим хранителем.",
    "Evidence is required for this category before approval":"Для этой главы архива необходимо приложить свидетельство до подтверждения.",
    "Neutral public summary is required":"Для публикации необходима нейтральная сводка проверенных фактов.",
    "A deletion request is already pending":"Ваше послание об удалении уже ожидает решения хранителей.",
    "Only a super administrator can approve or change network participation for a community":"Подключать сообщества к общей сети и менять их сетевой статус может только верховный хранитель."
  };
  const clean=message.trim();
  if(exact[clean]) return exact[clean];
  if(/[А-Яа-яЁё]/.test(clean)) return clean;
  return "Архив не смог выполнить действие. Попробуйте ещё раз; если врата снова закроются, обратитесь к хранителям Склепа.";
}
const MOD_ROLES = ['network_admin','network_moderator','senior_moderator','super_admin'];
const roleLabel=(value:string):string=>{const labels:Record<string,string>={guest:'странник',user:'пользователь',community_admin:'хранитель сообщества',owner:'владелец сообщества',network_moderator:'хранитель сети',senior_moderator:'старший хранитель',network_admin:'администратор сети',super_admin:'верховный хранитель'};return labels[value]||'странник'};
const DEFAULT_CATEGORIES = [
  {code:'impersonation',label:'Имитация личности / проекта',description:'Выдача себя за другого человека или проект.',is_active:true,requires_evidence:true,sort_order:10},
  {code:'payment_fraud',label:'Мошенничество с оплатой',description:'Обман при переводах и оплате.',is_active:true,requires_evidence:true,sort_order:20},
  {code:'phishing',label:'Фишинг',description:'Кража аккаунтов и данных.',is_active:true,requires_evidence:true,sort_order:30},
  {code:'fake_escrow',label:'Поддельный гарант',description:'Ложные гарантийные услуги.',is_active:true,requires_evidence:true,sort_order:40},
  {code:'malicious_service',label:'Вредоносный сервис',description:'Вредоносные или обманные сервисы.',is_active:true,requires_evidence:true,sort_order:50},
  {code:'other',label:'Другое',description:'Иные подтверждённые нарушения.',is_active:true,requires_evidence:true,sort_order:100}
];
type Category = {code:string;label:string;description:string;is_active:boolean;requires_evidence:boolean;sort_order:number};
type Community = {id:string;chat_id:number;title:string;username?:string|null;network_enabled:boolean;alerts_enabled:boolean;observations_enabled:boolean;alert_categories:string[];admin_ids:number[];is_owner:boolean};
type CommunityMetric = {id:string;confirmed_scammer_accounts:number};
type NetworkCommunity = Community & {admin_ids:number[];observed_accounts:number;created_at:string};
type OwnerDelivery = {id:string;community_id:string;community_title:string;incident_reference:string;event_type:string;state:string;attempts:number;last_error?:string|null;created_at:string;delivered_at?:string|null};
type RoleAssignment = {telegram_id:number;role:string;granted_by:number;created_at:string};
type AuditRow = {actor:number|null;action:string;object_type:string;object_id:string;created_at:string};
type Incident = {reference:string;telegram_id:number;category:string;status:string;description:string;public_summary?:string|null;evidence_count?:number;created_at:string;assigned_to_telegram_id?:number|null};
type Evidence = {id:string;media_type:string;sha256:string;created_at?:string};
type ReviewHistory = {moderator_telegram_id:number;previous_status:string;new_status:string;reason:string;created_at:string};
type DeliveryHistory = {id:string;community_title:string;community_username?:string|null;event_type:string;state:string;attempts:number;last_error?:string|null;telegram_message_id?:number|null;created_at:string;delivered_at?:string|null};
type AssignmentHistory = {assigned_to_telegram_id:number;assigned_by_telegram_id:number;is_active:boolean;reason?:string|null;created_at:string};
type Detail = Incident & {evidence:Evidence[];review_history:ReviewHistory[];delivery_history:DeliveryHistory[];delivery_history_total:number;assignments:AssignmentHistory[]};
type Stats = {connected_communities:number;approved_accounts:number;pending_reviews:number;queued_alerts:number};
type PrivacyRequestRow = {id:string;type:string;status:string;reason?:string|null;review_note?:string|null;reviewed_by_telegram_id?:number|null;created_at:string;reviewed_at?:string|null};
type AccountIncident = {reference:string;category:string;status:string;summary?:string|null;created_at:string};
type ModeratorOverview = {pending:number;under_review:number;disputed:number;my_decisions:number;my_approvals:number;my_rejections:number;my_assigned:number;unassigned:number;privacy_requests_pending:number};

export default function Home() {
  const pathname = usePathname();
  const [initData,setInitData]=useState('');
  const [role,setRole]=useState('guest');
  const [myTelegramId,setMyTelegramId]=useState<number|null>(null);
  const [stats,setStats]=useState<Stats|null>(null);
  const [communities,setCommunities]=useState<Community[]>([]);
  const [communityMetrics,setCommunityMetrics]=useState<Record<string,CommunityMetric>>({});
  const [communityAdminInputs,setCommunityAdminInputs]=useState<Record<string,string>>({});
  const [communityDeliveries,setCommunityDeliveries]=useState<OwnerDelivery[]>([]);
  const [networkCommunities,setNetworkCommunities]=useState<NetworkCommunity[]>([]);
  const [accountIncidents,setAccountIncidents]=useState<AccountIncident[]>([]);
  const [privacyRequests,setPrivacyRequests]=useState<PrivacyRequestRow[]>([]);
  const [privacyReason,setPrivacyReason]=useState('');
  const [pendingPrivacyRequests,setPendingPrivacyRequests]=useState<any[]>([]);
  const [moderatorOverview,setModeratorOverview]=useState<ModeratorOverview|null>(null);
  const [operations,setOperations]=useState<any>(null);
  const [assignmentTarget,setAssignmentTarget]=useState('');
  const [mine,setMine]=useState<Incident[]>([]);
  const [incidents,setIncidents]=useState<Incident[]>([]);
  const [incidentsHasMore,setIncidentsHasMore]=useState(false);
  const [loadingMoreIncidents,setLoadingMoreIncidents]=useState(false);
  const [incidentStatusFilter,setIncidentStatusFilter]=useState('actionable');
  const [incidentAssignmentFilter,setIncidentAssignmentFilter]=useState('all');
  const [incidentSearch,setIncidentSearch]=useState('');
  const [selected,setSelected]=useState<Detail|null>(null);
  const [id,setId]=useState('');
  const [result,setResult]=useState<any>(null);
  const [error,setErrorRaw]=useState('');
  const setError=useCallback((value:string|((current:string)=>string))=>setErrorRaw(current=>cryptError(typeof value==='function'?value(current):value)),[]);
  const [notice,setNotice]=useState('');
  const [busy,setBusy]=useState(false);
  const [targetId,setTargetId]=useState('');
  const [category,setCategory]=useState('payment_fraud');
  const [categories,setCategories]=useState<Category[]>(DEFAULT_CATEGORIES);
  const [newCategoryCode,setNewCategoryCode]=useState('');
  const [newCategoryLabel,setNewCategoryLabel]=useState('');
  const [newCategoryDescription,setNewCategoryDescription]=useState('');
  const [newCategoryRequiresEvidence,setNewCategoryRequiresEvidence]=useState(true);
  const [description,setDescription]=useState('');
  const [evidence,setEvidence]=useState<File[]>([]);
  const [reviewReason,setReviewReason]=useState('');
  const [publicSummary,setPublicSummary]=useState('');
  const [appealReasons,setAppealReasons]=useState<Record<string,string>>({});
  const [appealEvidence,setAppealEvidence]=useState<Record<string,File|null>>({});
  const [showSubmit,setShowSubmit]=useState(false);
  const [roleAssignments,setRoleAssignments]=useState<RoleAssignment[]>([]);
  const [auditRows,setAuditRows]=useState<AuditRow[]>([]);
  const [roleTelegramId,setRoleTelegramId]=useState('');
  const [roleValue,setRoleValue]=useState('network_moderator');
  const [appealIdentifier,setAppealIdentifier]=useState('');
  const [appealLookupResult,setAppealLookupResult]=useState<any>(null);
  const [appealLookupBusy,setAppealLookupBusy]=useState(false);
  const [pendingCommunities,setPendingCommunities]=useState<any[]>([]);
  const [moderationTab,setModerationTab]=useState<'complaints'|'appeals'>('complaints');

  const headers=useCallback((extra:Record<string,string>={})=>({'X-Telegram-Init-Data':initData,...extra}),[initData]);
  const loadData=useCallback(async()=>{
    if(!initData)return;
    if(!API_CONFIGURED){setError('Склеп пока не связан с центральными архивами. Доступ откроется после подключения серверной части.');return;}
    const h=headers();
    const [meRes,statsRes,communityRes,mineRes,categoryRes,communityOverviewRes,privacyRes,accountIncidentsRes,communityDeliveriesRes]=await Promise.all([
      fetch(API+'/api/v1/me',{headers:h}),fetch(API+'/api/v1/overview',{headers:h}),
      fetch(API+'/api/v1/my-communities',{headers:h}),fetch(API+'/api/v1/my-submissions',{headers:h}),fetch(API+'/api/v1/categories',{headers:h}),
      fetch(API+'/api/v1/my-communities/overview',{headers:h}),fetch(API+'/api/v1/privacy/requests',{headers:h}),fetch(API+'/api/v1/my-account/incidents',{headers:h}),fetch(API+'/api/v1/my-communities/deliveries?limit=100',{headers:h})
    ]);
    if(!meRes.ok){
      let detail='';
      try{const payload=await meRes.json();detail=typeof payload.detail==='string'?payload.detail:''}catch{}
      if(meRes.status===503&&detail.toLowerCase().includes('not configured'))throw new Error('Печать Telegram не найдена на сервере. Хранителю системы нужно проверить конфигурацию авторизации.');
      if(meRes.status===401&&detail.toLowerCase().includes('expired'))throw new Error('Срок действия знака Telegram истёк. Закройте приложение и войдите в Склеп заново через бота.');
      if(meRes.status===401&&detail.toLowerCase().includes('signature mismatch'))throw new Error('Telegram не признал печать входа. Хранителю системы нужно сверить настройки авторизации бота и сервера.');
      if(meRes.status===401)throw new Error('Telegram не пропустил вас за врата (401). Откройте приложение заново через кнопку бота; если ошибка повторится, хранителю системы нужно проверить настройки авторизации.');
      throw new Error(`Ошибка авторизации API (${meRes.status}).`);
    }
    if(!statsRes.ok)throw new Error(`API доступен, но статистика не загрузилась (${statsRes.status}).`);
    const me=await meRes.json();setRole(me.role);setMyTelegramId(Number(me.telegram_id)||null);setStats(await statsRes.json());
    if(communityRes.ok)setCommunities(await communityRes.json());
    if(communityOverviewRes.ok){const rows:CommunityMetric[]=await communityOverviewRes.json();setCommunityMetrics(Object.fromEntries(rows.map(row=>[row.id,row])))}else setCommunityMetrics({});
    if(mineRes.ok)setMine(await mineRes.json());
    if(privacyRes.ok)setPrivacyRequests(await privacyRes.json());
    if(accountIncidentsRes.ok)setAccountIncidents(await accountIncidentsRes.json());
    if(communityDeliveriesRes.ok)setCommunityDeliveries(await communityDeliveriesRes.json());else setCommunityDeliveries([]);
    if(categoryRes.ok){const rows:Category[]=await categoryRes.json();if(rows.length){setCategories(rows);if(!rows.some(x=>x.code===category&&x.is_active))setCategory(rows[0].code)}}
    if(['super_admin','network_admin'].includes(me.role)){
      const [auditRes,networkCommunitiesRes]=await Promise.all([
        fetch(API+'/api/v1/audit?limit=30',{headers:h}),
        fetch(API+'/api/v1/network/communities',{headers:h})
      ]);
      if(auditRes.ok)setAuditRows(await auditRes.json());
      if(networkCommunitiesRes.ok)setNetworkCommunities(await networkCommunitiesRes.json());else setNetworkCommunities([]);
      if(me.role==='super_admin'){
        const [communityQueueRes,rolesRes,operationsRes]=await Promise.all([
          fetch(API+'/api/v1/network/communities/pending',{headers:h}),
          fetch(API+'/api/v1/network/roles',{headers:h}),
          fetch(API+'/api/v1/network/operations',{headers:h})
        ]);
        if(communityQueueRes.ok)setPendingCommunities(await communityQueueRes.json());else setPendingCommunities([]);
        if(rolesRes.ok)setRoleAssignments(await rolesRes.json());
        if(operationsRes.ok)setOperations(await operationsRes.json());else setOperations(null);
      } else {setRoleAssignments([]);setOperations(null);setPendingCommunities([])}
    } else {setRoleAssignments([]);setOperations(null);setAuditRows([]);setPendingCommunities([]);setNetworkCommunities([])}
    if(MOD_ROLES.includes(me.role)){
      const [r,privacyQueueRes,moderatorOverviewRes]=await Promise.all([
        fetch(API+'/api/v1/incidents?limit=100&offset=0',{headers:h}),
        fetch(API+'/api/v1/privacy/requests/pending',{headers:h}),
        fetch(API+'/api/v1/moderation/overview',{headers:h})
      ]);
      if(r.ok){const rows=await r.json();setIncidents(rows);setIncidentsHasMore(rows.length===100)}
      if(privacyQueueRes.ok)setPendingPrivacyRequests(await privacyQueueRes.json());else setPendingPrivacyRequests([]);
      if(moderatorOverviewRes.ok)setModeratorOverview(await moderatorOverviewRes.json());else setModeratorOverview(null);
    } else {setIncidents([]);setSelected(null);setPendingPrivacyRequests([]);setModeratorOverview(null)}
  },[initData,headers]);

  useEffect(()=>{
    const app=window.Telegram?.WebApp;
    if(app?.initData){app.ready();app.expand();setInitData(app.initData)}
    else setError('Врата Склепа открываются через Telegram. Вернитесь к боту и войдите через приложение.');
  },[]);
  useEffect(()=>{loadData().catch(e=>setError(e.message||'Шёпот из архивов не удалось прочесть'))},[loadData]);
  useEffect(()=>{if(pathname==='/admin'&&role!=='guest'&&!MOD_ROLES.includes(role))window.location.replace('/')},[pathname,role]);

  async function loadMoreIncidents(){
    if(!initData||loadingMoreIncidents||!incidentsHasMore)return;
    setLoadingMoreIncidents(true);setError('');
    try{
      const r=await fetch(API+'/api/v1/incidents?limit=100&offset='+incidents.length,{headers:headers()});
      if(!r.ok)throw new Error('Хранители не смогли открыть следующую страницу архива. Попробуйте ещё раз.');
      const rows:Incident[]=await r.json();
      setIncidents(current=>{const known=new Set(current.map(item=>item.reference));return [...current,...rows.filter(item=>!known.has(item.reference))]});
      setIncidentsHasMore(rows.length===100);
    }catch(e){setError(e instanceof Error?e.message:'Хранители не смогли открыть эту часть архива. Попробуйте ещё раз.')}
    finally{setLoadingMoreIncidents(false)}
  }

  const statusLabel=(value:string)=>({pending:'На проверке',under_review:'Нужны уточнения',disputed:'Апелляция · повторная проверка',approved:'Подтверждено',rejected:'Отклонено',revoked:'Отозвано из реестра'}[value]||value);
  const categoryLabel=(value:string)=>categories.find(x=>x.code===value)?.label||value;
  const statusPriority=(value:string)=>({disputed:0,pending:1,under_review:2,approved:3,rejected:4,revoked:5}[value]??6);
  const selectedCategory=categories.find(item=>item.code===category);
  const filteredIncidents=incidents.filter(item=>{
    const tabMatch=moderationTab==='appeals'?item.status==='disputed':item.status!=='disputed';
    const statusMatch=tabMatch&&(incidentStatusFilter==='all'||
      (incidentStatusFilter==='actionable'?['pending','under_review'].includes(item.status):item.status===incidentStatusFilter));
    const assignmentMatch=incidentAssignmentFilter==='all'||
      (incidentAssignmentFilter==='mine'&&item.assigned_to_telegram_id===myTelegramId)||
      (incidentAssignmentFilter==='unassigned'&&!item.assigned_to_telegram_id);
    const query=incidentSearch.trim().toLowerCase();
    const searchMatch=!query||[item.reference,String(item.telegram_id),item.category,categoryLabel(item.category),item.description].some(value=>value.toLowerCase().includes(query));
    return statusMatch&&assignmentMatch&&searchMatch;
  }).sort((a,b)=>statusPriority(a.status)-statusPriority(b.status)||
    new Date(b.created_at).getTime()-new Date(a.created_at).getTime());

  async function createPrivacyRequest(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/privacy/requests',{method:'POST',body:JSON.stringify({request_type:'deletion',reason:privacyReason.trim()||null})});
      setPrivacyReason('');setNotice('Запрос на удаление данных отправлен на проверку. Данные пока не удалены.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Послание не дошло до хранителей. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function withdrawPrivacyRequest(row:PrivacyRequestRow){
    if(!window.confirm('Отозвать запрос на удаление данных?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/privacy/requests/'+row.id,{method:'DELETE'});setNotice('Запрос отозван. Записи остались в архиве — ничего не удалялось.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Послание не удалось отозвать: печать архива не ответила. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function exportPrivacyData(){
    setBusy(true);setError('');setNotice('');
    try{const data=await request('/api/v1/privacy/export');const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
      const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download='maltera-blacklist-data-export.json';document.body.appendChild(link);link.click();link.remove();window.setTimeout(()=>URL.revokeObjectURL(url),60_000);
      setNotice('Летопись данных подготовлена и сохранена на ваше устройство.')}
    catch(e){setError(e instanceof Error?e.message:'Хранители не смогли собрать вашу летопись. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function reviewPrivacyRequest(row:any,decision:'approve'|'reject'){
    const note=window.prompt(decision==='approve'?'Комментарий к одобрению запроса (не означает автоматическое удаление данных).':'Причина отклонения запроса.','');
    if(note===null||note.trim().length<10){if(note!==null)setError('Хранителям нужно основание: добавьте не менее 10 символов.');return}
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/privacy/requests/'+row.id+'/review',{method:'POST',body:JSON.stringify({decision,note:note.trim()})});
      setNotice(decision==='approve'?'Запрос одобрен. Он ожидает отдельной проверенной процедуры исполнения.':'Хранители отклонили запрос.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Книга хранителей не приняла решение. Попробуйте внести запись ещё раз.')}
    finally{setBusy(false)}
  }

  async function createCategory(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{
      await request('/api/v1/categories',{method:'POST',body:JSON.stringify({code:newCategoryCode.trim().toLowerCase(),label:newCategoryLabel.trim(),description:newCategoryDescription.trim(),requires_evidence:newCategoryRequiresEvidence,sort_order:100})});
      setNewCategoryCode('');setNewCategoryLabel('');setNewCategoryDescription('');setNotice('Новая глава внесена в реестр.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Новая глава не появилась в архиве. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function editCategory(item:Category){
    const label=window.prompt('Название категории',item.label);if(label===null||label.trim().length<2)return;
    const description=window.prompt('Описание категории',item.description||'');if(description===null)return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/categories/'+item.code,{method:'PATCH',body:JSON.stringify({label:label.trim(),description:description.trim()})});setNotice('Глава архива обновлена.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось изменить главу архива. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function toggleCategory(item:Category){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/categories/'+item.code,{method:'PATCH',body:JSON.stringify({is_active:!item.is_active})});setNotice(item.is_active?'Глава перенесена в закрытый архив.':'Глава возвращена из архива.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось изменить главу архива. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function request(url:string,options:RequestInit={}){
    if(!API_CONFIGURED)throw new Error('Центральные врата пока не отвечают. Архивные операции станут доступны после восстановления связи с сервером.');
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
      setNotice(decision==='approve'?'Сообщество принято в Склеп Мальтеры.':'Заявка сообщества отклонена хранителями.');await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Заявка сообщества не прошла через врата. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function grantRole(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/roles',{method:'POST',body:JSON.stringify({telegram_id:Number(roleTelegramId),role:roleValue})});
      setRoleTelegramId('');setNotice('Новая роль внесена в книгу полномочий. Права вступят в силу при следующем обращении к архиву.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Книга полномочий не приняла новую роль. Проверьте Telegram ID и повторите попытку.')}
    finally{setBusy(false)}
  }
  async function revokeRole(telegramId:number){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/roles/'+telegramId,{method:'DELETE'});setNotice('Полномочия отозваны.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось отозвать полномочия. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function updateNetworkCommunity(c:NetworkCommunity,key:'network_enabled'|'alerts_enabled'|'observations_enabled',value:boolean){
    const label=key==='network_enabled'?'участие в сети':key==='alerts_enabled'?'рассылку предупреждений':'наблюдение аккаунтов';
    if(!window.confirm((value?'Включить ':'Отключить ')+label+' для «'+c.title+'»?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/network/communities/'+c.id+'/settings',{method:'POST',body:JSON.stringify({[key]:value})});
      setNotice('Печати и настройки сообщества обновлены.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Печати сообщества не удалось изменить. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function retryCommunityDelivery(row:OwnerDelivery){
    if(!window.confirm('Повторно отправить уведомление '+row.incident_reference+' в сообщество «'+row.community_title+'»?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+row.community_id+'/deliveries/'+row.id+'/retry',{method:'POST'});
      setNotice('Послание возвращено в очередь отправки.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Послание не удалось вернуть в путь. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function addCommunityAdmin(c:Community){
    const raw=(communityAdminInputs[c.id]||'').trim();
    if(!/^\d{4,15}$/.test(raw)){setError('Введи числовой Telegram ID от 4 до 15 цифр.');return}
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/admins',{method:'POST',body:JSON.stringify({telegram_id:Number(raw)})});
      setCommunityAdminInputs(v=>({...v,[c.id]:''}));setNotice('Хранитель сообщества добавлен.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось вписать нового хранителя. Проверьте Telegram ID и повторите попытку.')}
    finally{setBusy(false)}
  }
  async function removeCommunityAdmin(c:Community,telegramId:number){
    if(!window.confirm('Снять права администратора сообщества у Telegram ID '+telegramId+'?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/admins/'+telegramId,{method:'DELETE'});
      setNotice('Полномочия хранителя сообщества сняты.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось снять печать хранителя. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function updateCommunity(c:Community,key:'network_enabled'|'alerts_enabled'|'observations_enabled',value:boolean){
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/settings',{method:'POST',body:JSON.stringify({[key]:value})});
      setNotice('Печати и настройки сообщества обновлены.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Настройки Склепа не удалось обновить. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function updateCommunityCategories(c:Community,code:string,enabled:boolean){
    const all=categories.map(item=>item.code);
    const current=c.alert_categories?.length?[...c.alert_categories]:[...all];
    const next=enabled?[...new Set([...current,code])]:current.filter(item=>item!==code);
    if(!next.length){setError('Оставь хотя бы одну категорию или выбери все категории.');return}
    const stored=next.length===all.length?[]:next;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/settings',{method:'POST',body:JSON.stringify({alert_categories:stored})});
      setNotice('Категории предупреждений обновлены.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось обновить главы предупреждений. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function disconnectCommunity(c:Community){
    if(!window.confirm('Отключить '+c.title+' от MALTERA BLACKLIST?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/my-communities/'+c.id+'/disconnect',{method:'POST'});setNotice('Сообщество отключено от сети.');await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Не удалось закрыть врата сообщества. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function lookup(){
    setError('');setNotice('');setResult(null);
    try{setResult(await request('/api/v1/lookup?identifier='+encodeURIComponent(id.trim().replace(/^@/,''))))}catch(e){setError(e instanceof Error?e.message:'Ошибка проверки')}
  }
  async function submitIncident(e:FormEvent){
    e.preventDefault();if(busy)return;setBusy(true);setError('');setNotice('');
    try{
      const created=await request('/api/v1/submissions',{method:'POST',body:JSON.stringify({
        telegram_id:/^\d+$/.test(targetId)?Number(targetId):null,target_username:/^\d+$/.test(targetId)?null:targetId.replace(/^@/,''),category,description,acknowledgement:true
      })});
      setNotice('✓ Заявка '+created.reference+' успешно зарегистрирована и отправлена на центральную проверку. Статус: ожидает обряда проверки.');
      setTargetId('');setDescription('');setEvidence([]);setShowSubmit(false);
      if(evidence.length){
        const failures:string[]=[];
        for(const file of evidence){
          const data=new FormData();data.append('file',file);
          try{await request('/api/v1/evidence/'+created.reference,{method:'POST',body:data})}
          catch(err){failures.push(file.name+': '+(err instanceof Error?err.message:'ошибка загрузки'))}
        }
        if(failures.length)setError('Заявка '+created.reference+' создана, но не все доказательства загрузились: '+failures.join('; '));
        else setNotice('✓ Заявка '+created.reference+' отправлена. Доказательств загружено: '+evidence.length+'. Статус: ожидает обряда проверки.');
      }
      try{await loadData()}catch{setError(current=>[current,'Заявка '+created.reference+' отправлена, но архив пока не обновил список. Обнови страницу немного позже.'].filter(Boolean).join(' '))}
    }catch(err){setNotice('');setError('Заявка НЕ отправлена. '+(err instanceof Error?err.message:'Не удалось отправить заявку. Попробуй ещё раз.'))}
    finally{setBusy(false)}
  }
  async function uploadEvidence(reference:string,file:File){
    setBusy(true);setError('');setNotice('');
    try{const data=new FormData();data.append('file',file);await request('/api/v1/evidence/'+reference,{method:'POST',body:data});setNotice('Свидетельство приложено к записи '+reference);await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Свидетельство не удалось поместить в архив. Проверь файл и попробуй ещё раз.')}
    finally{setBusy(false)}
  }
  async function assignIncident(reference:string,targetTelegramId?:number){
    if(targetTelegramId!==undefined&&(!Number.isSafeInteger(targetTelegramId)||targetTelegramId<=0)){setError('Укажи корректный Telegram ID модератора.');return}
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/incidents/'+reference+'/assign',{method:'POST',body:JSON.stringify(targetTelegramId?{telegram_id:targetTelegramId,reason:'Назначено старшим модератором'}:{reason:'Модератор взял дело в работу'})});
      setAssignmentTarget('');setNotice('Ответственный модератор обновлён.');await loadData();await openIncident(reference)}
    catch(e){setError(e instanceof Error?e.message:'Не удалось вписать хранителя в дело. Проверь Telegram ID.')}
    finally{setBusy(false)}
  }
  async function unassignIncident(reference:string){
    if(!window.confirm('Снять назначение с этого дела?'))return;
    setBusy(true);setError('');setNotice('');
    try{await request('/api/v1/incidents/'+reference+'/unassign',{method:'POST'});setNotice('Назначение снято.');await loadData();await openIncident(reference)}
    catch(e){setError(e instanceof Error?e.message:'Не удалось снять печать назначения. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }

  async function openIncident(reference:string){
    setError('');
    try{const data=await request('/api/v1/incidents/'+reference+'/details');setSelected(data);setReviewReason('');setPublicSummary(data.public_summary||'')}
    catch(e){setError(e instanceof Error?e.message:'Архивное дело не открылось. Попробуйте ещё раз.')}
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
      setNotice('Решение хранителей внесено в книгу: '+selected.reference);setSelected(null);await loadData();
    }catch(e){setError(e instanceof Error?e.message:'Книга хранителей не сохранила решение. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function resolveDispute(decision:'upheld'|'overturned'){
    if(!selected)return;
    const action=decision==='upheld'?'Оставить ранее одобренную запись в силе?':'Отозвать запись после рассмотрения оспаривания?';
    if(!window.confirm(action+'\n\nЗаявка: '+selected.reference+'\n\nРешение и основание будут сохранены в журнале аудита.'))return;
    setBusy(true);setError('');
    try{await request('/api/v1/incidents/'+selected.reference+'/resolve-dispute?decision='+decision+'&reason='+encodeURIComponent(reviewReason),{method:'POST'});
      setNotice('Обряд повторной проверки завершён. Решение внесено в летопись.');setSelected(null);await loadData()}
    catch(e){setError(e instanceof Error?e.message:'Повторная проверка не завершилась. Попробуйте ещё раз.')}
    finally{setBusy(false)}
  }
  async function findAppealRecords(){
    setAppealLookupBusy(true);setError('');setNotice('');setAppealLookupResult(null);
    try{const value=appealIdentifier.trim();if(!/^(?:\d{4,15}|@?[A-Za-z][A-Za-z0-9_]{4,31})$/.test(value))throw new Error('Укажи верный Telegram ID или @username — без точного знака архив не найдёт нужную тень.');
      const data=await request('/api/v1/lookup?identifier='+encodeURIComponent(value.replace(/^@/,'')));
      setAppealLookupResult(data);
      if(!data.matches?.length)setNotice('В архиве нет записей этого аккаунта, которые можно оспорить.');
    }catch(e){setError(e instanceof Error?e.message:'Архив не нашёл записи по этому запросу. Проверьте Telegram ID или @username.')}
    finally{setAppealLookupBusy(false)}
  }

  async function appeal(reference:string){
    const reason=appealReasons[reference]||'';const proof=appealEvidence[reference];if(busy)return;setBusy(true);setError('');setNotice('');
    try{
      if(!proof)throw new Error('Для обращения к хранителям обязательно приложи свидетельство.');
      const data=new FormData();data.append('file',proof);
      await request('/api/v1/evidence/'+reference,{method:'POST',body:data});
      const submitted=await request('/api/v1/incidents/'+reference+'/appeal',{method:'POST',body:JSON.stringify({reason})});
      setNotice('✓ Апелляция по заявке '+reference+' успешно отправлена на рассмотрение. Статус: '+(submitted.status||'ожидает проверки')+'.');
      setAppealReasons(v=>({...v,[reference]:''}));setAppealEvidence(v=>({...v,[reference]:null}));
      try{await loadData()}catch{setError('Апелляция дошла до хранителей, но список пока не обновился. Обнови страницу немного позже.')}
    }catch(e){setNotice('');setError('Апелляция НЕ отправлена. '+(e instanceof Error?e.message:'Не удалось отправить апелляцию или доказательство.'))}
    finally{setBusy(false)}
  }
  async function downloadEvidence(item:Evidence){
    try{
      const r=await fetch(API+'/api/v1/evidence/'+item.id,{headers:headers()});
      if(!r.ok)throw new Error('Печать доступа не позволяет открыть это свидетельство.');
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
    }catch(e){setError(e instanceof Error?e.message:'Свидетельство не открылось: архив не смог прочесть файл.')}
  }


  if (pathname === '/owner') {
    const ownedCommunities=communities.filter(c=>c.is_owner);
    if (!initData || role==='guest') return <main className="shell"><section className="admin-welcome"><div><span className="eyebrow">СКЛЕП МАЛЬТЕРЫ</span><h1>Проверяем печать доступа…</h1><p>Подтверждаем Telegram-авторизацию владельца.</p></div></section></main>;
    if (!ownedCommunities.length) return <main className="shell"><header className="top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>MALTERA <i>BLACKLIST</i></b><small>ХРАНИТЕЛЬ СКЛЕПА · ВЛАДЕЛЕЦ СООБЩЕСТВА</small></div></div><a className="admin-back" href="/">В главный зал</a></header><section className="admin-welcome"><div><span className="eyebrow">ПЕЧАТЬ ДОСТУПА</span><h1>Нет доступа</h1><p>Кабинет владельца доступен только создателям подключённых Telegram-сообществ.</p></div></section></main>;
    return <main className="shell admin-shell">
      <header className="top admin-top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>MALTERA <i>BLACKLIST</i></b><small>ХРАНИТЕЛЬ СООБЩЕСТВА · СКЛЕП МАЛЬТЕРЫ</small></div></div><a className="admin-back" href="/">← В главный зал</a></header>
      <section className="admin-welcome"><div><span className="eyebrow">ЗАЛ ХРАНИТЕЛЯ СООБЩЕСТВА</span><h1>Кабинет владельца</h1><p>Управляй только своими сообществами, локальными администраторами, наблюдением и уведомлениями.</p></div><span className="admin-role">ВЛАДЕЛЕЦ</span></section>
      {error&&<div className="error" role="alert" aria-live="assertive">{error}</div>}{notice&&<div className="notice" role="status" aria-live="polite">{notice}</div>}
      <section className="panel"><div className="panel-title"><div><h2><Building2/> Залы сообщества под управлением</h2><p>Настройки владельца, локальные администраторы, наблюдение и уведомления.</p></div><span className="count">{ownedCommunities.length}</span></div>
      {communities.filter(c=>c.is_owner).length?communities.filter(c=>c.is_owner).map(c=><div className="community-card" key={c.id}>
        <div className="community"><div className="community-icon"><Users size={17}/></div><div><b>{c.title}</b><small>{c.username?'@'+c.username:'Telegram chat '+c.chat_id} · {c.is_owner?'Владелец сообщества':'Хранитель сообщества'}</small></div><span className={c.network_enabled?'connected':'disconnected'}>{c.network_enabled?'ПОДКЛЮЧЕНО':'ОЖИДАЕТ ОДОБРЕНИЯ'}</span></div>
        {!c.network_enabled?<p className="community-pending-note">Заявка зарегистрирована. Сеть, поиск и уведомления включатся после одобрения главным администратором MALTERA BLACKLIST.</p>:null}
        {c.network_enabled&&communityMetrics[c.id]?<div className="community-metrics">
          <div><small>Подтверждённых скамеров в сообществе</small><b>{communityMetrics[c.id].confirmed_scammer_accounts}</b></div>
        </div>:null}
        <div className="community-controls">
          {c.network_enabled?<label><input type="checkbox" checked={c.alerts_enabled} disabled={busy} onChange={e=>updateCommunity(c,'alerts_enabled',e.target.checked)}/> Уведомления о подтверждённых скамерах</label>:<span className="form-note">Настройки станут доступны после одобрения заявки.</span>}
        </div>
        
        {c.is_owner?<div className="community-admins"><div><b>Кабинет владельца</b><small>Управление администраторами, наблюдением и настройками уведомлений этого сообщества.</small></div><div className="community-category-settings"><b>Настройки владельца</b><label><input type="checkbox" checked={c.observations_enabled} disabled={busy||!c.network_enabled} onChange={e=>updateCommunity(c,'observations_enabled',e.target.checked)}/> Наблюдение аккаунтов</label><small>Выбери категории предупреждений для своего сообщества. Если отмечены все — используются все активные категории.</small>{categories.filter(item=>item.is_active).map(item=><label key={item.code}><input type="checkbox" checked={!c.alert_categories?.length||c.alert_categories.includes(item.code)} disabled={busy||!c.network_enabled} onChange={e=>updateCommunityCategories(c,item.code,e.target.checked)}/>{item.label}</label>)}</div><div className="community-admin-list">{c.admin_ids.map(adminId=><span key={adminId}>ID {adminId}<button type="button" aria-label={"Снять администратора "+adminId} disabled={busy||c.admin_ids.length<=1} onClick={()=>removeCommunityAdmin(c,adminId)}>×</button></span>)}{!c.admin_ids.length?<small>Локальные администраторы не назначены.</small>:null}</div><div className="community-admin-add"><input inputMode="numeric" maxLength={15} value={communityAdminInputs[c.id]||''} onChange={e=>setCommunityAdminInputs(v=>({...v,[c.id]:e.target.value.replace(/\D/g,'')}))} placeholder="Telegram ID администратора" aria-label="Telegram ID администратора"/><button type="button" disabled={busy||!/^\d{4,15}$/.test(communityAdminInputs[c.id]||'')} onClick={()=>addCommunityAdmin(c)}>Добавить</button></div><small>Владелец определяется по статусу создателя группы в Telegram. Администраторы сообщества могут только включать уведомления и смотреть счётчик подтверждённых аккаунтов.</small></div>:null}
      </div>):<p className="empty">Пока нет подключённых сообществ с подтверждёнными правами администратора. Добавьте бота в группу и выдайте ему права администратора.</p>}
    </section>
      <section className="panel community-delivery-list"><div className="panel-title"><div><h2><Activity/> Уведомления сообщества</h2><p>История доставки предупреждений без раскрытия приватных доказательств.</p></div><span className="count">{communityDeliveries.length}</span></div>{communityDeliveries.length?communityDeliveries.map(row=><div className="community-delivery-row" key={row.id}><div><b>{row.community_title} · {row.incident_reference}</b><small>{row.event_type} · {row.state} · попыток: {row.attempts} · {new Date(row.created_at).toLocaleString('ru-RU')}</small>{row.last_error?<small className="delivery-error">{row.last_error}</small>:null}</div>{row.state==='failed'?<button className="small secondary" disabled={busy} onClick={()=>retryCommunityDelivery(row)}>Повторить</button>:null}</div>):<p className="empty">История уведомлений пока пуста.</p>}</section>
      <footer>© 2026 MALTERA BLACKLIST · Настройки ограничены принадлежащими тебе сообществами.</footer>
    </main>;
  }

  if (pathname === '/admin') {
    if (!MOD_ROLES.includes(role)) return <main className="shell"><header className="top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>MALTERA <i>BLACKLIST</i></b><small>ХРАНИТЕЛИ СЕТИ · СКЛЕП МАЛЬТЕРЫ</small></div></div><a className="admin-back" href="/">В главный зал</a></header><section className="admin-welcome"><div><span className="eyebrow">ПЕЧАТЬ ДОСТУПА</span><h1>{role==='guest'?'Проверяем печать доступа…':'Врата закрыты'}</h1><p>{role==='guest'?'Сверяем знак Telegram с книгой доступа.':'В этот зал допускаются только хранители и модераторы Склепа.'}</p></div></section></main>;
    return <main className="shell admin-shell">
    <header className="top admin-top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>MALTERA <i>BLACKLIST</i></b><small>ЦЕНТР УПРАВЛЕНИЯ СЕТЬЮ · СКЛЕП</small></div></div><a className="admin-back" href="/">← В главный зал</a></header>
    <section className="admin-welcome"><div><span className="eyebrow">ЗАЛ СЕТЕВОГО УПРАВЛЕНИЯ · ХРАНИТЕЛИ</span><h1>Панель управления</h1><p>Модерация, сообщества и контроль сетевых операций в одном месте.</p></div><span className="admin-role">{roleLabel(role)}</span></section>
    <nav className="admin-nav">
      {['super_admin','network_admin'].includes(role)?<a href="#communities">Залы сообщества сети</a>:null}
      {role==='super_admin'?<a href="#approvals">Заявки групп</a>:null}
      {['super_admin','network_admin'].includes(role)?<a href="#categories">Категории</a>:null}
      {MOD_ROLES.includes(role)?<a href="#moderation">Модерация</a>:null}{MOD_ROLES.includes(role)?<a href="#privacy-queue">Запросы на удаление</a>:null}
      {role==='super_admin'?<a href="#roles">Роли</a>:null}
      {role==='super_admin'?<a href="#operations">Безопасность и резерв</a>:null}
      {['super_admin','network_admin'].includes(role)?<a href="#audit">Журнал</a>:null}
    </nav>
    <section className="admin-summary">
      <article><small>Залы сообщества сети</small><b>{stats?.connected_communities??'—'}</b></article>
      <article><small>Подтверждённые аккаунты</small><b>{stats?.approved_accounts??'—'}</b></article>
      <article><small>Ожидают модерации</small><b>{stats?.pending_reviews??'—'}</b></article>
      <article><small>Уведомления в очереди</small><b>{stats?.queued_alerts??'—'}</b></article>
    </section>
    {error&&<div className="error" role="alert" aria-live="assertive">{error}</div>}{notice&&<div className="notice" role="status" aria-live="polite">{notice}</div>}
    {['super_admin','network_admin'].includes(role)&&<section id="communities" className="panel network-community-panel">
      <div className="panel-title"><div><h2><Network/> Залы сообщества сети</h2><p>Централизованное управление участием, наблюдением и предупреждениями.</p></div><span className="count">{networkCommunities.length}</span></div>
      {networkCommunities.length?networkCommunities.map(c=><div className="network-community-row" key={c.id}>
        <div className="network-community-head"><div><b>{c.title}</b><small>{c.username?'@'+c.username+' · ':''}ID {c.chat_id} · администраторов {c.admin_ids.length} · наблюдалось аккаунтов {c.observed_accounts}</small></div><span className={c.network_enabled?'connected':'disconnected'}>{c.network_enabled?'В СЕТИ':'ОТКЛЮЧЕНО'}</span></div>
        <div className="network-community-controls">
          <label><input type="checkbox" checked={c.network_enabled} disabled={busy} onChange={e=>updateNetworkCommunity(c,'network_enabled',e.target.checked)}/> Участие в сети</label>
          <label><input type="checkbox" checked={c.observations_enabled} disabled={busy||!c.network_enabled} onChange={e=>updateNetworkCommunity(c,'observations_enabled',e.target.checked)}/> Наблюдение</label>
          <label><input type="checkbox" checked={c.alerts_enabled} disabled={busy||!c.network_enabled} onChange={e=>updateNetworkCommunity(c,'alerts_enabled',e.target.checked)}/> Предупреждения</label>
        </div>
      </div>):<p className="empty">Подключённых сообществ пока нет.</p>}
    </section>}
    {['super_admin','network_admin'].includes(role)&&<section id="categories" className="panel">
      <div className="panel-title"><div><h2><FileText/> Категории инцидентов</h2><p>Сетевые администраторы управляют справочником категорий.</p></div><span className="count">{categories.length}</span></div>
      <form className="form-grid" onSubmit={createCategory}>
        <label>Код категории<input value={newCategoryCode} onChange={e=>setNewCategoryCode(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g,''))} minLength={2} maxLength={64} required placeholder="например, crypto_scam"/></label>
        <label>Название<input value={newCategoryLabel} onChange={e=>setNewCategoryLabel(e.target.value)} minLength={2} maxLength={120} required placeholder="Название категории"/></label>
        <label className="wide">Описание<textarea value={newCategoryDescription} onChange={e=>setNewCategoryDescription(e.target.value)} maxLength={1000} placeholder="Что относится к этой категории?"/></label>
        <label className="wide"><span><input type="checkbox" checked={newCategoryRequiresEvidence} onChange={e=>setNewCategoryRequiresEvidence(e.target.checked)}/> Требовать доказательства</span></label>
        <button className="wide submit" disabled={busy||newCategoryCode.length<2||newCategoryLabel.trim().length<2}>Добавить категорию</button>
      </form>
      {categories.map(item=><div className="privacy-row" key={item.code}><div><b>{item.label}</b><small>{item.code} · {item.description||'Без описания'} · {item.requires_evidence?'Нужны доказательства':'Доказательства необязательны'}</small></div><div className="privacy-row-actions"><span className={'status '+(item.is_active?'status-approved':'status-revoked')}>{item.is_active?'Активна':'В архиве'}</span><button className="small secondary" disabled={busy} onClick={()=>editCategory(item)}>Изменить</button><button className="small secondary" disabled={busy} onClick={()=>toggleCategory(item)}>{item.is_active?'Архивировать':'Восстановить'}</button></div></div>)}
    </section>}
    {role==='super_admin'&&<section id="approvals" className="panel approval-panel"><div className="panel-title"><div><h2><Building2/> Заявки групп на подключение</h2><p>Новые сообщества не участвуют в поиске и рассылке до твоего одобрения.</p></div><span className="count">{pendingCommunities.length}</span></div>
      {pendingCommunities.length?pendingCommunities.map(c=><div className="community-approval" key={c.id}><div><b>{c.title}</b><small>{c.username?'@'+c.username+' · ':''}ID {c.chat_id}</small><small>Администраторы: {(c.admin_ids||[]).join(', ')||'ожидается синхронизация'}</small></div><div className="decision-actions"><button className="approve" disabled={busy} onClick={()=>approveCommunity(c,'approve')}>Одобрить</button><button className="reject" disabled={busy} onClick={()=>approveCommunity(c,'reject')}>Отклонить</button></div></div>):<p className="empty">Новых заявок на подключение нет.</p>}
    </section>}
    {MOD_ROLES.includes(role)&&<section id="privacy-queue" className="panel"><div className="panel-title"><div><h2><ShieldCheck/> Послания об удалении данных</h2><p>Проверка запросов пользователей. Одобрение фиксирует решение, но не запускает автоматическое удаление.</p></div><span className="count">{pendingPrivacyRequests.length}</span></div>
      {pendingPrivacyRequests.length?pendingPrivacyRequests.map(row=><div className="privacy-row" key={row.id}><div><b>Telegram ID {row.telegram_id}</b><small>{row.type} · {new Date(row.created_at).toLocaleString('ru-RU')}</small><p>{row.reason||'Пользователь не добавил пояснение.'}</p></div><div className="privacy-row-actions"><button className="small approve" disabled={busy} onClick={()=>reviewPrivacyRequest(row,'approve')}>Одобрить</button><button className="small reject" disabled={busy} onClick={()=>reviewPrivacyRequest(row,'reject')}>Отклонить</button></div></div>):<p className="empty">Новых посланий от странников нет.</p>}
    </section>}
    {MOD_ROLES.includes(role)&&<section id="moderation" className="panel"><div className="panel-title"><div><h2><Gavel/> Центр модерации</h2><p>Две независимые очереди: первичные жалобы и апелляции.</p></div><button className="secondary" onClick={()=>loadData()}><RefreshCw size={14}/> Обновить</button></div>
      {moderatorOverview?<div className="moderator-metrics">
        <div><small>Новые жалобы</small><b>{moderatorOverview.pending}</b></div>
        <div><small>Возвращено на доработку</small><b>{moderatorOverview.under_review}</b></div>
        <div><small>Апелляции</small><b>{moderatorOverview.disputed}</b></div>
        <div><small>Мои решения</small><b>{moderatorOverview.my_decisions}</b></div>
        <div><small>Подтверждено хранителями мной</small><b>{moderatorOverview.my_approvals}</b></div>
        <div><small>Не подтверждено мной</small><b>{moderatorOverview.my_rejections}</b></div>
        <div><small>Назначено мне</small><b>{moderatorOverview.my_assigned}</b></div>
        <div><small>Без ответственного</small><b>{moderatorOverview.unassigned}</b></div>
      </div>:null}
      <div className="moderation-tabs"><button className={moderationTab==='complaints'?'active':''} onClick={()=>{setModerationTab('complaints');setSelected(null);setIncidentStatusFilter('actionable')}}>Жалобы <span>{incidents.filter(x=>x.status!=='disputed'&&['pending','under_review'].includes(x.status)).length}</span></button><button className={moderationTab==='appeals'?'active':''} onClick={()=>{setModerationTab('appeals');setSelected(null);setIncidentStatusFilter('disputed')}}>Апелляции <span>{incidents.filter(x=>x.status==='disputed').length}</span></button></div>
      <div className="moderation-filters"><input aria-label="Поиск по архиву" value={incidentSearch} onChange={e=>setIncidentSearch(e.target.value)} placeholder="Найти дело по номеру, Telegram ID, главе или описанию"/><select aria-label="Фильтр по статусу" value={incidentStatusFilter} onChange={e=>setIncidentStatusFilter(e.target.value)}><option value="actionable">Требуют действий</option><option value="all">Все статусы</option><option value="pending">Ожидают проверки</option><option value="under_review">Возвращено на доработку</option><option value="disputed">Оспариваются</option><option value="approved">Одобрены</option><option value="rejected">Отклонены</option><option value="revoked">Снято с публикации</option></select><select aria-label="Фильтр по ответственному" value={incidentAssignmentFilter} onChange={e=>setIncidentAssignmentFilter(e.target.value)}><option value="all">Все ответственные</option><option value="mine">Назначено мне</option><option value="unassigned">Без ответственного</option></select><span>{filteredIncidents.length} из {incidents.length} загружено{incidentsHasMore?' · есть ещё':''}</span></div>
      <div className="moderation-layout"><div className="queue">{filteredIncidents.map(x=><button key={x.reference} className={'queue-item '+(selected?.reference===x.reference?'active':'')} onClick={()=>openIncident(x.reference)}><span className="queue-top"><b>{x.reference}</b><span className={'status status-'+x.status}>{x.status}</span></span><small>Telegram ID: {x.telegram_id}</small><small>{x.category} · {new Date(x.created_at).toLocaleDateString('ru-RU')}</small>{x.assigned_to_telegram_id?<small>Ответственный: {x.assigned_to_telegram_id}</small>:<small className="unassigned-label">Не назначено</small>}<ChevronRight size={15}/></button>)}{!filteredIncidents.length&&<p className="empty">{incidents.length?'По этим печатям в архиве ничего не найдено.':'В этой части архива пока тихо.'}</p>}{incidentsHasMore&&<button className="queue-more" disabled={loadingMoreIncidents} onClick={loadMoreIncidents}>{loadingMoreIncidents?'Считываем древние записи…':'Открыть следующие 100 записей'}</button>}</div>
      {selected?<div className="detail"><div className="detail-head"><div><span className="eyebrow">РАЗБОР АРХИВНОГО ДЕЛА</span><h3>{selected.reference}</h3></div><span className={'status status-'+selected.status}>{statusLabel(selected.status)}</span></div>
        <div className="detail-facts"><span>Telegram ID <b>{selected.telegram_id}</b></span><span>Категория <b>{categoryLabel(selected.category)}</b></span></div>
        <div className="assignment-panel"><div><b>Ответственный модератор</b><small>{selected.assignments?.find(item=>item.is_active)?'Telegram ID '+selected.assignments.find(item=>item.is_active)?.assigned_to_telegram_id:'У дела пока нет назначенного хранителя'}</small></div>
          <button className="small secondary" disabled={busy} onClick={()=>assignIncident(selected.reference)}>Взять в работу</button>
          {['network_admin','senior_moderator','super_admin'].includes(role)?<div className="assignment-manager"><input inputMode="numeric" maxLength={15} placeholder="ID другого модератора" value={assignmentTarget} onChange={e=>setAssignmentTarget(e.target.value.replace(/\D/g,'').slice(0,15))}/><button className="small secondary" disabled={busy||!/\d{1,15}/.test(assignmentTarget)} onClick={()=>assignIncident(selected.reference,Number(assignmentTarget))}>Назначить</button></div>:null}
          {selected.assignments?.some(item=>item.is_active)?<button className="small danger-outline" disabled={busy} onClick={()=>unassignIncident(selected.reference)}>Снять назначение</button>:null}
        </div>
        {selected.assignments?.length?<div className="assignment-history"><b>История назначений</b>{selected.assignments.map((item,index)=><small key={item.created_at+'-'+index}>ID {item.assigned_to_telegram_id} · {item.is_active?'текущее назначение':'завершено'} · {new Date(item.created_at).toLocaleString('ru-RU')}{item.reason?' · '+item.reason:''}</small>)}</div>:null}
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
    {role==='super_admin'&&<section id="operations" className="panel"><div className="panel-title"><div><h2><LockKeyhole/> Безопасность, аналитика и резервные копии</h2><p>Операционные показатели сети. Секреты и содержимое доказательств здесь не отображаются.</p></div><button className="secondary" onClick={()=>loadData()}><RefreshCw size={14}/> Обновить</button></div>{operations?<div className="moderator-metrics"><div><small>Активные сообщества</small><b>{operations.active_communities}</b></div><div><small>Подтверждённые аккаунты</small><b>{operations.approved_accounts}</b></div><div><small>Жалобы в очереди</small><b>{operations.pending_incidents}</b></div><div><small>Апелляции</small><b>{operations.pending_appeals}</b></div><div><small>Уведомления в очереди</small><b>{operations.queued_deliveries}</b></div><div><small>Ошибки доставки</small><b>{operations.failed_deliveries}</b></div><div><small>Файлы доказательств</small><b>{operations.evidence_files}</b></div><div><small>События аудита за 24 часа</small><b>{operations.audit_events_24h}</b></div></div>:<p className="empty">Операционные показатели пока недоступны.</p>}<div className="privacy-row"><div><b>Шифрование и конфигурация резервного копирования</b><small>{operations?.backup_configured?'Конфигурация доступна; успешная копия подтверждается отдельной записью аудита.':'Не все параметры резервного копирования настроены.'}</small></div><span className={'status '+(operations?.backup_configured?'status-approved':'status-pending')}>{operations?.backup_configured?'Настроено':'Проверить'}</span></div><div className="privacy-row"><div><b>Последняя резервная копия</b><small>{operations?.last_backup_at?new Date(operations.last_backup_at).toLocaleString('ru-RU')+' · '+(operations.last_backup_bytes||0)+' байт':'Успешная копия ещё не подтверждена аудитом.'}</small></div><span className={'status '+(operations?.last_backup_at?'status-approved':'status-pending')}>{operations?.last_backup_at?'Подтверждена':'Не подтверждена'}</span></div><div className="privacy-row"><div><b>Последняя попытка резервирования</b><small>{operations?.last_backup_attempt_at?new Date(operations.last_backup_attempt_at).toLocaleString('ru-RU'):'Попыток пока нет.'}</small></div><span className={'status '+(operations?.last_backup_attempt_status==='completed'?'status-approved':operations?.last_backup_attempt_status==='failed'?'status-revoked':'status-pending')}>{operations?.last_backup_attempt_status==='completed'?'Успешно':operations?.last_backup_attempt_status==='failed'?'Ошибка':'Нет данных'}</span></div>{operations?.backup_history?.length?<div className="backup-history"><b>История резервных копий</b>{operations.backup_history.map((item:any,index:number)=><div className="backup-history-row" key={item.created_at+'-'+index}><div><b>{item.status==='completed'?'Копия создана':'Попытка завершилась ошибкой'}</b><small>{new Date(item.created_at).toLocaleString('ru-RU')}{item.encrypted_bytes?' · '+item.encrypted_bytes.toLocaleString('ru-RU')+' байт':''}</small>{item.detail?<small>{item.detail}</small>:null}</div><span className={'status '+(item.status==='completed'?'status-approved':'status-revoked')}>{item.status==='completed'?'Успешно':'Ошибка'}</span></div>)}</div>:<p className="empty">История появится после первой зарегистрированной попытки резервирования.</p>}<div className="privacy-row"><div><b>Последний запуск очистки по срокам хранения</b><small>{operations?.last_retention_at?new Date(operations.last_retention_at).toLocaleString('ru-RU'):'Нет записи о запуске в аудите.'}</small></div></div></section>}
    {role==='super_admin'&&<section id="roles" className="panel">
      <div className="panel-title"><div><h2><ShieldCheck/> Управление сетевыми ролями</h2><p>Назначение модераторов и контроль административных действий.</p></div><span className="count">{roleAssignments.length}</span></div>
      <form className="role-form" onSubmit={grantRole}>
        <label>Telegram ID<input inputMode="numeric" maxLength={15} value={roleTelegramId} onChange={e=>setRoleTelegramId(e.target.value.replace(/\D/g,''))} placeholder="ID пользователя" required/></label>
        <label>Роль<select value={roleValue} onChange={e=>setRoleValue(e.target.value)}><option value="network_admin">Администратор сети</option><option value="network_moderator">Сетевой модератор</option><option value="senior_moderator">Старший модератор</option></select></label>
        <button disabled={busy||!/^\d{4,15}$/.test(roleTelegramId)}>Назначить роль</button>
      </form>
      {roleAssignments.length?roleAssignments.map(x=><div className="role-row" key={x.telegram_id}><div><b>{x.telegram_id}</b><small>{x.role.replaceAll('_',' ')} · назначил {x.granted_by}</small></div><button className="small danger-outline" disabled={busy} onClick={()=>revokeRole(x.telegram_id)}>Снять роль</button></div>):<p className="empty">Пока нет ролей, назначенных из панели.</p>}
      <div className="audit-head"><h3>Журнал последних действий</h3><span>30 событий</span></div>
      {auditRows.map((x,i)=><div className="audit-row" key={x.action+'-'+x.object_id+'-'+i}><div><b>{x.action}</b><small>{x.object_type} · {x.object_id} · исполнитель {x.actor??'system'}</small></div><time>{new Date(x.created_at).toLocaleString('ru-RU')}</time></div>)}
    </section>}
    {role==='network_admin'&&<section id="audit" className="panel"><div className="panel-title"><div><h2><Activity/> Журнал сетевых действий</h2><p>Последние административные и модераторские действия.</p></div><span className="count">{auditRows.length}</span></div>
      {auditRows.map((x,i)=><div className="audit-row" key={x.action+'-'+x.object_id+'-'+i}><div><b>{x.action}</b><small>{x.object_type} · {x.object_id} · исполнитель {x.actor??'system'}</small></div><time>{new Date(x.created_at).toLocaleString('ru-RU')}</time></div>)}
      {!auditRows.length?<p className="empty">Журнал пока пуст.</p>:null}
    </section>}

      <footer>© 2026 MALTERA BLACKLIST · Административные действия журналируются.</footer>
    </main>;
  }

  return <main className="shell">
    <header className="top"><div className="brand"><span className="brand-icon"><ShieldCheck/></span><div><b>MALTERA <i>BLACKLIST</i></b><small>СКЛЕП МАЛЬТЕРЫ · ЗАГРОБНЫЙ МИР</small></div></div>{communities.some(c=>c.is_owner)&&<a className="admin-entry" href="/owner"><Building2 size={14}/> Кабинет владельца</a>}{MOD_ROLES.includes(role)&&<a className="admin-entry" href="/admin"><ShieldCheck size={14}/> Админ-панель</a>}<span className="live"><i/> {stats?'NETWORK LIVE':'CONNECTING'}</span></header>
    <section className="hero"><div className="eyebrow">✧ СКЛЕП МАЛЬТЕРЫ · ЗАЛ ПАМЯТИ ✧</div><h1>Добро пожаловать в Склеп Мальтеры.</h1><p>За порогом живого мира хранятся свидетельства обмана. Здесь покоятся только подтверждённые истории, а каждая тень проходит проверку хранителей.</p><div className="hero-foot"><span><LockKeyhole size={14}/> Печать центральной модерации</span><span>РОЛЬ: {roleLabel(role)}</span></div></section>
    {error&&<div className="error" role="alert" aria-live="assertive">{error}</div>}{notice&&<div className="notice" role="status" aria-live="polite">{notice}</div>}
    <section className="stats stats-compact">
      <article><Users/><small>Залы сообщества</small><b>{stats?.connected_communities??'—'}</b></article>
      <article><ShieldCheck/><small>Скамеров в базе</small><b>{stats?.approved_accounts??'—'}</b></article>
    </section>

    <section className="panel"><div className="panel-title"><div><h2><Fingerprint/> Проверка тени</h2><p>Поиск только по подтверждённой базе сети.</p></div></div>
      <div className="lookup"><input placeholder="Введите Telegram ID или @username" value={id} onChange={e=>setId(e.target.value.trim())}/><button disabled={!initData||!/^(?:\d{4,15}|@?[A-Za-z][A-Za-z0-9_]{4,31})$/.test(id.trim())} onClick={lookup}><Search size={16}/> Проверить аккаунт</button></div>
      {result&&<div className="result">{result.telegram_id&&<b>Проверенный Telegram ID: {result.telegram_id}</b>}<b>Найдено записей: {result.matches.length}</b>{!result.matches.length&&<p>Подтверждённых записей в базе не найдено.</p>}{result.matches.map((x:any)=><div className="match" key={x.reference}><span>{x.reference} · {x.category} · {x.status}</span><p>{x.summary||'Нет публичного описания.'}</p></div>)}<small>{result.notice}</small></div>}
    </section>

    <section className="panel"><div className="panel-title"><div><h2><Building2/> Мои сообщества</h2><p>Статус подключения, уведомления и статистика подтверждённых аккаунтов.</p></div><span className="count">{communities.length}</span></div>
      {communities.length?communities.map(c=><div className="community-card" key={c.id}>
        <div className="community"><div className="community-icon"><Users size={17}/></div><div><b>{c.title}</b><small>{c.username?'@'+c.username:'Telegram chat '+c.chat_id} · {c.is_owner?'Владелец сообщества':'Хранитель сообщества'}</small></div><span className={c.network_enabled?'connected':'disconnected'}>{c.network_enabled?'ПОДКЛЮЧЕНО':'ОЖИДАЕТ ОДОБРЕНИЯ'}</span></div>
        {!c.network_enabled?<p className="community-pending-note">Заявка зарегистрирована. Сеть, поиск и уведомления включатся после одобрения главным администратором MALTERA BLACKLIST.</p>:null}
        {c.network_enabled&&communityMetrics[c.id]?<div className="community-metrics">
          <div><small>Подтверждённых скамеров в сообществе</small><b>{communityMetrics[c.id].confirmed_scammer_accounts}</b></div>
        </div>:null}
        <div className="community-controls">
          {c.network_enabled?<label><input type="checkbox" checked={c.alerts_enabled} disabled={busy} onChange={e=>updateCommunity(c,'alerts_enabled',e.target.checked)}/> Уведомления о подтверждённых скамерах</label>:<span className="form-note">Настройки станут доступны после одобрения заявки.</span>}
        </div>
        
      </div>):<p className="empty">Пока нет подключённых сообществ с подтверждёнными правами администратора. Добавьте бота в группу и выдайте ему права администратора.</p>}
    </section>
    

    <section className="panel"><div className="panel-title"><div><h2><FileText/> Мои заявки</h2><p>История обращений и возможность оспорить запись.</p></div>
      <button className="secondary" onClick={()=>setShowSubmit(v=>!v)}><Send size={15}/>{showSubmit?'Закрыть врата':'Новая запись в летопись'}</button></div>
      {showSubmit&&<form className="form-grid" onSubmit={submitIncident}>
        <label>Telegram ID или @username<input value={targetId} onChange={e=>setTargetId(e.target.value)} minLength={4} maxLength={64} pattern="(?:[0-9]{4,15}|@?[A-Za-z][A-Za-z0-9_]{4,31})" title="Укажи числовой Telegram ID (4–15 цифр) или username (5–32 символа)." required placeholder="123456789 или @username"/><small>Можно указать ID или username Telegram. Username должен содержать от 5 до 32 символов.</small></label>
        <label>Категория<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.filter(x=>x.is_active).map(x=><option key={x.code} value={x.code}>{x.label}</option>)}</select></label>
        <label className="wide">Описание инцидента<textarea value={description} onChange={e=>setDescription(e.target.value)} minLength={30} maxLength={3000} required placeholder="Опишите проверяемые факты, контекст и обстоятельства (от 30 символов)."/></label>
        <label className="wide upload"> <Paperclip size={16}/> Доказательства: до 6 скриншотов/PDF или одно видео MP4/WebM (до 12 МБ)<input type="file" multiple accept="image/jpeg,image/png,application/pdf,video/mp4,video/webm" onChange={e=>{const files=Array.from(e.target.files||[]);const videos=files.filter(f=>f.type.startsWith('video/'));const tooLarge=files.find(f=>f.size>12*1024*1024);if(files.length>6){setError('Можно приложить не более 6 файлов.');setEvidence([])}else if(videos.length>1||(videos.length===1&&files.length>1)){setError('Видео прикладывается одним файлом, отдельно от скриншотов.');setEvidence([])}else if(tooLarge){setError('Каждый файл должен быть не больше 12 МБ: '+tooLarge.name);setEvidence([])}else{setError('');setEvidence(files)}e.currentTarget.value=''}}/><small>{evidence.length?evidence.map(f=>f.name).join(' · '):'До 6 скриншотов/PDF или одно видео MP4/WebM. До 12 МБ.'}</small></label>
        <p className="form-note wide">{selectedCategory?.requires_evidence?'Для одобрения этой категории модератору понадобится доказательство — его можно приложить сейчас или добавить позже. ':''}Файл можно приложить сейчас или добавить позже. Если форма заполнена неверно, браузер покажет, какое поле нужно исправить. Заявка не создаёт публичного обвинения. До решения сетевого модератора уведомления в группы не отправляются.</p>
        <button className="wide submit" type="submit" disabled={busy}>{busy?'Отправляем послание…':'Передать хранителям'}</button>
      </form>}
      {mine.length?mine.map(x=><div className="my-report" key={x.reference}><div className="report-head"><div><b>{x.reference} · ID {x.telegram_id}</b><small>{categoryLabel(x.category)} · {new Date(x.created_at).toLocaleDateString('ru-RU')}</small></div><span className={'status status-'+x.status}>{statusLabel(x.status)}</span></div><p>{x.description}</p><div className="report-actions"><span><Paperclip size={13}/> {x.evidence_count||0} файлов</span>{(x.evidence_count||0)<6&&(['pending','under_review'].includes(x.status)||(MOD_ROLES.includes(role)&&x.status==='disputed'))&&<label className="attach-more">Добавить доказательство<input type="file" accept="image/jpeg,image/png,application/pdf,video/mp4,video/webm" onChange={e=>{const file=e.target.files?.[0];if(file)uploadEvidence(x.reference,file);e.currentTarget.value=''}}/></label>}</div></div>):<p className="empty">Вы ещё не отправляли заявки.</p>}
    </section>

    <section className="panel account-records">
      <div className="panel-title"><div><h2><Fingerprint/> Записи о моём аккаунте</h2><p>Только сведения о твоём Telegram-аккаунте. Данные заявителей и внутренние материалы модерации не показываются.</p></div><span className="count">{accountIncidents.length}</span></div>
      {accountIncidents.length?accountIncidents.map(row=><div className="account-record-row" key={row.reference}><div><b>{row.reference}</b><small>{categoryLabel(row.category)} · {new Date(row.created_at).toLocaleDateString('ru-RU')}</small>{row.summary?<p>{row.summary}</p>:<p className="form-note">{row.status==='disputed'?'Запись оспаривается; идёт повторная проверка.':row.status==='pending'||row.status==='under_review'?'По записи ещё не принято окончательное решение.':row.status==='rejected'?'Запись отклонена и не участвует в публичной проверке.':row.status==='revoked'?'Запись отозвана и не участвует в публичной проверке.':'Публичное описание недоступно.'}</p>}</div><span className={'status status-'+row.status}>{statusLabel(row.status)}</span></div>):<p className="empty">Подтверждённых или рассматриваемых записей о твоём аккаунте не найдено.</p>}
      <button className="secondary" onClick={()=>{setAppealIdentifier(String((window.Telegram?.WebApp as any)?.initDataUnsafe?.user?.id||''));document.querySelector('.appeal-center')?.scrollIntoView({behavior:'smooth',block:'start'})}}>Перейти к апелляции</button>
    </section>

    <section className="panel appeal-center">
      <div className="panel-title"><div><h2><Gavel/> Подать апелляцию</h2><p>Найди запись по своему Telegram ID или username и выбери конкретную жалобу, которую оспариваешь.</p></div></div>
      <div className="lookup"><input placeholder="Твой Telegram ID или @username" value={appealIdentifier} onChange={e=>setAppealIdentifier(e.target.value.trim())}/><button disabled={appealLookupBusy||!appealIdentifier.trim()} onClick={findAppealRecords}><Search size={16}/>{appealLookupBusy?'Поиск…':'Найти мои записи'}</button></div>
      {appealLookupResult&&<div className="appeal-results"><div className="appeal-identity"><b>Аккаунт: {appealLookupResult.telegram_id||'не найден'}</b><small>{appealLookupResult.notice}</small></div>
        {appealLookupResult.matches?.filter((x:any)=>x.status==='approved').length?appealLookupResult.matches.filter((x:any)=>x.status==='approved').map((x:any)=><div className="appeal-record" key={x.reference}><div className="report-head"><div><b>{x.reference}</b><small>{x.category} · {new Date(x.created_at).toLocaleDateString('ru-RU')}</small></div><span className="status status-approved">Одобрена</span></div><p>{x.summary||'Публичное описание отсутствует.'}</p><label>Почему запись неверна?<textarea value={appealReasons[x.reference]||''} onChange={e=>setAppealReasons(v=>({...v,[x.reference]:e.target.value}))} minLength={20} maxLength={2000} placeholder="Опиши, почему эта жалоба относится к ошибке или неверным сведениям (от 20 символов)."/></label><label className="attach-more">Приложить доказательство<input type="file" required accept="image/jpeg,image/png,application/pdf" onChange={e=>setAppealEvidence(v=>({...v,[x.reference]:e.target.files?.[0]||null}))}/></label><button className="submit" disabled={busy||(appealReasons[x.reference]||'').trim().length<20||!appealEvidence[x.reference]} onClick={()=>appeal(x.reference)}>Подать апелляцию по {x.reference}</button></div>):<p className="empty">Нет одобренных записей, которые можно оспорить. Апелляции по уже оспариваемым и отклонённым записям повторно не принимаются.</p>}
      </div>}
    </section>

    <section className="panel privacy-center"><div className="panel-title"><div><h2><ShieldCheck/> Летопись и тайны данных</h2><p>Скачай сведения, связанные с твоим Telegram-аккаунтом, или отправь запрос на удаление.</p></div><button className="secondary" disabled={busy||!initData} onClick={exportPrivacyData}>Скачать мою летопись</button></div>
      <form className="form-grid" onSubmit={createPrivacyRequest}><label className="wide">Причина запроса на удаление (необязательно)<textarea value={privacyReason} onChange={e=>setPrivacyReason(e.target.value)} maxLength={1500} placeholder="Опиши, какие данные или обстоятельства вызывают вопрос."/></label><p className="form-note wide">Запрос будет рассмотрен отдельно. Одобрение не означает автоматическое удаление: записи, необходимые для защиты сообщества и разрешения споров, могут сохраняться в минимизированном виде в соответствии с применимыми требованиями.</p><button className="wide submit" disabled={busy||!initData}>Попросить хранителей об удалении</button></form>
      <div className="privacy-request-list">{privacyRequests.length?privacyRequests.map(row=><div className="privacy-row" key={row.id}><div><b>{row.type==='deletion'?'Запрос на удаление данных':'Запрос данных'}</b><small>{new Date(row.created_at).toLocaleString('ru-RU')}{row.reviewed_at?' · рассмотрен '+new Date(row.reviewed_at).toLocaleString('ru-RU'):''}</small>{row.reason?<p>{row.reason}</p>:null}{row.review_note?<small>Комментарий хранителя: {row.review_note}</small>:null}{row.reviewed_by_telegram_id?<small>Решение вынес хранитель · Telegram ID {row.reviewed_by_telegram_id}</small>:null}</div><div className="privacy-row-actions"><span className={'status '+(row.status==='approved'?'status-approved':row.status==='rejected'?'status-revoked':'status-pending')}>{({pending:'У хранителей на рассмотрении',approved:'Одобрено · ожидает исполнения',rejected:'Отклонено хранителями',withdrawn:'Отозвано отправителем'} as Record<string,string>)[row.status]||row.status}</span>{row.status==='pending'?<button className="small danger-outline" disabled={busy} onClick={()=>withdrawPrivacyRequest(row)}>Отозвать</button>:null}</div></div>):<p className="empty">Ваша книга обращений пока пуста.</p>}</div>
    </section>
    <footer>© 2026 MALTERA BLACKLIST · Telegram ID идентифицирует аккаунт, а не личность человека. Отсутствие совпадений не гарантирует безопасность.</footer>
  </main>
}
