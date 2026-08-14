"use client";

import { useMemo, useRef, useState } from "react";
import data from "./data/dashboard-data.json";

const nf = new Intl.NumberFormat("es-AR");
const one = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 1 });
const money = new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS", maximumFractionDigits: 0 });
type Vehicle = (typeof data.vehicles)[number];

function shortMoney(value: number) {
  return value >= 1_000_000_000 ? `$ ${one.format(value / 1_000_000_000)} mil M` : `$ ${one.format(value / 1_000_000)} M`;
}

function fullMinistry(value: string) {
  return value.includes(" - ") ? value.split(" - ")[1] : value;
}

function Kpi({ value, label, note }: { value: number | string; label: string; note: string }) {
  return <article className="kpi-card"><span className="eyebrow">{label}</span><strong>{typeof value === "number" ? nf.format(value) : value}</strong><p>{note}</p></article>;
}

function HorizontalBars({ items }: { items: { name: string; acts: number }[] }) {
  const max = Math.max(...items.map((item) => item.acts));
  return <div className="bar-list">{items.map((item, index) => <div className="bar-row" key={item.name}>
    <div className="bar-label"><span>{item.name}</span><b>{nf.format(item.acts)}</b></div>
    <div className={`bar-track ${data.meta.riskDefinition.includes(item.name) ? "risk" : ""}`}><span style={{ width: `${(item.acts / max) * 100}%`, animationDelay: `${index * 35}ms` }} /></div>
  </div>)}</div>;
}

function FleetBars() {
  const max = Math.max(...data.fleetByMinistry.map((item) => item.vehicles));
  return <div className="fleet-bars">{data.fleetByMinistry.map((item) => <div className="fleet-bar" key={item.ministry}>
    <div className="fleet-bar-label"><span>{item.fullName}</span><b>{nf.format(item.vehicles)} <small>({one.format(item.share)}%)</small></b></div>
    <div className="fleet-bar-track"><span style={{ width: `${100 * item.vehicles / max}%` }} /></div>
    <div className="fleet-bar-note">Antigüedad promedio: {one.format(item.meanAge)} años</div>
  </div>)}</div>;
}

function FleetAgeBoxPlot() {
  const groups = data.fleetAgeByMinistry;
  const width = 920, labelWidth = 310, rightPad = 36, top = 34, rowHeight = 45;
  const maxAge = Math.ceil(Math.max(...groups.flatMap((group) => [group.whiskerMax, ...group.outliers.map((item) => item.age)])) / 10) * 10;
  const height = top + groups.length * rowHeight + 36;
  const x = (age: number) => labelWidth + (age / maxAge) * (width - labelWidth - rightPad);
  const ticks = Array.from({ length: maxAge / 10 + 1 }, (_, index) => index * 10);
  return <div className="chart-scroll"><svg className="boxplot" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Distribución de la antigüedad estimada de la flota por organismo">
    {ticks.map((tick) => <g key={tick}><line x1={x(tick)} x2={x(tick)} y1={top-16} y2={height-26} className="grid-line vertical"/><text x={x(tick)} y={16} textAnchor="middle" className="axis-label">{tick} años</text></g>)}
    {groups.map((group, index) => {
      const y = top + index * rowHeight;
      return <g key={group.ministry}>
        <text x="0" y={y+4} className="box-label">{group.fullName}</text>
        <line x1={x(group.whiskerMin)} x2={x(group.whiskerMax)} y1={y} y2={y} className="whisker"/>
        <line x1={x(group.whiskerMin)} x2={x(group.whiskerMin)} y1={y-6} y2={y+6} className="whisker"/>
        <line x1={x(group.whiskerMax)} x2={x(group.whiskerMax)} y1={y-6} y2={y+6} className="whisker"/>
        <rect x={x(group.q1)} y={y-10} width={Math.max(x(group.q3)-x(group.q1),1)} height="20" className="box"/>
        <line x1={x(group.median)} x2={x(group.median)} y1={y-10} y2={y+10} className="median"/>
        <circle cx={x(group.mean)} cy={y} r="4" className="mean-dot"><title>{group.fullName}: promedio {one.format(group.mean)} años; mediana {one.format(group.median)} años</title></circle>
        {group.outliers.map((vehicle) => <circle key={vehicle.plate} cx={x(vehicle.age)} cy={y} r="3.5" className="outlier-dot"><title>{vehicle.plate} · {vehicle.make} {vehicle.model} · año {vehicle.year} · {vehicle.age} años estimados · {vehicle.ministryFullName}</title></circle>)}
      </g>;
    })}
  </svg></div>;
}

