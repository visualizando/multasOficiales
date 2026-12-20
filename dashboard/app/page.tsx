"use client";
import {useState,useEffect,useRef} from "react";
import road from "./data/road.json";
import "leaflet/dist/leaflet.css";


type EventRow=[string,number,string,string,[number,number]|null,number|null];
type Act=[string,string,string,number|null,string];
const fleet:Record<string,(typeof road.fleet)[keyof typeof road.fleet]>=road.fleet;
const fmt=(n:number)=>n.toLocaleString("es-AR");
const date=(s:string)=>s.slice(0,10).split("-").reverse().join("/")+" "+s.slice(11);
const orgs=Array.from(new Set(Object.values(fleet).map(v=>v.org))).sort();
const matches=(flags:string,query:string)=>[...query].every(k=>flags.includes(k));
function ranking(rows:EventRow[],flag:string){
 const days=new Map<string,Set<string>>();
 for(const [p,,f,d] of rows) if(matches(f,flag)){
   if(!days.has(p)) days.set(p,new Set());
   days.get(p)!.add(d);
 }
 return Array.from(days,([p,set])=>({p,n:set.size})).sort((a,b)=>b.n-a.n);
}
function MapView({rows}:{rows:EventRow[]}){
 const box=useRef<HTMLDivElement>(null);
 useEffect(()=>{
 let stop=false,clean=()=>{};
 import("leaflet").then(L=>{
 if(stop||!box.current)return;
 const m=L.map(box.current,{scrollWheelZoom:false}).setView([-34.61,-58.45],11);
 clean=()=>{m.remove()};
 L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{attribution:'© <a href="https://openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(m);
 const points=new Map<string,{pt:[number,number],n:number}>();
 for(const [,,,,pt] of rows)if(pt){const key=pt.join(",");points.set(key,{pt,n:1+(points.get(key)?.n||0)})}
 points.forEach(({pt,n})=>L.circleMarker(pt,{radius:4+Math.sqrt(n)*.65,color:"#ab341e",fillOpacity:.62,weight:1}).bindTooltip(fmt(n)+" actas").bindPopup(fmt(n)+" actas").addTo(m));
 if(points.size)m.fitBounds([...points.values()].map(x=>x.pt),{padding:[25,25],maxZoom:15});
 });
 return ()=>{stop=true;clean()};
 },[rows]);
 return <div ref={box} style={{height:340}} className="mapbox" aria-label="Mapa de infracciones por ubicación de cámara"/>;
}
export default function Home(){
 const [all,setAll]=useState<EventRow[]>([]),[error,setError]=useState(false);
 const [year,Y]=useState("desde"),[org,O]=useState(""),[flag,F]=useState("V");
 const dialog=useRef<HTMLDialogElement>(null);
 const [plate,P]=useState(""),[q,Q]=useState(""),[acts,A]=useState<Act[]>([]),[mode,M]=useState("");
 useEffect(()=>{fetch("actas/eventos.json").then(r=>r.json()).then(setAll).catch(()=>setError(true))},[]);
 useEffect(()=>{if(!fleet[plate]?.count)return;let live=true;
 fetch("actas/"+plate+".json").then(r=>r.json()).then(x=>{if(live)A(x)}).catch(()=>{if(live)M("error")});return()=>{live=false}},[plate]);
 function show(p="",f=""){
 if(p!==plate)A([]);
 P(p);Q(p);M(f);if(!dialog.current?.open)dialog.current?.showModal();
 }
 const period=(y:number)=>year==="todos"||(year==="desde"?y>=2024:y===Number(year));
 const rows=all.filter(([p,y])=>period(y)&&(!org||fleet[p].org===org));
 const count=(f:string)=>rows.filter(x=>matches(x[2],f)).length;
 const mapped=rows.filter(x=>matches(x[2],flag));
 const v=fleet[plate];
 function list(f:string){
 const rank=ranking(rows,f).filter(x=>x.n>1);
 return <><p><b>{fmt(rank.length)} vehículos</b> en dos o más fechas. Elegí una patente para ver las actas.</p>
 {rank.slice(0,5).map(({p,n})=><button key={p} className="line" onClick={()=>show(p,f)}><b>{p}</b><span>{fleet[p].model}<small>{fleet[p].org} · {fleet[p].kind}</small></span><strong>{n} días</strong></button>)}</>
 }
 const amounts=rows.filter(x=>x[5]!=null);
 const trips=new Map<string,Set<string>>();
 for(const [p,y,l,d] of road.outside as [string,number,string,string][]){
 if(!period(y)||(org&&fleet[p].org!==org))continue;
 const k=p+"|"+l;if(!trips.has(k))trips.set(k,new Set());trips.get(k)!.add(d)
 }
 const groups=orgs.filter(o=>!org||o===org).map(o=>{const a=rows.filter(x=>fleet[x[0]].org===o);return {o,a,s:a.filter(x=>x[2].includes("V")).length,r:a.filter(x=>x[2].includes("R")).length}});
 return <main className="report">
 <nav aria-label="Secciones del informe"><a href="#inicio">Multas oficiales</a><a href="#repeticion">Reiteración</a><a href="#noche">Madrugadas</a><a href="#mapa">Mapa</a><a href="#organismos">Organismos</a><button onClick={()=>show()}>Buscar patente</button></nav>
 <header id="inicio"><small>Gobierno de la Ciudad de Buenos Aires · Enero de 2024 a julio de 2026</small>
 <h1>49 vehículos oficiales cruzaron en rojo en más de una fecha</h1>
 <p>Las actas registran 291 cruces en rojo y 10.219 infracciones clasificadas como exceso de velocidad en CABA.</p>
 <p>Un vehículo de Salud acumuló <button onClick={()=>show("AF975NR","RR")}>siete cruces en rojo</button> entre abril de 2025 y marzo de 2026.</p></header>
 <section id="repeticion"><h2>¿Qué vehículos repitieron la misma infracción?</h2>
 <div className="filters"><select aria-label="Período del informe desde esta sección" value={year} onChange={e=>Y(e.target.value)}><option value="desde">Desde enero de 2024</option><option value="todos">2014 a julio de 2026</option>{[2026,2025,2024].map(y=><option key={y} value={y}>{y===2026?"2026 hasta julio":y}</option>)}</select><select aria-label="Organismo" value={org} onChange={e=>O(e.target.value)}><option value="">Todos los organismos</option>{orgs.map(o=><option key={o}>{o}</option>)}</select></div>
 {!all.length?<p>{error?"No se pudieron cargar las actas. Recargá la página.":"Cargando actas…"}</p>:<>
 <small>Los filtros se aplican desde acá a los gráficos y listados siguientes. Las cifras corresponden a CABA salvo donde se indica otra jurisdicción.</small>
 <h3>{fmt(count("R"))} cruces con luz roja</h3>{list("R")}
 <h3>{fmt(count("V"))} actas por velocidad</h3>{list("V")}
 <details><summary>{count("X")} actas por superar los 140 km/h</summary>{rows.filter(x=>x[2].includes("X")).map(([p,,,d],i)=><button key={i} className="line" onClick={()=>show(p,"X")}>{p}<span>{fleet[p].org}</span>{date(d)}</button>)}</details>
 <p>Contamos fechas distintas por patente. Las actas no permiten saber si manejaba la misma persona ni cuándo recibió el organismo cada aviso.</p>
 </>}</section>
 {!!all.length&&<>
 <section id="noche"><h2>¿Quiénes acumulan excesos de velocidad de madrugada?</h2><p>{fmt(count("VN"))} actas los sábados y domingos entre las 0 y las 5.59.</p>{list("VN")}
 <p>El padrón identifica el tipo de vehículo y el organismo. Para conocer el motivo de cada salida hay que consultar las órdenes de servicio y las guardias.</p></section>
 <section ><h2>¿Qué vehículos repiten infracciones fuera de CABA?</h2><p>Las cinco combinaciones de patente y jurisdicción con más días distintos de infracción en el período elegido. El historial incluye todas las fechas.</p>
 {[...trips].filter(x=>x[1].size>1).sort((a,b)=>b[1].size-a[1].size).slice(0,5).map(([k,days])=>{const [p,l]=k.split("|");return <button key={k} className="line" onClick={()=>show(p)}><b>{p}</b><span>{l}<small>{fleet[p].org} · {fleet[p].kind}</small></span><strong>{days.size} días</strong></button>})}
 </section>
 <section id="mapa"><h2>¿Dónde se registraron las infracciones?</h2>
 <select aria-label="Infracciones en el mapa" value={flag} onChange={e=>F(e.target.value)}><option value="V">Velocidad</option><option value="R">Luz roja</option><option value="VN">Velocidad de madrugada en fin de semana</option><option value="X">Más de 140 km/h</option></select>
 <p>{fmt(mapped.filter(x=>x[4]).length)} de {fmt(mapped.length)} actas coinciden por dirección o kilómetro con el <a href={road.source}>registro de cámaras del GCBA</a>. Los círculos más grandes indican más actas.</p>
 <MapView rows={mapped}/><small>Ubicaciones aproximadas. La coincidencia no identifica qué cámara registró cada multa.</small></section>
 <section id="organismos"><h2>¿Qué organismos acumulan más actas por velocidad?</h2>
 <table><thead><tr><th>Organismo</th><th>Velocidad</th><th>Rojo</th><th>Total¹</th></tr></thead><tbody>{groups.sort((a,b)=>b.s-a.s).map(({o,a,s,r})=><tr key={o}><td>{o}</td><td style={{background:'linear-gradient(to right,#f4d4cc '+100*s/Math.max(1,...groups.map(g=>g.s))+'%,transparent 0)'}}>{fmt(s)}</td><td>{fmt(r)}</td><td>{fmt(a.length)}</td></tr>)}</tbody></table>
 <small>¹ Incluye todas las infracciones, también peajes. La asignación surge del padrón de 2025. Se desconoce cuántos kilómetros recorrió cada móvil.</small>
 <h3>Identificación del conductor</h3><p>{fmt(count("I"))} de {fmt(rows.length)} actas mencionan el incumplimiento de identificar al conductor.</p>
 <details><summary>Montos informados</summary><p>$ {fmt(amounts.reduce((a,x)=>a+(x[5]||0),0))} en {fmt(amounts.length)} actas. Otras {fmt(rows.length-amounts.length)} no tienen monto informado. No sabemos quién pagó ni cuánto sigue pendiente.</p></details></section></>}
 <section><h2>Cómo obtuvimos los datos</h2><p>A fines de 2025 pedimos el listado completo de vehículos del GCBA. La primera respuesta omitió las patentes. Las obtuvimos tras reclamar al Órgano Garante y consultamos las multas en Multabot.com.ar.</p>
 <p>De 1.627 patentes, 1.178 tuvieron respuesta en CABA, 74 consultas fallaron y 375 no figuran en el reporte de consultas. Encontramos 49.648 actas en 1.075 vehículos. El informe incluye las visibles al consultar en agosto de 2026, con fechas desde mayo de 2014 hasta julio de 2026.</p>
 <p>Usamos la hora local del acta. Para velocidad tomamos la infracción principal. Para luz roja buscamos la frase «violar luz roja» en todas las descripciones.</p><a href="actas/datos.json.gz" download>Descargar la flota y las actas (JSON comprimido)</a></section>
 <dialog ref={dialog} aria-label="Historial de multas"><form onSubmit={e=>{e.preventDefault();show(q.toUpperCase().replace(/[^A-Z0-9]/g,""))}}><input aria-label="Patente" required placeholder="Patente" value={q} onChange={e=>Q(e.target.value)}/><button>Buscar</button><button type="button" onClick={()=>dialog.current?.close()}>Cerrar</button></form>
 {v?<><h2>{plate}</h2><p>{v.model} · {v.kind}<br/>{v.org}</p>
 {v.status!=="completed"&&<p>{v.status==="failed"?"Falló la consulta en CABA.":"Sin consulta registrada en CABA."}</p>}
 <select aria-label="Actas del vehículo" value={mode} onChange={e=>M(e.target.value)}>{mode==="RR"&&<option value="RR">Luz roja desde 2024</option>}<option value="">Historial completo, todas las jurisdicciones ({v.count})</option>{Object.entries({R:"Luz roja",V:"Velocidad",VN:"Velocidad en madrugadas de fin de semana",X:"Más de 140 km/h"}).map(([k,t])=><option key={k} value={k}>{t} · {year==="desde"?"desde 2024":year}</option>)}</select>
 {mode==="error"?"Error al cargar el historial":acts.filter(([d,,,,f])=>!mode||(mode==="RR"?+d.slice(0,4)>=2024&&f.includes("R"):period(+d.slice(0,4))&&matches(f,mode))).map(([d,l,t,a],i)=><article key={i}><b>{date(d)} · {l}</b><br/>{t}{a!=null?" · $ "+fmt(a):""}</article>)}</>:plate&&<p>La patente no figura en el padrón.</p>}</dialog>
 </main>
}
