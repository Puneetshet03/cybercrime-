import { useEffect, useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import {
    Activity,
    LayoutDashboard,
    TrendingUp,
    ChartPie,
    MapPinned,
    BrainCircuit,
    SlidersHorizontal,
    Database,
    ShieldCheck,
    FileBarChart,
    ChevronLeft,
    ChevronRight,
    Sparkles,
} from 'lucide-react';
import { apiService } from '../services/api';

const navItems = [
    ['Dashboard', '/dashboard', LayoutDashboard],
    ['Forecast', '/forecast', TrendingUp],
    ['Risk Map', '/map', MapPinned],
    ['State Solutions', '/prevention', ShieldCheck],
    ['Crime Types', '/categories', ChartPie],
    ['Threat Alerts', '/intelligence', BrainCircuit],
    ['Simulator', '/simulator', SlidersHorizontal],
    ['Upload Data', '/dataset', Database],
    ['Reports', '/reports', FileBarChart],
] as const;

export default function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
    const [apiStatus, setApiStatus] = useState<'checking' | 'connected' | 'offline'>('checking');

    useEffect(() => {
        let active = true;
        const check = () => {
            apiService
                .health()
                .then(() => {
                    if (active) setApiStatus('connected');
                })
                .catch(() => {
                    if (active) setApiStatus('offline');
                });
        };
        check();
        const id = setInterval(check, 8000);
        return () => {
            active = false;
            clearInterval(id);
        };
    }, []);

    const statusLabel =
        apiStatus === 'connected'
            ? 'API Connected'
            : apiStatus === 'offline'
            ? 'API Offline'
            : 'Connecting...';

    return (
        <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
            <div className="brand">
                <div className="brand-mark"><Activity size={20} /></div>
                {!collapsed && <b>cyberforecast</b>}
            </div>

            <nav>
                {navItems.map(([label, to, Icon]) => (
                    <NavLink
                        key={to}
                        to={to}
                        className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                        title={collapsed ? label : undefined}
                    >
                        <Icon size={17} />
                        {!collapsed && <span>{label}</span>}
                    </NavLink>
                ))}
            </nav>

            {!collapsed && (
                <div className="sidebar-promo">
                    <div className="sidebar-promo-badge"><Sparkles size={14} /> AI Dataset Engine</div>
                    <b>Analyze Custom Data</b>
                    <p>Upload any state CSV or Excel sheet for instant forecasts.</p>
                    <Link to="/dataset" className="sidebar-promo-btn">Upload Dataset</Link>
                </div>
            )}

            <div className="sidebar-bottom">
                <div className="status-line" title={statusLabel}>
                    <span className={`pulse-dot ${apiStatus === 'offline' ? 'offline' : ''}`} />
                    {!collapsed && statusLabel}
                </div>
                <button className="collapse-btn" onClick={onToggle}>
                    {collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}
                    {!collapsed && 'Collapse'}
                </button>
            </div>
        </aside>
    );
}
