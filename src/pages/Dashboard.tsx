import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
    RefreshCw,
    Sparkles,
    AlertTriangle,
    ShieldCheck,
    TrendingUp,
    MapPinned,
    Database,
    FileBarChart,
    Activity,
    Percent,
    Moon,
    Zap,
} from 'lucide-react';
import { CategoryChart, StateChart, TrendChart } from '../components/Charts';
import { apiBaseUrl, apiService } from '../services/api';
import type { DashboardResponse } from '../types';

const demo: DashboardResponse = {
    total_cases: 184250,
    forecasted_cases: 216800,
    growth_percent: 12.8,
    high_risk_states: ['Maharashtra', 'Karnataka', 'Uttar Pradesh'],
    top_category: 'Financial Fraud',
    overall_risk: 'High',
    monthly_trend: [
        { month: 'Jan', actual: 11200 },
        { month: 'Feb', actual: 11800 },
        { month: 'Mar', actual: 12500 },
        { month: 'Apr', actual: 12100 },
        { month: 'May', actual: 13900 },
        { month: 'Jun', actual: 14800 },
        { month: 'Jul', actual: 15100 },
        { month: 'Aug', actual: 16200 },
        { month: 'Sep', actual: 15900 },
        { month: 'Oct', actual: 17300 },
        { month: 'Nov', actual: 18100 },
        { month: 'Dec', actual: 19000, predicted: 20400 },
    ],
    yearly_stats: [
        { year: '2021', cases: 52000 },
        { year: '2022', cases: 78000 },
        { year: '2023', cases: 112000 },
        { year: '2024', cases: 145000 },
    ],
    category_distribution: [
        { category: 'Financial fraud', cases: 54000 },
        { category: 'Identity theft', cases: 32000 },
        { category: 'Phishing', cases: 28000 },
        { category: 'Social media', cases: 22000 },
        { category: 'Other', cases: 18000 },
    ],
    state_comparison: [
        { state: 'Maharashtra', cases: 24000, risk: 'High' },
        { state: 'Karnataka', cases: 18500, risk: 'High' },
        { state: 'Uttar Pradesh', cases: 17200, risk: 'High' },
        { state: 'Telangana', cases: 14300, risk: 'Moderate' },
        { state: 'Delhi', cases: 12100, risk: 'Moderate' },
    ],
    insights: [],
};

function formatCompact(n: number): string {
    if (n >= 100000) return `${(n / 1000).toFixed(0)}k`;
    if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
    return String(n);
}

function shortCategoryLabel(name?: string): string {
    const raw = (name || 'Other').trim();
    const low = raw.toLowerCase();
    if (low.includes('financial')) return 'Financial Fraud';
    if (low.includes('social media')) return 'Social Media';
    if (low.includes('stalking')) return 'Cyber Stalking';
    if (low.includes('computer related')) return 'Computer Crime';
    if (low.includes('publication') || low.includes('obscene')) return 'Obscene Content';
    if (low.includes('blackmail') || low.includes('threat')) return 'Blackmail';
    if (raw.length <= 16) return raw;
    const words = raw.split(/\s+/);
    let out = '';
    for (const w of words) {
        if ((out ? `${out} ${w}` : w).length > 16) break;
        out = out ? `${out} ${w}` : w;
    }
    return out || raw.slice(0, 14);
}

