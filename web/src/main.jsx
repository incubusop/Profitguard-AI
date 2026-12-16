import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

const fmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });
const money = value => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(value ?? 0);
const compact = value => new Intl.NumberFormat('en-IN', { notation: 'compact', maximumFractionDigits: 1 }).format(value ?? 0);
const dateLabel = value => new Date(`${value}T00:00:00Z`).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', timeZone: 'UTC' });

function Icon({ name, size = 18 }) {
  const props = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true };
  const paths = {
    shield: <><path d="M12 3 20 6v5c0 5-3.4 8.2-8 10-4.6-1.8-8-5-8-10V6z"/><path d="m8.5 12 2.2 2.2 4.8-5"/></>,
    grid: <><rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="5" rx="2"/><rect x="13" y="10" width="8" height="11" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/></>,
    pulse: <><path d="M3 12h4l3-8 4 16 3-8h4"/></>,
    box: <><path d="m12 3 9 5-9 5-9-5z"/><path d="M3 8v8l9 5 9-5V8M12 13v8"/></>,
    upload: <><path d="M12 16V4m-5 5 5-5 5 5"/><path d="M4 16v4h16v-4"/></>,
    arrow: <><path d="M5 12h14m-6-6 6 6-6 6"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    check: <path d="m5 12 4 4L19 6"/>,
    search: <><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4.5 4.5"/></>,
  };
  return <svg {...props}>{paths[name]}</svg>;
}

function AreaChart({ data, field, color = '#2f7067' }) {
  const W = 700, H = 220, left = 8, right = 8, top = 15, bottom = 28;
  const values = data.map(row => Number(row[field]) || 0);
  const max = Math.max(...values, 1), min = Math.min(...values, 0);
  const points = values.map((v, i) => `${left + i * ((W - left - right) / Math.max(values.length - 1, 1))},${top + (max - v) * ((H - top - bottom) / (max - min || 1))}`).join(' ');
  const fill = `${left},${H - bottom} ${points} ${W - right},${H - bottom}`;
  return <div className="chart-wrap"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Daily gross sales proxy chart" className="area-chart">
    {[0, 1, 2, 3].map(i => <line key={i} x1={left} x2={W - right} y1={top + i * ((H - top - bottom) / 3)} y2={top + i * ((H - top - bottom) / 3)} className="gridline"/>)}
    <polygon points={fill} fill={`${color}18`} />
    <polyline points={points} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
    <text x={left} y={H - 5}>{data.length ? dateLabel(data[0].day) : ''}</text><text x={W - right} y={H - 5} textAnchor="end">{data.length ? dateLabel(data.at(-1).day) : ''}</text>
  </svg></div>;
}

