
import { useEffect, useState } from 'react';
import { Play, AlertCircle } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import { apiService } from '../services/api';
import type { ForecastResponse } from '../types';
import { TrendChart } from '../components/Charts';

const fallbackCategories = [
    'Computer Related Offences',
    'Fraud',
    'Cheating',
    'Publication/transmission of obscene / sexually explicit act in electronic form',
    'Cyber Stalking/Bullying of Women/Children',
    'Cyber Blackmailing/Threatening',
    'Data theft',
];

export default function Simulator() {
    const [states, setStates] = useState<string[]>([]);
    const [categories, setCategories] = useState<string[]>(fallbackCategories);
    const [state, setState] = useState('Karnataka');
    const [category, setCategory] = useState('Computer Related Offences');
    const [months, setMonths] = useState(6);
    const [history, setHistory] = useState('1200, 1350, 1290, 1480, 1570, 1660');
    const [result, setResult] = useState<ForecastResponse | null>(null);
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        let active = true;
        Promise.all([apiService.states(), apiService.categories()])
            .then(([statesRes, catsRes]) => {
                if (!active) return;
                if (Array.isArray(statesRes) && statesRes.length > 0) {
                    setStates(statesRes);
                    if (!statesRes.includes(state)) setState(statesRes[0]);
                }
                if (Array.isArray(catsRes) && catsRes.length > 0) {
                    setCategories(catsRes);
                    if (!catsRes.includes(category)) setCategory(catsRes[0]);
                }
            })
            .catch(() => {});
        return () => {
            active = false;
        };
    }, []);

    async function submit(e: React.FormEvent) {
        e.preventDefault();
        const tokens = history.split(',').map((x) => x.trim()).filter(Boolean);
        const nums = tokens.map((x) => Number(x));
        if (nums.length < 3 || nums.some((n) => !Number.isFinite(n) || n < 0)) {
            setError('Enter at least 3 comma-separated, non-negative historical values.');
            return;
        }
        setBusy(true);
        setError('');
        setResult(null);
        try {
            setResult(await apiService.predict({ state, category, months, historical_cases: nums }));
        } catch (e) {
            setError(e instanceof Error ? e.message : 'Prediction failed');
        } finally {
            setBusy(false);
        }
    }

    return (
        <>
            <PageHeader
                title="Risk prediction simulator"
                description="Submit historical observations to the prediction endpoint and inspect the returned risk assessment."
            />
            <form className="panel form-panel" onSubmit={submit}>
                <div className="panel-heading">
                    <div>
                        <h3>Configure scenario</h3>
                        <p>Choose a state, category, and horizon, then enter observed monthly or yearly case counts.</p>
                    </div>
                    <span className="tiny-tag">WHAT-IF ENGINE</span>
                </div>
                <div className="form-grid">
                    <label>
                        STATE
                        {states.length > 0 ? (
                            <select value={state} onChange={(e) => setState(e.target.value)}>
                                {states.map((s) => (
                                    <option key={s} value={s}>{s}</option>
                                ))}
                            </select>
                        ) : (
                            <input value={state} onChange={(e) => setState(e.target.value)} required />
                        )}
                    </label>
                    <label>
                        CRIME CATEGORY
                        <select value={category} onChange={(e) => setCategory(e.target.value)}>
                            {categories.map((x) => (
                                <option key={x} value={x}>{x}</option>
                            ))}
                        </select>
                    </label>
                    <label>
                        FORECAST HORIZON
                        <select value={months} onChange={(e) => setMonths(+e.target.value)}>
                            {[1, 3, 6, 9, 12].map((x) => (
                                <option key={x} value={x}>{x} {x === 1 ? 'month' : 'months'}</option>
                            ))}
                        </select>
                    </label>
                    <label className="full">
                        <div className="simulator-label-head">
                            <span className="simulator-label-title">
                                HISTORICAL CASE VALUES
                                <small className="hint-text">(comma-separated, oldest first — or pick a sample)</small>
                            </span>
                            <div className="preset-row">
                                <button type="button" className="preset-chip" onClick={() => setHistory('1200, 1350, 1480, 1660, 1820, 2050')}>
                                    Rising trend
                                </button>
                                <button type="button" className="preset-chip" onClick={() => setHistory('950, 980, 960, 990, 975, 1005')}>
                                    Steady trend
                                </button>
                                <button type="button" className="preset-chip" onClick={() => setHistory('800, 860, 920, 1450, 2100, 2900')}>
                                    Sudden spike
                                </button>
                            </div>
                        </div>
                        <textarea rows={2} value={history} onChange={(e) => setHistory(e.target.value)} required />
                    </label>
                </div>
                <div className="simulator-footer">
                    <span className="hint-text">At least 3 numeric case counts are required to run a forecast simulation.</span>
                    <button className="button primary" type="submit" disabled={busy}>
                        <Play size={15} />
                        {busy ? 'Running model…' : 'Run prediction'}
                    </button>
                </div>
            </form>
            {error && (
                <div className="notice error">
                    <AlertCircle size={16} />
                    {error}
                </div>
            )}
            {result && (
                <div className="panel chart-panel">
                    <div className="panel-heading">
                        <div>
                            <h3>Prediction result</h3>
                            <p>{result.state} · {result.category}</p>
                        </div>
                        <span className={`risk-pill ${result.risk_level.toLowerCase()}`}>
                            {result.risk_level} risk
                        </span>
                    </div>
                    <div className="result-number">
                        {result.predicted_cases.toLocaleString()} <small>predicted cases</small>
                    </div>
                    <p className="muted">Risk score: {result.risk_score}/100</p>
                    <p>{result.explanation}</p>
                    <TrendChart
                        data={result.trend.map((x) => ({
                            month: x.period,
                            actual: x.actual,
                            predicted: x.predicted,
                        }))}
                    />
                </div>
            )}
        </>
    );
}