export default function Dashboard() {
    const [data, setData] = useState<DashboardResponse | null>(null);
    const [demoMode, setDemoMode] = useState(false);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);

    async function load(silent = false) {
        if (!silent) setLoading(true);
        setError('');
        try {
            setData(await apiService.dashboard());
            setDemoMode(false);
        } catch (e) {
            setData(demo);
            setDemoMode(true);
            setError(e instanceof Error ? e.message : 'Backend unavailable');
        } finally {
            if (!silent) setLoading(false);
        }
    }

    useEffect(() => {
        load();
    }, []);

    useEffect(() => {
        if (!demoMode) return;
        const timer = setInterval(() => {
            load(true);
        }, 5000);
        return () => clearInterval(timer);
    }, [demoMode]);

    if (loading) {
        return (
            <div className="loading-screen">
                <div className="loader" />
                Loading dashboard data…
            </div>
        );
    }

    const d = data!;
    const ds = d.dataset_info;
    const datasetBadge = demoMode
        ? 'Sample preview mode'
        : ds
        ? `${ds.name} · ${ds.row_count} rows${ds.min_date && ds.max_date ? ` (${ds.min_date.slice(0, 4)}–${ds.max_date.slice(0, 4)})` : ''}`
        : 'Live data connected';

    const topCats = d.category_distribution.slice(0, 3);
    const topCatTotal = Math.max(1, topCats.reduce((acc, c) => acc + Number(c.cases || 0), 0));
    const catShares = topCats.map((c) => ({
        name: c.category,
        cases: c.cases,
        pct: Math.round((Number(c.cases || 0) / topCatTotal) * 100),
    }));

    // Build top alert states with scaled dot-matrix meter for Threat Index card
    const matrixSource = d.state_comparison.length
        ? d.state_comparison
        : d.high_risk_states.map((s, idx) => ({ state: s, cases: Math.max(100, 1000 - idx * 140) }));
    const threatStates = matrixSource.slice(0, 5);
    const maxStateCases = Math.max(1, ...threatStates.map((s) => Number(s.cases || 0)));

    return (
        <>
            <div className="welcome-row">
                <div>
                    <h2>Cybercrime Overview</h2>
                    <p>{datasetBadge}</p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                    <span className="pill-date">{ds?.date_frequency ? `${ds.date_frequency} data` : 'Live sync'}</span>
                    <button className="button secondary" onClick={() => load()}>
                        <RefreshCw size={14} /> Refresh
                    </button>
                </div>
            </div>

            {demoMode && (
                <div className="notice demo">
                    <AlertTriangle size={17} />
                    <div>
                        <b>SAMPLE DATA SHOWN</b>
                        <span>Backend at {apiBaseUrl} is unreachable or waking up — showing sample numbers for preview. {error}</span>
                    </div>
                </div>
            )}

            <div className="quick-actions">
                <Link className="quick-action-btn" to="/forecast">
                    <TrendingUp size={15} /> Forecast State
                </Link>
                <Link className="quick-action-btn" to="/prevention">
                    <ShieldCheck size={15} /> State Solutions
                </Link>
                <Link className="quick-action-btn" to="/map">
                    <MapPinned size={15} /> Risk Map
                </Link>
                <Link className="quick-action-btn" to="/dataset">
                    <Database size={15} /> Upload Data
                </Link>
                <Link className="quick-action-btn" to="/reports">
                    <FileBarChart size={15} /> Reports
                </Link>
            </div>

            {/* Flux-Style Signature Bento Grid */}
            <div className="bento-grid">
                {/* Left Tall Card: Total Reported Cases + Overlapping Circles + Top 3 Bars */}
                <section className="panel bento-tall">
                    <div className="bento-card-top">
                        <span className="bento-title"><Zap size={15} /> Reported Cases</span>
                        <span className="lime-pill">{d.growth_percent >= 0 ? `+${d.growth_percent}%` : `${d.growth_percent}%`}</span>
                    </div>
                    <div className="bento-big-num">
                        {d.total_cases.toLocaleString('en-IN')} <small>cases total</small>
                    </div>

                    <div className="bubble-cluster" aria-label="Top categories cluster">
                        <div className="cluster-circle lavender" title={catShares[0]?.name}>
                            <b>{formatCompact(catShares[0]?.cases || 0)}</b>
                            <small>{shortCategoryLabel(catShares[0]?.name)}</small>
                        </div>
                        <div className="cluster-circle dark" title={catShares[1]?.name}>
                            <b>{formatCompact(catShares[1]?.cases || 0)}</b>
                            <small>{shortCategoryLabel(catShares[1]?.name)}</small>
                        </div>
                        <div className="cluster-circle lime" title={catShares[2]?.name}>
                            <b>{formatCompact(catShares[2]?.cases || 0)}</b>
                            <small>{shortCategoryLabel(catShares[2]?.name)}</small>
                        </div>
                    </div>

                    <div className="share-bars">
                        {catShares.map((item, idx) => {
                            const barClass = idx === 0 ? 'lavender' : idx === 1 ? 'dark' : 'lime';
                            return (
                                <div key={item.name} className="share-row">
                                    <div className="share-row-top">
                                        <b>{item.pct}<small>%</small></b>
                                        <span className="share-label">
                                            {item.name.length > 26 ? `${item.name.slice(0, 24)}…` : item.name}
                                            <i className={`share-dot ${barClass}`} aria-hidden="true" />
                                        </span>
                                    </div>
                                    <div className="share-track">
                                        <div className={`share-fill ${barClass}`} style={{ width: `${Math.max(14, item.pct)}%` }} />
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </section>

                {/* Right Top-Center: Two Stacked Metric Cards + Top-Right Dot Matrix */}
                <div className="bento-right-stack">
                    <div className="bento-top-row">
                        <div className="bento-mini-col">
                            <div className="panel bento-mini">
                                <div className="bento-card-top">
                                    <span className="bento-title"><TrendingUp size={15} /> Next Forecast</span>
                                </div>
                                <div className="bento-mini-val">
                                    <b>{d.forecasted_cases.toLocaleString('en-IN')}</b>
                                    <small>{ds?.date_frequency || 'projected'} cases</small>
                                </div>
                            </div>

                            <div className="panel bento-mini">
                                <div className="bento-card-top">
                                    <span className="bento-title"><Activity size={15} /> Growth Rate</span>
                                </div>
                                <div className="bento-mini-val">
                                    <b>{d.growth_percent}%</b>
                                    <small>{d.high_risk_states.length} high-risk states</small>
                                </div>
                            </div>
                        </div>

                        <section className="panel bento-matrix-card">
                            <div className="bento-card-top">
                                <span className="bento-title"><Percent size={15} /> Threat Index</span>
                                <span className="lime-pill">{d.overall_risk.toUpperCase()}</span>
                            </div>
                            <div className="bento-big-num" style={{ marginBottom: 8 }}>
                                {d.high_risk_states.length} <small>alert states</small>
                            </div>
                            <div className="state-dot-list" aria-label="Top alert states threat meter">
                                {threatStates.map((item, idx) => {
                                    const ratio = Number(item.cases || 0) / maxStateCases;
                                    const filled = Math.max(2, Math.min(7, Math.round(ratio * 7)));
                                    return (
                                        <Link
                                            key={item.state}
                                            to={`/prevention?state=${encodeURIComponent(item.state)}`}
                                            className="state-dot-row"
                                            title={`View solutions for ${item.state}`}
                                        >
                                            <span className="state-dot-name">{item.state}</span>
                                            <span className="state-dots" aria-hidden="true">
                                                {Array.from({ length: 7 }, (_, dotIdx) => {
                                                    const active = dotIdx < filled;
                                                    return (
                                                        <span
                                                            key={dotIdx}
                                                            className={`dot-cell ${active ? (idx < 2 ? 'lavender-strong' : 'lavender-soft') : ''}`}
                                                        />
                                                    );
                                                })}
                                            </span>
                                            <span className="state-dot-count">{formatCompact(Number(item.cases || 0))}</span>
                                        </Link>
                                    );
                                })}
                            </div>
                        </section>
                    </div>

                    {/* Featured Dark Charcoal Card (matching "Sleep Analysis") */}
                    <section className="panel bento-dark">
                        <div className="bento-dark-top">
                            <span className="bento-title dark"><Moon size={15} /> Cybercrime Trend</span>
                            <span className="dark-pill">{ds?.date_frequency === 'yearly' ? 'Yearly + Next' : 'Monthly'}</span>
                        </div>
                        <div className="bento-dark-stats">
                            <div className="dark-stat">
                                <i className="accent-bar lime" />
                                <div>
                                    <b>{d.total_cases.toLocaleString('en-IN')}</b>
                                    <small>Reported Cases</small>
                                </div>
                            </div>
                            <div className="dark-stat">
                                <i className="accent-bar lavender" />
                                <div>
                                    <b>{d.forecasted_cases.toLocaleString('en-IN')}</b>
                                    <small>Projected Forecast</small>
                                </div>
                            </div>
                        </div>
                        <TrendChart data={d.monthly_trend} dark />
                    </section>
                </div>
            </div>

            {/* Bottom Analytical Bento Cards */}
            <div className="dashboard-grid" style={{ marginTop: 16 }}>
                <section className="panel chart-panel">
                    <div className="panel-heading">
                        <div>
                            <h3>Top crime types</h3>
                            <p>Distribution across major cybercrime categories</p>
                        </div>
                    </div>
                    <CategoryChart data={d.category_distribution} />
                </section>

                <section className="panel chart-panel">
                    <div className="panel-heading">
                        <div>
                            <h3>Top 5 affected states</h3>
                            <p>States with highest reported cases</p>
                        </div>
                        <span className="tiny-tag">TOP 5</span>
                    </div>
                    <StateChart data={d.state_comparison} />
                </section>

                <section className="panel insight-panel wide-span-2">
                    <div className="panel-heading">
                        <div>
                            <h3><Sparkles size={17} /> Key findings &amp; alerts</h3>
                            <p>Live signals detected from your active dataset</p>
                        </div>
                        <span className="live-tag">{demoMode ? 'SAMPLE' : 'LIVE'}</span>
                    </div>
                    {demoMode ? (
                        <div className="empty-insight">
                            <ShieldCheck size={23} />
                            <p>Start the FastAPI backend to load live insights from your dataset.</p>
                        </div>
                    ) : d.insights?.length ? (
                        <ul className="insight-list">
                            {d.insights.map((x, i) => (
                                <li key={i}>{x}</li>
                            ))}
                        </ul>
                    ) : (
                        <div className="empty-insight">No insights available for the current dataset.</div>
                    )}
                </section>
            </div>
        </>
    );
}