function Bars({ rows, field, labelField = 'product_id' }) {
  const max = Math.max(...rows.map(x => Number(x[field]) || 0), 1);
  return <div className="bars">{rows.map((row, i) => <div className="bar-row" key={`${row[labelField]}-${i}`}>
    <span className="bar-label" title={row.description || row[labelField]}>{row.description || row[labelField]}</span>
    <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.max(2, (row[field] / max) * 100)}%`, animationDelay: `${i * 35}ms` }} /></div>
    <span className="bar-value">{fmt.format(row[field] || 0)}</span>
  </div>)}</div>;
}

function Metric({ title, value, delta, detail, icon, tone = '' }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}><Icon name={icon} size={17}/></div><div className="metric-label">{title}</div><div className="metric-value">{value}</div><div className="metric-bottom"><span className="metric-detail">{detail}</span>{delta && <span className="metric-delta">{delta}</span>}</div></article>;
}

function App() {
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('Overview');
  const [query, setQuery] = useState('');
  const [fileName, setFileName] = useState('');

  async function loadDemo() {
    setBusy(true); setError(''); setFileName('');
    try { const r = await fetch('/api/demo'); const body = await r.json(); if (!r.ok) throw new Error(body.error); setResult(body); }
    catch (e) { setError(e.message || 'Unable to load the sample data.'); }
    finally { setBusy(false); }
  }
  useEffect(() => { loadDemo(); }, []);

  async function uploadFile(file) {
    if (!file) return;
    setBusy(true); setError(''); setFileName(file.name);
    try {
      const form = new FormData(); form.append('file', file);
      const r = await fetch('/api/analyze', { method: 'POST', body: form }); const body = await r.json();
      if (!r.ok) throw new Error(body.error); setResult(body);
    } catch (e) { setError(e.message || 'Unable to analyze this file.'); }
    finally { setBusy(false); }
  }

  const filteredAnomalies = useMemo(() => (result?.anomalies || []).filter(row => `${row.product_id} ${row.description || ''} ${row.anomaly_reason || ''}`.toLowerCase().includes(query.toLowerCase())), [result, query]);
  const metric = result?.metrics;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Icon name="shield" size={22}/></div><div><strong>ProfitGuard</strong><small>RETAIL INTELLIGENCE</small></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <div className="workspace-pill"><span className="workspace-dot"/> Retail operations <span className="chevron">⌄</span></div>
      <nav className="side-nav" aria-label="Main navigation">
        {[['Overview','grid'],['Signals','pulse'],['Products','box']].map(([name, icon]) => <button key={name} className={`nav-item ${tab === name ? 'active' : ''}`} onClick={() => setTab(name)}><Icon name={icon}/>{name}{name === 'Signals' && result?.anomaly_count > 0 && <span className="nav-count">{compact(result.anomaly_count)}</span>}</button>)}
      </nav>
      <div className="sidebar-spacer"/>
      <div className="source-card"><div className="source-top"><span className="live-dot"/> DATA SOURCE</div><strong>{result?.origin || 'Loading sample…'}</strong><span>{metric ? `${fmt.format(metric.valid_rows)} valid transaction lines` : 'Preparing the workspace'}</span><button onClick={loadDemo} disabled={busy}>Use UCI sample <Icon name="arrow" size={15}/></button></div>
      <div className="sidebar-footer"><span className="avatar">PG</span><div><strong>Local workspace</strong><small>Your files stay on this device</small></div><span className="more">•••</span></div>
    </aside>

    <main className="main-content">
      <header className="topbar"><div className="breadcrumbs"><span>Workspace</span><b>/</b><strong>{tab}</strong></div><div className="top-actions"><span className="privacy"><span className="live-dot"/> Local processing</span><label className="upload-button"><Icon name="upload" size={17}/> Upload data<input type="file" accept=".csv,.xlsx,.xls" onChange={e => uploadFile(e.target.files?.[0])}/></label></div></header>
      <section className="page-heading"><div><div className="eyebrow">RETAIL PERFORMANCE · {result?.origin?.startsWith('UCI') ? 'HISTORICAL SAMPLE' : 'LIVE ANALYSIS'}</div><h1>{tab === 'Overview' ? 'Business overview' : tab === 'Signals' ? 'Signals to review' : 'Product performance'}</h1><p>{tab === 'Overview' ? 'A clear view of sales activity, returns, and demand patterns.' : tab === 'Signals' ? 'Unusual transaction patterns surfaced for human review.' : 'See which products contribute most to recorded sales activity.'}</p></div><div className="period-select"><Icon name="clock" size={16}/> Full available history <span>⌄</span></div></section>

      {error && <div className="error-banner"><strong>Could not load data</strong><span>{error}</span><button onClick={loadDemo}>Try again</button></div>}
      {busy && <div className="loading-card"><div className="spinner"/><strong>{fileName ? `Analyzing ${fileName}` : 'Preparing your retail workspace'}</strong><span>Cleaning transaction rows and calculating descriptive signals locally.</span></div>}
      {!busy && metric && <>
        <section className="metrics-grid">
          <Metric title="Gross sales proxy" value={compact(metric.gross_sales_proxy)} detail="At source selling prices" icon="grid" tone="mint"/>
          <Metric title="Units sold" value={fmt.format(metric.units_sold)} detail="Positive sale lines only" icon="box" tone="sand"/>
          <Metric title="Return value proxy" value={compact(metric.return_value_proxy)} detail={`${fmt.format(metric.return_units)} units returned`} icon="pulse" tone="rose"/>
          <Metric title="Invoices" value={fmt.format(metric.invoices)} detail={`${fmt.format(metric.products)} unique products`} icon="check" tone="blue"/>
        </section>
        <div className="section-grid">
          {(tab === 'Overview' || tab === 'Products') && <section className="panel sales-panel"><div className="panel-heading"><div><h2>Sales activity</h2><p>Gross sales proxy · source currency</p></div><span className="chart-key"><i/> Sales proxy</span></div><div className="chart-total">{money(metric.gross_sales_proxy)} <small>gross sales proxy</small></div><AreaChart data={result.daily} field="gross_sales_proxy"/></section>}
          {(tab === 'Overview' || tab === 'Products') && <section className="panel product-panel"><div className="panel-heading"><div><h2>Top products</h2><p>{tab === 'Products' ? 'Top 50 by gross sales proxy' : 'Ranked by gross sales proxy'}</p></div>{tab === 'Overview' && <button className="text-button" onClick={() => setTab('Products')}>Explore products <Icon name="arrow" size={14}/></button>}</div><Bars rows={result.products.slice(0, tab === 'Products' ? 50 : 7)} field="gross_sales_proxy"/></section>}
        </div>
        {(tab === 'Overview' || tab === 'Products') && <div className="section-grid lower-grid">
          <section className="panel forecast-panel"><div className="panel-heading"><div><h2>Demand outlook</h2><p>Next 7 days · estimated units</p></div><span className="baseline-badge">BASELINE</span></div><Bars rows={result.products.slice(0, 5).map(p => ({ ...p, forecast_quantity: result.forecast.filter(f => f.product_id === p.product_id).reduce((sum, f) => sum + f.forecast_quantity, 0) }))} field="forecast_quantity"/></section>
          <section className="panel quality-panel"><div className="panel-heading"><div><h2>Model check</h2><p>Chronological holdout performance</p></div><span className="baseline-badge">EXPERIMENTAL</span></div><div className="quality-number">{result.evaluation.mean_mae_units_per_day == null ? '—' : result.evaluation.mean_mae_units_per_day.toFixed(2)} <small>units / day MAE</small></div><div className="quality-foot">{result.evaluation.products_evaluated} products · {result.evaluation.split}</div></section>
        </div>}
        {(tab === 'Overview' || tab === 'Signals') && <section className="panel signal-panel"><div className="panel-heading"><div><h2>Items to review</h2><p>Heuristic anomaly screening · not verified fraud or loss</p></div>{tab === 'Overview' && <button className="text-button" onClick={() => setTab('Signals')}>Open review queue <Icon name="arrow" size={14}/></button>}</div><div className="table-toolbar"><span className="signal-count"><span className="warning-dot"/>{fmt.format(result.anomaly_count ?? result.anomalies.length)} flagged {result.signal_level === 'product-day' ? 'product-days' : 'transaction lines'} · showing up to 50</span><label className="search-box"><Icon name="search" size={15}/><input placeholder="Search product or signal" value={query} onChange={e => setQuery(e.target.value)}/></label></div><div className="table-scroll"><table><thead><tr><th>PRODUCT</th><th>DATE</th><th>UNITS</th><th>SALES PROXY</th><th>SIGNAL</th></tr></thead><tbody>{filteredAnomalies.slice(0, 8).map((row, i) => <tr key={`${row.product_id}-${row.transaction_at}-${i}`}><td><span className="product-symbol">{(row.description || row.product_id || 'P').slice(0,1).toUpperCase()}</span><span><strong>{row.description || row.product_id}</strong><small>{row.product_id}</small></span></td><td>{new Date(row.transaction_at).toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'})}</td><td>{fmt.format(row.quantity)}</td><td>{money(row.line_revenue)}</td><td><span className="signal-pill">Review · {Number(row.anomaly_score).toFixed(1)}</span></td></tr>)}</tbody></table>{filteredAnomalies.length === 0 && <div className="empty-table">No rows match this search.</div>}</div></section>}
        <footer className="disclaimer"><Icon name="shield" size={15}/><span><strong>Decision support only.</strong> Transaction prices are not profit. Models are experimental baselines without verified anomaly labels.</span><span className="footer-rows">{fmt.format(metric.valid_rows)} rows analyzed</span></footer>
      </>}
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App/>);