function MonthlyChart() {
  const points = data.monthly;
  const width = 900, height = 240, pad = 24;
  const max = Math.max(...points.map((point) => point.acts));
  const path = points.map((point, index) => {
    const x = pad + (index / (points.length - 1)) * (width - pad * 2);
    const y = height - pad - (point.acts / max) * (height - pad * 2);
    return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  const area = `${path} L${width - pad},${height - pad} L${pad},${height - pad} Z`;
  const ticks = points.filter((_, index) => index % 12 === 0);
  return <div className="chart-scroll"><svg className="line-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Actas vigentes por mes de infracción desde 2020">
    <defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#e95a36" stopOpacity=".38"/><stop offset="1" stopColor="#e95a36" stopOpacity=".03"/></linearGradient></defs>
    {[0.25, 0.5, 0.75, 1].map((tick) => <line key={tick} x1={pad} x2={width-pad} y1={height-pad-tick*(height-pad*2)} y2={height-pad-tick*(height-pad*2)} className="grid-line" />)}
    <path d={area} fill="url(#area)"/><path d={path} className="trend-line"/>
    {ticks.map((tick) => { const index = points.indexOf(tick); const x = pad + (index/(points.length-1))*(width-pad*2); return <text key={tick.month} x={x} y={height-4} textAnchor="middle" className="axis-label">{tick.month.slice(0,4)}</text>; })}
  </svg></div>;
}

function WeekdayChart() {
  const max = Math.max(...data.weekdays.map((item) => item.acts));
  return <div className="weekday-chart" role="img" aria-label="Actas vigentes por día de la semana">
    {data.weekdays.map((item) => <div className={`weekday-column ${item.sortOrder >= 6 ? "weekend" : ""}`} key={item.name}>
      <b>{nf.format(item.acts)}</b>
      <div className="weekday-track"><span style={{ height: `${100 * item.acts / max}%` }} /></div>
      <strong>{item.shortName}</strong><small>{nf.format(item.vehicles)} vehículos</small>
    </div>)}
  </div>;
}

function WeekendMinistryChart() {
  const max = Math.max(...data.weekendByMinistry.map((item) => item.weekendShare));
  return <div className="weekend-bars">{data.weekendByMinistry.map((item) => <div className="weekend-row" key={item.ministry}>
    <div><span>{item.fullName}</span><b>{one.format(item.weekendShare)}%</b></div>
    <div className="weekend-track"><span style={{ width: `${100 * item.weekendShare / max}%` }} /></div>
    <small>{nf.format(item.weekendActs)} actas · {nf.format(item.weekendVehicles)} vehículos</small>
  </div>)}</div>;
}

function formatDay(value: string) {
  return new Intl.DateTimeFormat("es-AR", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(`${value}T12:00:00`));
}

function OutsideJurisdictionBars() {
  const max = Math.max(...data.outsideJurisdictions.map((item) => item.acts));
  return <div className="outside-place-bars">{data.outsideJurisdictions.map((item) => <div className="outside-place-row" key={item.name}>
    <div><span>{item.name}</span><b>{nf.format(item.acts)}</b></div>
    <div className="outside-place-track"><span style={{ width: `${100 * item.acts / max}%` }} /></div>
    <small>{one.format(item.share)}% · {nf.format(item.vehicles)} vehículos{item.distanceKm === null ? " · ubicación demasiado amplia" : ` · aprox. ${one.format(item.distanceKm)} km de CABA`}</small>
  </div>)}</div>;
}

function OutsideMinistries() {
  const max = Math.max(...data.outsideMinistries.map((item) => item.acts));
  return <div className="outside-ministry-list">{data.outsideMinistries.map((item) => <div className="outside-ministry-row" key={item.ministry}>
    <div><span>{item.fullName}</span><b>{nf.format(item.acts)}</b></div>
    <div className="outside-ministry-track"><span style={{ width: `${100 * item.acts / max}%` }} /></div>
    <small>{nf.format(item.vehicles)} vehículos · {one.format(item.fleetCoverage)}% de su flota · {one.format(item.actsPerFleetVehicle)} actas por móvil</small>
  </div>)}</div>;
}

function SpeedTierBars() {
  const max = Math.max(...data.speedTiers.map((item) => item.acts));
  return <div className="speed-tier-bars">{data.speedTiers.map((item) => <div className={`speed-tier-row ${item.severe ? "severe" : ""}`} key={item.key}>
    <div><span>{item.name}</span><b>{nf.format(item.acts)}</b></div>
    <div className="speed-tier-track"><span style={{ width: `${100 * item.acts / max}%` }} /></div>
    <small>{nf.format(item.vehicles)} vehículos{item.severe ? " · tramo considerado grave en este informe" : ""}</small>
  </div>)}</div>;
}

function RedLightMinistryBars() {
  const max = Math.max(...data.redLightMinistries.map((item) => item.acts));
  return <div className="red-light-ministry-bars">{data.redLightMinistries.map((item) => <div className="red-light-ministry-row" key={item.ministry}>
    <div><span>{item.fullName}</span><b>{nf.format(item.acts)}</b></div>
    <div className="red-light-ministry-track"><span style={{ width: `${100 * item.acts / max}%` }} /></div>
    <small>{one.format(item.share)}% · {nf.format(item.vehicles)} vehículos</small>
  </div>)}</div>;
}

function RiskScatter({ vehicles }: { vehicles: Vehicle[] }) {
  const width = 900, height = 410, padX = 58, padY = 34;
  const maxActs = Math.max(...vehicles.map((vehicle) => vehicle.acts), 1);
  const x = (acts: number) => padX + (Math.log10(acts + 1) / Math.log10(maxActs + 1)) * (width - padX * 2);
  const y = (share: number) => height - padY - (share / 100) * (height - padY * 2);
  const labels = [...vehicles].sort((a,b) => (b.acts*b.riskShare)-(a.acts*a.riskShare)).slice(0,6);
  return <div className="chart-scroll"><svg className="scatter" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Vehículos según cantidad de actas y proporción de actas de riesgo">
    {[0,25,50,75,100].map((tick) => <g key={tick}><line x1={padX} x2={width-padX} y1={y(tick)} y2={y(tick)} className="grid-line"/><text x={padX-10} y={y(tick)+4} textAnchor="end" className="axis-label">{tick}%</text></g>)}
    {[1,10,100,1000].filter(t => t <= maxActs).map((tick) => <g key={tick}><line x1={x(tick)} x2={x(tick)} y1={padY} y2={height-padY} className="grid-line vertical"/><text x={x(tick)} y={height-8} textAnchor="middle" className="axis-label">{tick}</text></g>)}
    {vehicles.map((vehicle) => <circle key={vehicle.plate} cx={x(vehicle.acts)} cy={y(vehicle.riskShare)} r={Math.min(4+Math.sqrt(vehicle.newActs)*.6,13)} className={`scatter-dot ${vehicle.riskShare >= 50 ? "high-risk" : ""}`}><title>{vehicle.plate} · {vehicle.make} {vehicle.model} ({vehicle.year ?? "año sin informar"}) · {fullMinistry(vehicle.ministry)} · {nf.format(vehicle.acts)} actas · {one.format(vehicle.riskShare)}% con conductas de riesgo · {nf.format(vehicle.newActs)} nuevas</title></circle>)}
    {labels.map((vehicle,index) => <text key={vehicle.plate} x={x(vehicle.acts)+8} y={y(vehicle.riskShare)+(index%2?12:-7)} className="point-label">{vehicle.plate}</text>)}
    <text x={width/2} y={height-1} textAnchor="middle" className="axis-title">Cantidad de actas (escala logarítmica)</text>
    <text x="14" y={height/2} textAnchor="middle" transform={`rotate(-90 14 ${height/2})`} className="axis-title">Proporción con conductas de riesgo</text>
  </svg></div>;
}

function AmountBars({ items }: { items: { name: string; amount: number; acts: number; coverageShare: number }[] }) {
  const max = Math.max(...items.map((item) => item.amount));
  return <div className="amount-bars">{items.map((item) => <div className="amount-row" key={item.name}>
    <div><span>{item.name}</span><b>{shortMoney(item.amount)}</b></div>
    <div className="amount-track"><span style={{ width: `${100 * item.amount / max}%` }} /></div>
    <small>{nf.format(item.acts)} actas · monto disponible en {one.format(item.coverageShare)}%</small>
  </div>)}</div>;
}

function AmountScatter() {
  const items = data.amountByMinistry;
  const width = 900, height = 430, padX = 70, padY = 42;
  const maxActs = Math.max(...items.map((item) => item.acts));
  const maxAmount = Math.max(...items.map((item) => item.amount));
  const x = (acts: number) => padX + (acts / maxActs) * (width - padX * 2);
  const y = (amount: number) => height - padY - (amount / maxAmount) * (height - padY * 2);
  const ticks = [0, .25, .5, .75, 1];
  return <div className="chart-scroll"><svg className="amount-scatter" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Organismos según cantidad de actas y monto informado">
    {ticks.map((tick) => <g key={`y-${tick}`}><line x1={padX} x2={width-padX} y1={y(maxAmount*tick)} y2={y(maxAmount*tick)} className="grid-line"/><text x={padX-10} y={y(maxAmount*tick)+4} textAnchor="end" className="axis-label">{shortMoney(maxAmount*tick)}</text></g>)}
    {ticks.map((tick) => <g key={`x-${tick}`}><line x1={x(maxActs*tick)} x2={x(maxActs*tick)} y1={padY} y2={height-padY} className="grid-line vertical"/><text x={x(maxActs*tick)} y={height-13} textAnchor="middle" className="axis-label">{nf.format(Math.round(maxActs*tick))}</text></g>)}
    {items.map((item, index) => <g key={item.ministry}><circle cx={x(item.acts)} cy={y(item.amount)} r={7 + item.amountShare / 5} className={`amount-dot tone-${index % 5}`}><title>{item.fullName} · {nf.format(item.acts)} actas · {money.format(item.amount)} informados · cobertura {one.format(item.coverageShare)}%</title></circle><text x={x(item.acts)+10} y={y(item.amount)-9} className="point-label amount-label">{item.ministry.split(" - ")[0]}</text></g>)}
    <text x={width/2} y={height-1} textAnchor="middle" className="axis-title">Cantidad de actas vigentes</text>
    <text x="15" y={height/2} textAnchor="middle" transform={`rotate(-90 15 ${height/2})`} className="axis-title">Monto informado</text>
  </svg></div>;
}

export default function Home() {
  const [ministry, setMinistry] = useState("Todos");
  const [groupMode, setGroupMode] = useState<"primary" | "detected">("primary");
  const findingsRef = useRef<HTMLDivElement>(null);
  const ministries = data.ministries.map((item) => item.ministry);
  const vehicles = useMemo(() => ministry === "Todos" ? data.vehicles : data.vehicles.filter((item) => item.ministry === ministry), [ministry]);
  const groupItems = groupMode === "primary" ? data.primaryGroups : data.detectedGroups.map((item) => ({ name: item.name, acts: item.acts, vehicles: 0 }));
  const totalVisible = vehicles.reduce((sum, vehicle) => sum + vehicle.acts, 0);
  const riskVisible = vehicles.reduce((sum, vehicle) => sum + vehicle.riskActs, 0);
  const newVisible = vehicles.reduce((sum, vehicle) => sum + vehicle.newActs, 0);
  const topVehicles = [...vehicles].slice(0,10);
  const top10Share = 100*vehicles.slice(0,10).reduce((sum,v) => sum+v.acts,0)/Math.max(totalVisible,1);
  const topGroup = data.primaryGroups[0];
  const evolutionCaba = Object.fromEntries(data.evolution.filter(item => item.universe === "caba_principal").map(item => [item.status,item.acts]));
  const unusuallyOldModelYear = 2026 - data.fleetAgeOverall.whiskerMax - 1;
  const moveFindings = (direction: -1 | 1) => findingsRef.current?.scrollBy({ left: direction * 330, behavior: "smooth" });

  return <main>
    <nav className="site-nav" aria-label="Secciones del informe">
      <a className="site-brand" href="#inicio"><span className="brand-mark">MO</span><span>Multas oficiales</span></a>
      <div className="nav-links">
        <a href="#flota">Flota</a><a href="#infracciones">Infracciones</a><a href="#velocidad">Velocidad</a><a href="#semaforos">Semáforos</a><a href="#ranking">Top 10</a><a href="#montos">Montos</a><a href="#tiempo">Cuándo</a><a href="#fuera-caba">Fuera de CABA</a><a href="#hallazgos">Hallazgos</a>
      </div>
      <span className="status"><i /> corte actual</span>
    </nav>
    <header className="hero" id="inicio">
      <div className="hero-grid"><div><span className="kicker">Informe preliminar · CABA</span><h1>¿Qué cuentan las multas de los vehículos oficiales?</h1><p className="lede">Resultados iniciales para revisar patrones, comparar organismos y decidir qué hallazgos requieren un análisis más profundo.</p></div>
      <div className="hero-note"><span>Lectura editorial</span><strong>{one.format(100*data.kpis.currentCabaVehicles/data.kpis.fleetVehicles)}%</strong><p>de la flota tiene al menos un acta vigente en CABA.</p></div></div>
    </header>

    <section className="dashboard-section fleet-overview anchor-section" id="flota">
      <div className="chapter-heading"><span>Flota total</span><h2>Panorama de los vehículos oficiales</h2></div>
      <p className="chapter-note">Composición completa del padrón, independientemente de que cada vehículo tenga o no multas.</p>
      <div className="fleet-summary">
        <Kpi value={data.fleetAgeOverall.vehicles} label="Vehículos registrados" note="todos con año de modelo informado"/>
        <Kpi value={`${one.format(data.fleetAgeOverall.mean)} años`} label="Antigüedad promedio" note={`mediana: ${one.format(data.fleetAgeOverall.median)} años`}/>
        <Kpi value={data.fleetAgeOverall.outliers.length} label="Vehículos excepcionalmente antiguos" note={`modelos ${unusuallyOldModelYear} o anteriores`}/>
      </div>
      <article className="fleet-block"><h3>Distribución por organismo</h3><p>El largo de la barra representa cantidad de vehículos; el porcentaje refiere al total de la flota.</p><FleetBars/></article>
      <article className="fleet-block"><div className="boxplot-heading"><div><h3>Antigüedad y vehículos excepcionalmente antiguos</h3><p>Caja: 50% central · línea: mediana · punto azul: promedio · puntos rojos: vehículos mucho más antiguos que el resto de su organismo.</p></div></div><FleetAgeBoxPlot/><div className="method-note">{data.meta.fleetAgeCaveat}</div></article>
    </section>

    <section className="dashboard-section chapter-heading fines-heading anchor-section" id="infracciones"><span>Infracciones</span><h2>Panorama de las actas vigentes</h2></section>

    <section className="filter-strip"><label htmlFor="ministry">Filtrar vehículos por organismo</label><select id="ministry" value={ministry} onChange={(event) => setMinistry(event.target.value)}><option>Todos</option>{ministries.map((item) => <option key={item} value={item}>{fullMinistry(item)}</option>)}</select><div className="filter-result"><b>{nf.format(vehicles.length)}</b> vehículos · <b>{nf.format(totalVisible)}</b> actas</div></section>

    <section className="dashboard-section kpis"><Kpi value={data.kpis.currentCabaActs} label="Actas vigentes" note="Corte actual, solo CABA"/><Kpi value={data.kpis.currentCabaVehicles} label="Vehículos alcanzados" note={`sobre una flota de ${nf.format(data.kpis.fleetVehicles)}`}/><Kpi value={data.kpis.newCabaActs} label="Actas nuevas" note="aparecen entre ambos cortes"/><Kpi value={data.kpis.noLongerVisibleCabaActs} label="Ya no visibles" note="no implica pago o anulación"/></section>

    <section className="dashboard-section insight-row"><article><span>01</span><p><b>{topGroup.name}</b> representa {one.format(100*topGroup.acts/data.kpis.currentCabaActs)}% de las actas vigentes.</p></article><article><span>02</span><p>Los 10 vehículos con más actas concentran <b>{one.format(top10Share)}%</b>{ministry === "Todos" ? " del total" : " del organismo seleccionado"}.</p></article><article><span>03</span><p><b>{one.format(100*riskVisible/Math.max(totalVisible,1))}%</b> contiene alguna conducta del conjunto de riesgo exploratorio.</p></article></section>

    <section className="dashboard-section two-columns"><article className="panel"><div className="panel-heading"><div><span className="section-number">01</span><h2>¿Qué infracciones se repiten?</h2></div><div className="segmented"><button className={groupMode === "primary" ? "active" : ""} onClick={() => setGroupMode("primary")}>Grupo principal</button><button className={groupMode === "detected" ? "active" : ""} onClick={() => setGroupMode("detected")}>Todas las imputaciones</button></div></div><p className="panel-note">{groupMode === "primary" ? "Cada acta se cuenta una sola vez." : "Una misma acta puede aparecer en más de un grupo; sirve para ver conductas concurrentes."} En rojo, grupos incluidos en el indicador de riesgo.</p><HorizontalBars items={groupItems.slice(0,10)}/></article>
      <article className="panel evolution-panel"><div className="panel-heading"><div><span className="section-number">02</span><h2>¿Qué cambió entre cortes?</h2></div></div><p className="panel-note">La ausencia en el segundo corte no permite distinguir pago, anulación u otra causa.</p><div className="flow"><div><span>Persisten</span><strong>{nf.format(evolutionCaba.persiste ?? 0)}</strong><i className="steady"/></div><div><span>Nuevas</span><strong>{nf.format(evolutionCaba.nueva ?? 0)}</strong><i className="up"/></div><div><span>Ya no visibles</span><strong>{nf.format(evolutionCaba.ya_no_visible ?? 0)}</strong><i className="down"/></div></div><div className="outside-box"><span>Universo aparte</span><strong>{nf.format(data.kpis.currentOutsideActs)} actas fuera de CABA</strong><p>Se muestran como dato exploratorio porque la cobertura entre cortes no es suficientemente estable.</p></div></article>
    </section>

    <section className="dashboard-section chapter-heading speed-heading anchor-section" id="velocidad"><span>Velocidades</span><h2>Cuánto se excedieron los vehículos oficiales</h2><p className="chapter-note">La descripción original permite distinguir tramos de exceso de velocidad. Este apartado usa el corte actual de CABA y cuenta cada acta una sola vez.</p><div className="speed-kpis"><Kpi value={data.speedSummary.acts} label="Actas por velocidad" note={`${nf.format(data.speedSummary.vehicles)} vehículos`}/><Kpi value={data.speedSummary.severeActs} label="Tramos graves" note={`${one.format(data.speedSummary.severeShare)}% de las actas por velocidad`}/><Kpi value={data.speedSummary.over140Acts} label="Más de 140 km/h" note={`${data.speedSummary.over140Vehicles} vehículos involucrados`}/></div></section>

    <section className="dashboard-section panel wide speed-panel"><div className="panel-heading"><div><span className="section-number">V1</span><h2>Los tramos de velocidad</h2></div></div><p className="panel-note">Se destacan en rojo las actas que superan el límite en más de 30% y las que registran más de 140 km/h.</p><SpeedTierBars/><div className="severe-speed-callouts"><article><span>Más de 30% y hasta 140 km/h</span><strong>{nf.format(data.speedSummary.overThirtyActs)}</strong><p>actas vigentes</p></article><article><span>Más de 140 km/h</span><strong>{nf.format(data.speedSummary.over140Acts)}</strong><p>actas vigentes</p></article></div><div className="method-note"><b>Criterio.</b> {data.meta.speedCaveat}</div></section>

    <section className="dashboard-section panel wide speed-panel over140-panel"><div className="panel-heading"><div><span className="section-number">V2</span><h2>Los vehículos con actas por más de 140 km/h</h2></div></div><p className="panel-note">Son <b>{nf.format(data.speedSummary.over140Acts)} actas</b> correspondientes a <b>{nf.format(data.speedSummary.over140Vehicles)} vehículos</b>. Se agrupan por patente y se muestran las fechas registradas.</p><div className="over140-list">{data.over140Vehicles.map((item, index) => <article key={item.plate}><span>{String(index + 1).padStart(2, "0")}</span><div><b>{item.plate}</b><small>{item.make} {item.model} · {item.year ?? "año s/d"}</small><small>{item.ministryFullName}</small></div><div className="over140-dates">{item.dates.map((date) => <time key={date} dateTime={date}>{formatDay(date)}</time>)}</div><strong>{item.acts}<small> {item.acts === 1 ? "acta" : "actas"}</small></strong></article>)}</div></section>

    <section className="dashboard-section chapter-heading red-light-heading anchor-section" id="semaforos"><span>Semáforos en rojo</span><h2>Vehículos oficiales que cruzaron con luz roja</h2><p className="chapter-note">El recorte incluye solamente las actas cuya descripción dice “Violar Luz Roja”. No suma cruces ferroviarios ni otras conductas agrupadas bajo semáforos.</p><div className="red-light-kpis"><Kpi value={data.redLightSummary.acts} label="Actas por luz roja" note={`${nf.format(data.redLightSummary.vehicles)} vehículos`}/><Kpi value={data.redLightSummary.repeatVehicles} label="Vehículos reincidentes" note="tienen dos actas o más"/><Kpi value={data.redLightSummary.repeatActs} label="Actas de reincidentes" note={`${one.format(data.redLightSummary.repeatShare)}% de los casos`}/></div><div className="method-note"><b>Criterio.</b> {data.meta.redLightCaveat}</div></section>

    <section className="dashboard-section panel wide red-light-panel"><div className="panel-heading"><div><span className="section-number">S1</span><h2>Qué organismos concentran los cruces en rojo</h2></div></div><p className="panel-note">Se muestran cantidad de actas, participación sobre el total y vehículos involucrados. El volumen no está ajustado por el tamaño de cada flota.</p><RedLightMinistryBars/></section>

    <section className="dashboard-section panel wide red-light-panel"><div className="panel-heading"><div><span className="section-number">S2</span><h2>Vehículos con más actas por luz roja</h2></div></div><p className="panel-note">Los 15 primeros del ranking. El máximo observado es de <b>{nf.format(data.redLightSummary.maxActs)} actas</b> para un mismo vehículo.</p><div className="over140-list red-light-list">{data.redLightVehicles.map((item, index) => <article key={item.plate}><span>{String(index + 1).padStart(2, "0")}</span><div><b>{item.plate}</b><small>{item.make} {item.model} · {item.year ?? "año s/d"}</small><small>{item.ministryFullName}</small></div><div className="over140-dates">{item.dates.map((date) => <time key={date} dateTime={date}>{formatDay(date)}</time>)}</div><strong>{item.acts}<small> actas</small></strong></article>)}</div></section>

    <section className="dashboard-section panel wide"><div className="panel-heading"><div><span className="section-number">03</span><h2>Mapa de riesgo por vehículo</h2></div><div className="legend"><i/> tamaño = actas nuevas · rojo = 50% o más de riesgo</div></div><p className="panel-note">Arriba: mayor proporción de actas con conductas de riesgo. A la derecha: más actas. Pasá el cursor por cada punto.</p><RiskScatter vehicles={vehicles}/><div className="method-note"><b>Indicador provisional.</b> {data.meta.riskCaveat}</div></section>

    <section className="dashboard-section panel wide"><div className="panel-heading"><div><span className="section-number">04</span><h2>Organismos: volumen y tasa</h2></div></div><p className="panel-note">La tasa por vehículo de flota evita premiar o castigar automáticamente a los organismos más grandes. Tocá un organismo para aplicar el filtro. Autoridades según padrón 2025.</p><div className="ministry-table"><div className="table-head"><span>Organismo</span><span>Actas</span><span>Por vehículo</span><span>% riesgo</span></div>{data.ministries.map((item) => <button key={item.ministry} onClick={() => setMinistry(item.ministry)} className={ministry === item.ministry ? "selected" : ""}><span><b>{item.fullName}</b><small>{item.fleetVehicles} móviles</small><small className="authority">A cargo: {item.authority.name} ({item.authority.role})</small></span><span>{nf.format(item.acts)}</span><span>{one.format(item.actsPerFleetVehicle)}</span><span>{one.format(item.riskShare)}%</span></button>)}</div><p className="source-note">{data.meta.authoritiesCaveat}</p></section>

    <section className="dashboard-section vehicle-ranking anchor-section" id="ranking"><div className="ranking-heading"><div><span>Top 10 · filtro activo</span><h2>Los autos con más multas</h2><p>Diez fichas para comparar volumen, novedades y peso de las conductas de riesgo.</p></div><strong>{one.format(top10Share)}%<small> de las actas visibles</small></strong></div><div className="vehicle-card-grid">{topVehicles.map((vehicle, index) => <article className={`vehicle-card ${vehicle.riskShare >= 50 ? "high-risk" : ""}`} key={vehicle.plate}><div className="vehicle-card-top"><span>{String(index + 1).padStart(2, "0")}</span><em>{vehicle.riskShare >= 50 ? "riesgo alto" : "seguimiento"}</em></div><h3>{vehicle.plate}</h3><p>{vehicle.make} {vehicle.model} · {vehicle.year ?? "año s/d"}</p><small>{fullMinistry(vehicle.ministry)}</small><div className="vehicle-stats"><div><strong>{nf.format(vehicle.acts)}</strong><span>actas</span></div><div><strong>{nf.format(vehicle.newActs)}</strong><span>nuevas</span></div><div><strong>{one.format(vehicle.riskShare)}%</strong><span>riesgo</span></div></div></article>)}</div></section>

    <section className="dashboard-section chapter-heading amount-heading anchor-section" id="montos"><span>Montos</span><h2>La dimensión económica de las multas</h2><p className="chapter-note">Una estimación nominal basada únicamente en los importes informados para las actas vigentes en CABA. La cobertura incompleta exige leerla como un piso, no como una deuda definitiva.</p><div className="amount-kpis"><Kpi value={shortMoney(data.amountSummary.amount)} label="Monto informado" note={`${nf.format(data.amountSummary.actsWithAmount)} actas con importe`}/><Kpi value={`${one.format(data.amountSummary.coverageShare)}%`} label="Cobertura monetaria" note={`${nf.format(data.amountSummary.actsWithoutAmount)} actas sin monto`}/><Kpi value={money.format(data.amountSummary.averageAmount)} label="Promedio por acta informada" note="sin actualizar ni sumar intereses"/></div><div className="method-note"><b>Alcance.</b> {data.meta.amountCaveat}</div></section>

    <section className="dashboard-section two-columns amount-columns"><article className="panel"><div className="panel-heading"><div><span className="section-number">$1</span><h2>Cuánto acumula cada organismo</h2></div></div><p className="panel-note">Suma de importes disponibles. El porcentaje de cobertura permite comparar cuánto del universo tiene monto informado.</p><AmountBars items={data.amountByMinistry.map((item) => ({ ...item, name: item.fullName }))}/></article><article className="panel"><div className="panel-heading"><div><span className="section-number">$2</span><h2>Qué infracciones explican el monto</h2></div></div><p className="panel-note">Cada acta se asigna una sola vez a su grupo principal, evitando duplicar importes.</p><AmountBars items={data.amountByGroup}/></article></section>

    <section className="dashboard-section panel wide amount-panel"><div className="panel-heading"><div><span className="section-number">$3</span><h2>Más multas, más monto</h2></div><span className="legend"><i className="amount-key"/> tamaño = participación en el monto</span></div><p className="panel-note">Cada punto es un organismo. Hacia la derecha aumenta la cantidad de actas; hacia arriba, la suma nominal informada.</p><AmountScatter/><div className="method-note">El gráfico muestra volumen, no capacidad presupuestaria ni gravedad jurídica. Pasá el cursor por los puntos para ver valores y cobertura.</div></section>

    <section className="dashboard-section panel wide"><div className="panel-heading"><div><span className="section-number">06</span><h2>Cuándo ocurrieron las actas que siguen vigentes</h2></div><span className="legend">2020—2026</span></div><p className="panel-note">Es fecha de infracción, no fecha de consulta. Los meses recientes pueden estar incompletos.</p><MonthlyChart/></section>

    <section className="dashboard-section chapter-heading temporal-heading anchor-section" id="tiempo"><span>Patrones temporales</span><h2>Qué días concentran más actas</h2><p className="chapter-note">La fecha permite comparar días hábiles y fines de semana. La hora real, en cambio, no está disponible en la fuente.</p></section>

    <section className="dashboard-section panel wide temporal-panel"><div className="panel-heading"><div><span className="section-number">07</span><h2>Actas por día de la semana</h2></div><span className="legend"><i className="weekend-key"/> sábado y domingo</span></div><p className="panel-note">Conteo de las actas que siguen vigentes, según su fecha de infracción.</p><WeekdayChart/><div className="temporal-callout"><strong>{nf.format(data.temporalSummary.weekendActs)}</strong><span>actas de fin de semana</span><b>{one.format(data.temporalSummary.weekendShare)}% del total · {nf.format(data.temporalSummary.weekendVehicles)} vehículos</b></div><div className="method-note">{data.meta.dayCaveat}</div></section>

    <section className="dashboard-section panel wide temporal-panel"><div className="panel-heading"><div><span className="section-number">08</span><h2>Qué organismos tienen más peso de fin de semana</h2></div></div><p className="panel-note">El porcentaje compara las actas de sábado y domingo con todas las actas de cada organismo. También se informa el volumen para no sobredimensionar organismos pequeños.</p><WeekendMinistryChart/></section>

    <section className="dashboard-section panel wide repeated-days"><div className="panel-heading"><div><span className="section-number">09</span><h2>Vehículos con varias actas en una misma fecha</h2></div></div><p className="panel-note"><b>{nf.format(data.repeatedDaySummary.vehicles)} vehículos</b> acumulan más de un acta en al menos un día. Son {nf.format(data.repeatedDaySummary.vehicleDays)} combinaciones de vehículo y fecha, con {nf.format(data.repeatedDaySummary.acts)} actas en total.</p><div className="repeated-days-list">{data.repeatedVehicleDays.map((item, index) => <article key={`${item.plate}-${item.day}`} title={`${item.plate} · ${item.make} ${item.model} (${item.year ?? "año sin informar"}) · ${item.ministryFullName}`}><span>{String(index + 1).padStart(2, "0")}</span><div><b>{item.plate}</b><small>{item.make} {item.model} · {item.year ?? "año s/d"}</small><small>{item.ministryFullName}</small></div><time dateTime={item.day}>{formatDay(item.day)}</time><strong>{item.acts}<small> actas</small></strong></article>)}</div><div className="method-note"><b>Lectura prudente.</b> Son actas distintas asignadas al mismo vehículo y fecha. Sin hora real ni recorrido no puede saberse si corresponden a un único episodio, a varios desplazamientos o a infracciones automatizadas sucesivas.</div></section>

    <section className="dashboard-section time-warning"><span>Dato ausente</span><strong>No es posible analizar horarios</strong><p>{data.meta.timeCaveat}</p></section>

    <section className="dashboard-section chapter-heading outside-heading anchor-section" id="fuera-caba"><span>Fuera de CABA</span><h2>Vehículos porteños, infracciones bonaerenses</h2><p className="chapter-note">Un universo separado y exploratorio para observar dónde aparecen vehículos oficiales fuera de la jurisdicción porteña.</p><div className="outside-kpis"><Kpi value={data.outsideSummary.acts} label="Actas vigentes" note="fuera de CABA"/><Kpi value={data.outsideSummary.vehicles} label="Vehículos" note={`de ${nf.format(data.kpis.fleetVehicles)} en la flota`}/><Kpi value={data.outsideSummary.jurisdictions} label="Jurisdicciones" note="todas en Buenos Aires"/></div><div className="method-note"><b>Alcance.</b> {data.meta.outsideCaveat}</div></section>

    <section className="dashboard-section panel wide outside-panel"><div className="panel-heading"><div><span className="section-number">10</span><h2>Dónde aparecen las actas</h2></div></div><p className="panel-note">Lomas de Zamora y Lanús dominan el registro. La distancia es una aproximación entre centroides, no el punto exacto de cada infracción.</p><OutsideJurisdictionBars/><div className="farthest-callout"><span>Jurisdicción identificable más distante</span><strong>{data.outsideSummary.farthestJurisdiction.name}</strong><b>≈ {one.format(data.outsideSummary.farthestJurisdiction.distanceKm ?? 0)} km</b><p>{nf.format(data.outsideSummary.farthestJurisdiction.acts)} actas de {nf.format(data.outsideSummary.farthestJurisdiction.vehicles)} vehículo.</p></div><div className="method-note">{data.meta.distanceCaveat} <a href={data.meta.georefSource} target="_blank" rel="noreferrer">Fuente geográfica oficial</a>.</div></section>

    <section className="dashboard-section panel wide outside-panel"><div className="panel-heading"><div><span className="section-number">11</span><h2>Qué tipo de infracciones son</h2></div></div><p className="panel-note"><b>{one.format(data.outsideSummary.riskShare)}%</b> pertenece al conjunto exploratorio de riesgo. Cada acta se cuenta una sola vez según su grupo principal.</p><HorizontalBars items={data.outsideGroups}/></section>

    <section className="dashboard-section panel wide outside-panel"><div className="panel-heading"><div><span className="section-number">12</span><h2>Qué organismos concentran las actas externas</h2></div></div><p className="panel-note">Se muestran volumen, vehículos alcanzados y tasa sobre la flota completa de cada organismo.</p><OutsideMinistries/></section>

    <section className="dashboard-section panel wide outside-panel outside-vehicles"><div className="panel-heading"><div><span className="section-number">13</span><h2>Vehículos que más aparecen fuera de CABA</h2></div></div><div className="outside-vehicle-list">{data.outsideVehicles.map((item, index) => <article key={item.plate} title={`${item.plate} · ${item.make} ${item.model} (${item.year ?? "año sin informar"}) · ${item.ministryFullName}`}><span>{String(index + 1).padStart(2, "0")}</span><div><b>{item.plate}</b><small>{item.make} {item.model} · {item.year ?? "año s/d"}</small><small>{item.ministryFullName}</small></div><strong>{nf.format(item.acts)}<small> actas</small></strong><em>{item.jurisdictions} jurisdicci{item.jurisdictions === 1 ? "ón" : "ones"}</em></article>)}</div></section>

    <section className="findings-section anchor-section" id="hallazgos" aria-labelledby="findings-title">
      <div className="findings-heading"><div><span>Cierre rápido</span><h2 id="findings-title">Hallazgos para llevar</h2><p>Números cortos para abrir preguntas y orientar la investigación.</p></div><div className="findings-controls"><button type="button" onClick={() => moveFindings(-1)} aria-label="Ver hallazgos anteriores">←</button><button type="button" onClick={() => moveFindings(1)} aria-label="Ver hallazgos siguientes">→</button></div></div>
      <div className="findings-carousel" ref={findingsRef} tabIndex={0} aria-label="Carrusel de hallazgos">
        {data.findings.map((finding, index) => <article className={`finding-card ${finding.tone}`} key={finding.title}>
          <span className="finding-index">{String(index + 1).padStart(2, "0")}</span>
          <h3>{finding.title}</h3>
          <div className="finding-number">{Number.isInteger(finding.number) ? nf.format(finding.number) : one.format(finding.number)}<small>{finding.unit}</small></div>
          <p className="finding-data">{finding.data}</p>
          <p className="finding-text"><b>Hallazgo.</b> {finding.finding}</p>
        </article>)}
      </div>
    </section>

    <footer><div><b>Multas oficiales</b><p>Informe preliminar para decidir enfoques, métricas y visualizaciones finales.</p></div><div><b>Criterio</b><p>La unidad principal es el acta. Las imputaciones múltiples se analizan aparte y los montos no se duplican.</p></div><div><b>Filtro activo</b><p>{ministry === "Todos" ? "Toda la flota oficial" : fullMinistry(ministry)} · {nf.format(newVisible)} actas nuevas.</p></div></footer>
  </main>;
}
