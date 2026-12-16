
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
    Download,
    UploadCloud,
    FileSpreadsheet,
    ShieldCheck,
    BrainCircuit,
    AlertTriangle,
    RefreshCw,
    Search,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import { apiService } from '../services/api';
import { saveBlob } from '../utils/download';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
export function Categories(){
  const [data,setData]=useState<any[]>([]);
  const [query,setQuery]=useState('');
  const [error,setError]=useState('');
  useEffect(()=>{apiService.categoryDetails().then(x=>setData(Array.isArray(x)?x:[])).catch(e=>setError(e.message))},[]);
  const filtered=data.filter(x=>{
    const name=String(typeof x==='string'?x:x.category||'').toLowerCase();
    const legal=String(x?.legal_category||'').toLowerCase();
    return name.includes(query.toLowerCase())||legal.includes(query.toLowerCase());
  });
  return <>
    <PageHeader title="Crime types" description="Browse or search the 31 official NCRB cybercrime categories (2020–2024)."/>
    <div className="panel table-panel">
      <div className="panel-heading">
        <div>
          <h3>Complaint categories ({filtered.length})</h3>
          <p>Search any offence or legal section below.</p>
        </div>
        <label className="search-box">
          <Search size={15}/>
          <input type="text" placeholder="Search crime type..." value={query} onChange={e=>setQuery(e.target.value)}/>
        </label>
      </div>
      {error&&<div className="notice error">{error}</div>}
      {filtered.length?<div className="tag-grid">{filtered.map((x,i)=>(
        <div className="category-tile" key={i}>
          <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:8}}>
            <FileSpreadsheet size={18}/>
            {x.legal_category&&<span className="tiny-tag">{x.legal_category}</span>}
          </div>
          <b>{typeof x==='string'?x:x.category}</b>
          {typeof x.total_cases==='number'&&<span>{x.total_cases.toLocaleString('en-IN')} total cases (2020–2024)</span>}
          {x.latest_year_cases!==null&&x.latest_year_cases!==undefined&&(
            <span>2024: {Number(x.latest_year_cases).toLocaleString('en-IN')}{typeof x.yoy_growth_pct==='number'?` (${x.yoy_growth_pct>=0?'+':''}${x.yoy_growth_pct}% YoY)`:''}</span>
          )}
        </div>
      ))}</div>:<div className="empty-insight">No matching categories found.</div>}
    </div>
  </>;
}
const STATE_COORDS: Record<string, [number, number]> = {
    'andhra pradesh': [15.9129, 79.74],
    'arunachal pradesh': [28.218, 94.7278],
    'assam': [26.2006, 92.9376],
    'bihar': [25.0961, 85.3131],
    'chhattisgarh': [21.2787, 81.8661],
    'goa': [15.2993, 74.124],
    'gujarat': [22.2587, 71.1924],
    'haryana': [29.0588, 76.0856],
    'himachal pradesh': [31.1048, 77.1734],
    'jharkhand': [23.6102, 85.2799],
    'karnataka': [15.3173, 75.7139],
    'kerala': [10.8505, 76.2711],
    'madhya pradesh': [22.9734, 78.6569],
    'maharashtra': [19.7515, 75.7139],
    'manipur': [24.6637, 93.9063],
    'meghalaya': [25.467, 91.3662],
    'mizoram': [23.1645, 92.9376],
    'nagaland': [26.1584, 94.5624],
    'odisha': [20.9517, 85.0985],
    'punjab': [31.1471, 75.3412],
    'rajasthan': [27.0238, 74.2179],
    'sikkim': [27.533, 88.5122],
    'tamil nadu': [11.1271, 78.6569],
    'telangana': [18.1124, 79.0193],
    'tripura': [23.9408, 91.9882],
    'uttar pradesh': [26.8467, 80.9462],
    'uttarakhand': [30.0668, 79.0193],
    'west bengal': [22.9868, 87.855],
    'andaman and nicobar islands': [11.7401, 92.6586],
    'chandigarh': [30.7333, 76.7794],
    'dadra and nagar haveli and daman and diu': [20.1809, 73.0169],
    'delhi': [28.7041, 77.1025],
    'jammu and kashmir': [33.7782, 76.5762],
    'ladakh': [34.1526, 77.5771],
    'lakshadweep': [10.5667, 72.6417],
    'puducherry': [11.9416, 79.8083],
};

