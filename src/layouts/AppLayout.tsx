import { useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Info, Menu, Search, ShieldCheck } from 'lucide-react';
import Sidebar from '../components/Sidebar';
import Chatbot from '../components/Chatbot';
import ProfileMenu from '../components/ProfileMenu';

const titles: Record<string, string> = {
    '/dashboard': 'Cybercrime Overview',
    '/forecast': 'Cybercrime Forecast',
    '/categories': 'Crime Types',
    '/map': 'India Risk Map',
    '/intelligence': 'Threat Alerts',
    '/simulator': 'What-If Simulator',
    '/dataset': 'Upload Dataset',
    '/prevention': 'State Problems & Solutions',
    '/reports': 'Download Reports',
    '/about': 'About Project',
};

export default function AppLayout() {
    const [collapsed, setCollapsed] = useState(false);
    const [searchText, setSearchText] = useState('');
    const location = useLocation();
    const navigate = useNavigate();

    function handleQuickSearch(e: React.FormEvent) {
        e.preventDefault();
        const q = searchText.trim();
        if (!q) return;
        navigate(`/prevention?state=${encodeURIComponent(q)}`);
        setSearchText('');
    }

    return (
        <div className="app-shell">
            <div className="app-frame">
                <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
                <main className="main-area">
                    <header className="topbar">
                        <div className="top-left">
                            <button className="mobile-menu" onClick={() => setCollapsed(!collapsed)} aria-label="Toggle menu">
                                <Menu size={20} />
                            </button>
                            <ProfileMenu />
                        </div>
                        <div className="top-actions">
                            <form className="topbar-search" onSubmit={handleQuickSearch}>
                                <Search size={15} />
                                <input
                                    type="text"
                                    value={searchText}
                                    onChange={(e) => setSearchText(e.target.value)}
                                    placeholder="Search state solutions..."
                                />
                            </form>
                            <div className="live-pill">
                                <span className="pulse-dot" /> Live
                            </div>
                        </div>
                    </header>

                    <div className="page-content" key={location.pathname}>
                        {location.pathname !== '/dashboard' && (
                            <div className="route-breadcrumb">{titles[location.pathname] || 'Workspace'}</div>
                        )}
                        <Outlet />
                    </div>

                    <footer>
                        CYBERCRIME FORECAST AI
                        <span className="footer-right">
                            <span className="footer-secure"><ShieldCheck size={13} /> Secure interface</span>
                            <NavLink
                                to="/about"
                                className={({ isActive }) => `footer-about-link ${isActive ? 'active' : ''}`}
                            >
                                <Info size={13} /> About
                            </NavLink>
                        </span>
                    </footer>
                </main>
            </div>
            <Chatbot />
        </div>
    );
}