function riskColor(level: string): string {
    const s = level.toLowerCase();
    if (s === 'critical') return '#f43f5e';
    if (s === 'high') return '#fb7185';
    if (s === 'medium' || s === 'moderate') return '#fbbf24';
    return '#34d399';
}

export function RiskMap() {
    const [category, setCategory] = useState('All categories');
    const [cats, setCats] = useState<string[]>([
        'Computer Related Offences',
        'Fraud',
        'Cheating',
        'Cyber Stalking/Bullying of Women/Children',
    ]);
    const [mapStates, setMapStates] = useState<any[]>([]);
    const [meta, setMeta] = useState<{ source_type?: string; count: number }>({ count: 0 });
    const [busy, setBusy] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        apiService
            .categories()
            .then((c) => {
                if (Array.isArray(c) && c.length) setCats(c);
            })
            .catch(() => {});
    }, []);

    useEffect(() => {
        let active = true;
        setBusy(true);
        setError('');
        apiService
            .riskMap(category)
            .then((res) => {
                if (!active) return;
                const list = Array.isArray(res?.states) ? res.states : [];
                setMapStates(list);
                setMeta({ source_type: res?.source_type, count: list.length });
            })
            .catch((e) => {
                if (!active) return;
                setError(e instanceof Error ? e.message : 'Unable to load risk map data');
            })
            .finally(() => {
                if (active) setBusy(false);
            });
        return () => {
            active = false;
        };
    }, [category]);

    const maxCases = Math.max(1, ...mapStates.map((s) => Number(s.total_cases || 0)));

    return (
        <>
            <PageHeader
                title="India cybercrime risk map"
                description="Interactive state- and UT-level cybercrime risk intensity computed from the active backend dataset."
            />
            {error && <div className="notice error">{error}</div>}
            <div className="panel map-panel">
                <div className="map-toolbar">
                    <label>
                        FILTER CATEGORY
                        <select value={category} onChange={(e) => setCategory(e.target.value)}>
                            <option>All categories</option>
                            {cats.map((c) => (
                                <option key={c} value={c}>
                                    {c}
                                </option>
                            ))}
                        </select>
                    </label>
                    <div className="map-legend">
                        <span><i style={{ background: '#34d399' }} /> Low</span>
                        <span><i style={{ background: '#fbbf24' }} /> Medium</span>
                        <span><i style={{ background: '#fb7185' }} /> High</span>
                        <span><i style={{ background: '#f43f5e' }} /> Critical</span>
                        <span className="tiny-tag">
                            {busy ? 'LOADING...' : `${meta.count} STATES/UTS · ${meta.source_type || 'API'}`}
                        </span>
                    </div>
                </div>
                <MapContainer
                    center={[22.6, 79.4]}
                    zoom={5}
                    minZoom={4}
                    maxBounds={[
                        [4, 64],
                        [38.5, 100],
                    ]}
                    scrollWheelZoom
                    style={{ height: 500, width: '100%', borderRadius: 14 }}
                >
                    <TileLayer
                        attribution='&copy; OpenStreetMap contributors'
                        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                    />
                    {mapStates.map((item) => {
                        const coords = STATE_COORDS[String(item.state).toLowerCase()];
                        if (!coords) return null;
                        const ratio = Math.sqrt(Number(item.total_cases || 0) / maxCases);
                        const radius = Math.max(6, Math.round(6 + ratio * 16));
                        const color = riskColor(String(item.risk_level || 'Low'));
                        return (
                            <CircleMarker
                                key={item.state}
                                center={coords}
                                radius={radius}
                                pathOptions={{
                                    color,
                                    fillColor: color,
                                    fillOpacity: 0.55,
                                    weight: 1.5,
                                }}
                            >
                                <Popup>
                                    <div className="map-popup-card">
                                        <b>{item.state}</b>
                                        <div>
                                            Risk: <span style={{ color }}>{item.risk_level} ({item.risk_score}/100)</span>
                                        </div>
                                        <div>Total reported cases: {Number(item.total_cases || 0).toLocaleString('en-IN')}</div>
                                        <div>Recent growth: {item.recent_growth_pct ?? 0}%</div>
                                        <Link to={`/prevention?state=${encodeURIComponent(item.state)}`}>
                                            View problems &amp; solutions →
                                        </Link>
                                    </div>
                                </Popup>
                            </CircleMarker>
                        );
                    })}
                </MapContainer>
            </div>
        </>
    );
}
export function Intelligence(){const [items,setItems]=useState<any[]>([]);const [error,setError]=useState('');const [busy,setBusy]=useState(false);async function load(){setBusy(true);try{const x=await apiService.intelligence();setItems(Array.isArray(x)?x:[]);setError('')}catch(e){setError(e instanceof Error?e.message:'Unable to load intelligence')}finally{setBusy(false)}}useEffect(()=>{load()},[]);return <><PageHeader title="AI threat intelligence" description="Live threat signals and analytical observations supplied by the connected intelligence API." action={<button className="button secondary" onClick={load}><RefreshCw size={15}/> Refresh</button>}/>{error&&<div className="notice error">{error}</div>}<div className="panel table-panel"><div className="panel-heading"><h3><BrainCircuit size={18}/> Intelligence feed</h3><span className="live-tag">API SOURCED</span></div>{busy?'Loading intelligence…':items.length?<div className="feed-list">{items.map((x,i)=><div className="feed-item" key={i}><span className="feed-icon"><BrainCircuit size={18}/></span><div><b>{typeof x==='string'?x:x.title||x.type||'Threat signal'}</b><p>{typeof x==='string'?'':x.description||x.message||JSON.stringify(x)}</p></div></div>)}</div>:<div className="empty-insight">No intelligence returned. This feed intentionally does not invent threat findings.</div>}</div></>}
export function Dataset(){
  const [file,setFile]=useState<File|null>(null);
  const [result,setResult]=useState<any>(null);
  const [preview,setPreview]=useState<any>(null);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);

  function loadPreview(){
    apiService.datasetPreview().then(setPreview).catch(()=>{});
  }

  useEffect(()=>{loadPreview()},[]);

  async function upload(){
    if(!file){setError('Choose a CSV or Excel file first.');return}
    if(!/\.(csv|xlsx|xls)$/i.test(file.name)){setError('Only CSV and Excel files are supported.');return}
    setBusy(true);setError('');
    try{
      const res=await apiService.uploadDataset(file);
      setResult(res);
      loadPreview();
    }catch(e){
      setError(e instanceof Error?e.message:'Upload failed');
    }finally{
      setBusy(false);
    }
  }

  return <>
    <PageHeader title="Dataset management" description="Upload source files to the backend validation and preprocessing pipeline."/>
    <div className="panel upload-panel">
      <div className="upload-drop">
        <UploadCloud size={32}/>
        <h3>Upload a dataset</h3>
        <p>CSV, XLSX or XLS · file validation is handled by the backend</p>
        <input type="file" accept=".csv,.xlsx,.xls" onChange={e=>setFile(e.target.files?.[0]||null)}/>
        {file&&<b>{file.name} · {(file.size/1024).toFixed(1)} KB</b>}
      </div>
      <button className="button primary" onClick={upload} disabled={busy}>{busy?'Uploading…':'Upload and validate'}</button>
      {error&&<div className="notice error">{error}</div>}
      {result&&<div className="notice success"><ShieldCheck size={17}/><div style={{width:'100%'}}><b>Dataset uploaded &amp; activated: {result.filename}</b><p style={{margin:'4px 0 10px',fontSize:12.5}}>{result.row_count} rows · {result.date_frequency} data · Source: {result.source_type}</p><Link className="button primary" to="/dashboard">View updated Dashboard →</Link></div></div>}
    </div>
    {preview?.dataset&&(
      <div className="panel table-panel" style={{marginTop:18}}>
        <div className="panel-heading">
          <div>
            <h3>Active dataset · {preview.dataset.name}</h3>
            <p>{preview.dataset.source_type} · {preview.dataset.row_count} rows · {preview.dataset.date_frequency} ({preview.dataset.min_date} to {preview.dataset.max_date})</p>
          </div>
          <span className="tiny-tag">{preview.dataset.is_synthetic?'SYNTHETIC':'OFFICIAL'}</span>
        </div>
        <div className="risk-factors-grid">
          <div><small>TOTAL CASES</small><b>{Number(preview.statistics?.total_cases||0).toLocaleString('en-IN')}</b></div>
          <div><small>STATES / UTS</small><b>{preview.statistics?.unique_states??0}</b></div>
          <div><small>CATEGORIES</small><b>{preview.statistics?.unique_categories??0}</b></div>
          <div><small>FREQUENCY</small><b>{preview.dataset.date_frequency}</b></div>
        </div>
      </div>
    )}
  </>;
}
export function Prevention(){
  const [searchParams]=useSearchParams();
  const initialState=searchParams.get('state')||'All';
  const [states,setStates]=useState<string[]>([]);
  const [categories,setCategories]=useState<string[]>([]);
  const [selectedState,setSelectedState]=useState(initialState);
  const [selectedCategory,setSelectedCategory]=useState('All');
  const [riskData,setRiskData]=useState<any>(null);
  const [data,setData]=useState<any[]>([]);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);

  useEffect(()=>{
    const s=searchParams.get('state');
    setSelectedState(s||'All');
  },[searchParams]);

  useEffect(()=>{
    Promise.all([apiService.states(),apiService.categories()])
      .then(([s,c])=>{
        if(Array.isArray(s))setStates(s);
        if(Array.isArray(c))setCategories(c);
      })
      .catch(()=>{});
  },[]);

  useEffect(()=>{
    let active=true;
    setBusy(true);
    setError('');
    const stateArg=selectedState==='All'?undefined:selectedState;
    const catArg=selectedCategory==='All'?undefined:selectedCategory;
    Promise.all([
      apiService.recommendations(stateArg,catArg),
      stateArg?apiService.risk(stateArg,catArg):Promise.resolve(null),
    ])
      .then(([recs,risk])=>{
        if(!active)return;
        setData(Array.isArray(recs)?recs:[]);
        setRiskData(risk);
      })
      .catch(e=>{
        if(!active)return;
        setError(e instanceof Error?e.message:'Unable to load state intelligence');
      })
      .finally(()=>{
        if(active)setBusy(false);
      });
    return ()=>{active=false};
  },[selectedState,selectedCategory]);

  const factors=riskData?.contributing_factors||{};
  const riskClass=String(riskData?.risk_level||'low').toLowerCase()==='medium'?'moderate':String(riskData?.risk_level||'low').toLowerCase();

  return <>
    <PageHeader title="State problems & prevention solutions" description="Select any state to inspect its cybercrime risk drivers, anomalies, and tailored prevention solutions."/>
    <div className="panel form-panel">
      <div className="form-grid state-filter-grid">
        <label>
          <span>SELECT STATE / UT</span>
          <select value={selectedState} onChange={e=>setSelectedState(e.target.value)}>
            <option value="All">All states (National overview)</option>
            {states.map(s=><option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label>
          <span>CRIME CATEGORY</span>
          <select value={selectedCategory} onChange={e=>setSelectedCategory(e.target.value)}>
            <option value="All">All categories</option>
            {categories.map(c=><option key={c} value={c}>{c}</option>)}
          </select>
        </label>
      </div>
    </div>
    {error&&<div className="notice error">{error}</div>}
    {busy&&<div className="panel placeholder"><div className="loader"/><p>Analyzing state risk profile and recommendations…</p></div>}
    {!busy&&riskData&&(
      <div className="panel form-panel">
        <div className="panel-heading">
          <div>
            <h3><AlertTriangle size={18} color="#fb7185"/> Detected problems · {riskData.state}</h3>
            <p>Risk assessment from historical frequency, recent surge, forecast pressure, and anomaly signals.</p>
          </div>
          <span className={`risk-pill ${riskClass}`}>{riskData.risk_level} risk · {riskData.risk_score}/100</span>
        </div>
        <div className="risk-factors-grid">
          <div><small>TOTAL REPORTED CASES</small><b>{Number(riskData.total_cases||0).toLocaleString('en-IN')}</b></div>
          <div><small>RECENT PERIOD GROWTH</small><b>{factors.recent_growth_pct!==undefined?`${factors.recent_growth_pct}%`:'N/A'}</b></div>
          <div><small>HISTORICAL VOLUME SCORE</small><b>{factors.historical_frequency_score??0} / 35</b></div>
          <div><small>ANOMALY SIGNAL SCORE</small><b>{factors.anomaly_signal_score??0} / 10</b></div>
        </div>
        <div className="explanation">
          <b>Problem summary</b>
          <p>{riskData.explanation}</p>
        </div>
        {Array.isArray(riskData.anomalies)&&riskData.anomalies.length>0&&(
          <div className="feed-list" style={{marginTop:14}}>
            {riskData.anomalies.map((a:any,idx:number)=>(
              <div className="feed-item" key={idx}>
                <span className="feed-icon"><AlertTriangle size={17}/></span>
                <div>
                  <b>Unusual spike · {a.category} ({a.year}{a.month?`-${String(a.month).padStart(2,'0')}`:''})</b>
                  <p>{a.explanation}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    )}
    {!busy&&(
      <>
        <div className="eyebrow" style={{margin:'8px 0 14px'}}>
          <span className="pulse-dot"/> RECOMMENDED SOLUTIONS · {selectedState==='All'?'NATIONAL':selectedState.toUpperCase()}
        </div>
        <div className="recommend-grid">
          {data.length?data.map((x,i)=>(
            <div className="panel recommendation" key={i}>
              <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',width:'100%',gap:8}}>
                <ShieldCheck size={22}/>
                {x.priority&&<span className="tiny-tag">{x.priority} PRIORITY</span>}
              </div>
              <h3>{x.title||x.category||`Recommendation ${i+1}`}</h3>
              {typeof x.total_cases==='number'&&x.total_cases>0&&<small className="muted">{x.total_cases.toLocaleString('en-IN')} reported cases in scope</small>}
              {Array.isArray(x.actions)&&x.actions.length?<ul className="insight-list">{x.actions.map((act:string,j:number)=><li key={j}>{act}</li>)}</ul>:<p>{x.description||x.message||String(x)}</p>}
            </div>
          )):<div className="panel placeholder"><ShieldCheck size={30}/><h3>No recommendations loaded</h3><p>Connect GET /api/recommendations to display verified prevention guidance.</p></div>}
        </div>
      </>
    )}
  </>;
}
export function Reports(){const [error,setError]=useState('');async function get(kind:'pdf'|'csv'){setError('');try{const blob=await apiService.downloadReport(kind);saveBlob(blob,`cybercrime-report.${kind}`)}catch(e){setError(e instanceof Error?e.message:'Report download failed')}}return <><PageHeader title="Reports & analytics" description="Generate downloadable reports directly from the FastAPI reporting endpoints."/><div className="report-grid"><div className="panel report-card"><FileSpreadsheet size={28}/><h3>PDF intelligence report</h3><p>Download the server-generated report with current analytics and summaries.</p><button className="button primary" onClick={()=>get('pdf')}><Download size={15}/> Download PDF</button></div><div className="panel report-card"><FileSpreadsheet size={28}/><h3>CSV data export</h3><p>Export structured report data for further analysis in spreadsheet tools.</p><button className="button primary" onClick={()=>get('csv')}><Download size={15}/> Download CSV</button></div></div>{error&&<div className="notice error">{error}</div>}</>}
export function About(){return <><PageHeader title="About Cybercrime Forecast AI" description="An interface for an AI-powered cybercrime prediction, risk analysis, and prevention platform."/><div className="panel about-panel"><div className="about-hero"><div className="about-emblem"><ShieldCheck size={32}/></div><div><h2>Predict earlier. Prepare smarter.</h2><p>Cybercrime Forecast AI helps analysts explore historical cybercrime patterns, request state- and category-level forecasts, inspect risk indicators, and access prevention recommendations.</p></div></div><div className="about-facts"><div><b>Frontend</b><span>React · TypeScript · Vite</span></div><div><b>API integration</b><span>FastAPI · Axios · SQLite</span></div><div><b>Visualization</b><span>Recharts · Leaflet</span></div><div><b>ML &amp; Auth</b><span>Random Forest &amp; XGBoost · Firebase</span></div></div><p className="about-note">Forecasts and intelligence are only shown as real when returned by the connected backend. Any UI sample content is explicitly labelled demonstration data.</p></div></>}
